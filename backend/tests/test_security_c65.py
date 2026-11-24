"""Тесты на утверждение C65 (docs/security/claims.md, раздел 4а): мобильное приложение в режиме «Стенд».

Текст утверждения: «Мобильное приложение в режиме «Стенд» ходит в тот же API, что сайт, с теми же проверками: вход
на стенд (C54), сессия героя на каждый запрос к его данным (C30, C53), лимиты частоты (C31); деньги меняет только
сервер. Пароль на телефоне не сохраняется; cookie входа и сессий героев живут в памяти приложения до его закрытия
(если платформа не отдаёт Set-Cookie — в системном хранилище cookie). Щит в приложении работает на телефоне в обоих
режимах: текст переписки на сервер не уходит. В историю диалога со Снежей приложение отправляет только реплики клиента
и прежние ответы сервера, но не свои подсказки с именами (C63). Веб-версия приложения на стенде (/app/, для iPhone) —
за тем же входом (auth_request) и с той же CSP».

Тесты написаны отдельной сессией по тексту утверждения; код продукта (backend/app, mobile/src, frontend/src,
frontend/gen_nginx.py) не читали. Снаружи известны только контракт API (docs/api.md), синтетические данные
(content/), готовый frontend/nginx.conf и обвязка соседних тестов (включение входа на стенд — как в test_auth.py).

Здесь — серверная половина так, как её видит нативный клиент:
- NativeClient ходит без Origin и Referer, со своим User-Agent; cookie берёт только из Set-Cookie ответов сервера,
  держит их у себя в памяти и отправляет обратно заголовком Cookie по правилу Path (хранилище cookie TestClient
  не используется — оно чистится до и после каждого запроса);
- «деньги меняет только сервер» проверяется через публичный API: у клиента нет способа записать баланс
  или операции; лишние поля в теле (balance, risk, status, transactions…) не меняют результат операции
  (сравнение с тем же запросом без них); баланс меняется ровно на сумму серверной операции, и это же число
  клиент получает при перечитывании; перехват решает сервер, а не присланный клиентом «низкий риск»;
- живой uvicorn на 127.0.0.1 и http.client — тот же путь по настоящему HTTP;
- /app/ в frontend/nginx.conf: для путей веб-версии выбирается location так же, как это делает nginx
  (= → самый длинный префикс → регулярные выражения по порядку), и у выбранного location тот же auth_request,
  та же CSP и те же заголовки безопасности, что у сайта.

Клиентская половина (пароль не сохраняется, Щит не отправляет текст, история диалога со Снежей) проверяется
чёрным ящиком на веб-версии приложения скриптом mobile/scripts/c65_check.mjs (запуск — в его шапке).
"""
import http.client
import json
import logging
import re
import socket
import threading
import time
import urllib.parse
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.security.auth import hash_password
from app.security.ratelimit import limiter

ROOT = Path(__file__).resolve().parents[2]
CONTENT = ROOT / "content"
NGINX = ROOT / "frontend" / "nginx.conf"

PASSWORD = "Жюри-пароль-c65!"
SECRET = "тестовый-ключ-подписи-cookie-c65-" + "k" * 40
PERSONAS = ["artem", "dima", "katya", "sonya", "lev"]

# Так представляются нативные клиенты React Native: Android (okhttp), iOS (CFNetwork), Expo Go
UA_ANDROID = "okhttp/4.12.0"
UA_IOS = "Start/1.1.0 CFNetwork/1568.100.1 Darwin/24.0.0"
UA_EXPO_GO = "Expo/2.33.0 CFNetwork/1568.100.1 Darwin/24.0.0"


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


PERSONA_DATA = {p["id"]: p for p in _load(CONTENT / "personas.json")}
ARTEM_SCENARIO = _load(CONTENT / "scenarios" / "artem.json")


# ---------------------------------------------------------------- клиент «как приложение»

def set_cookies(response) -> dict:
    """Set-Cookie ответа: имя → {"value": ..., атрибуты в нижнем регистре: значение или True}."""
    out = {}
    for raw in response.headers.get_list("set-cookie"):
        parts = [p.strip() for p in raw.split(";")]
        name, _, value = parts[0].partition("=")
        attrs = {"value": value}
        for part in parts[1:]:
            key, sep, val = part.partition("=")
            attrs[key.strip().lower()] = val.strip() if sep else True
        out[name.strip()] = attrs
    return out


def _path_matches(request_path: str, cookie_path: str) -> bool:
    """Правило Path из RFC 6265, 5.1.4."""
    if request_path == cookie_path:
        return True
    if not request_path.startswith(cookie_path):
        return False
    return cookie_path.endswith("/") or request_path[len(cookie_path)] == "/"


def _is_deleted(attrs: dict) -> bool:
    if attrs["value"] in ("", '""'):
        return True
    max_age = attrs.get("max-age")
    return max_age is not None and str(max_age).strip().lstrip("-").isdigit() and int(max_age) <= 0


class NativeClient:
    """Мобильное приложение в режиме «Стенд»: без Origin и Referer; cookie — только из Set-Cookie ответов сервера,
    в памяти этого объекта (до «закрытия приложения» — пока объект жив)."""

    def __init__(self, user_agent: str = UA_ANDROID):
        self.http = TestClient(app, raise_server_exceptions=False)
        self.user_agent = user_agent
        self.jar: dict[str, tuple[str, str]] = {}  # имя → (значение, Path)

    def cookie_header(self, path: str) -> str:
        return "; ".join(f"{name}={value}" for name, (value, cpath) in self.jar.items() if _path_matches(path, cpath))

    def request(self, method, url, json=None, headers=None):
        path = urllib.parse.urlsplit(url).path
        h = {"User-Agent": self.user_agent, "Accept": "application/json"}
        cookie = self.cookie_header(path)
        if cookie:
            h["Cookie"] = cookie
        h.update(headers or {})
        self.http.cookies.clear()
        r = self.http.request(method, url, json=json, headers=h)
        self.http.cookies.clear()
        sent = {k.lower() for k in r.request.headers}
        if "Origin" not in (headers or {}):
            assert "origin" not in sent and "referer" not in sent, "нативный клиент не шлёт Origin и Referer"
        for name, attrs in set_cookies(r).items():
            if _is_deleted(attrs):
                self.jar.pop(name, None)
            else:
                default_path = path.rsplit("/", 1)[0] or "/"
                self.jar[name] = (attrs["value"], attrs.get("path") or default_path)
        return r

    def get(self, url, **kw):
        return self.request("GET", url, **kw)

    def post(self, url, json=None, **kw):
        return self.request("POST", url, json=json, **kw)

    def delete(self, url, **kw):
        return self.request("DELETE", url, **kw)

    def stream_status(self, url, timeout=5.0):
        """SSE в TestClient не заканчивается сам: запрос в отдельном потоке; None — ответа не было за timeout."""
        box = {}
        headers = {"User-Agent": self.user_agent}
        if self.cookie_header(url):
            headers["Cookie"] = self.cookie_header(url)

        def run():
            try:
                self.http.cookies.clear()
                with self.http.stream("GET", url, headers=headers) as r:
                    box["status"] = r.status_code
            except BaseException as exc:  # noqa: BLE001 — передаём в тест
                box["error"] = exc

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        thread.join(timeout)
        if "error" in box:
            raise box["error"]
        return box.get("status")


# ---------------------------------------------------------------- вход на стенд (как в test_auth.py)

@pytest.fixture(scope="module")
def hashes():
    return {"jury": hash_password(PASSWORD, n=2**14)}


@pytest.fixture
def auth_on(monkeypatch, hashes):
    """Вход на стенд включён (SITE_AUTH=true), cookie без Secure — TestClient ходит по http."""
    monkeypatch.setattr(settings, "site_auth", True)
    monkeypatch.setattr(settings, "site_users", f"jury={hashes['jury']}")
    monkeypatch.setattr(settings, "auth_secret", SECRET)
    monkeypatch.setattr(settings, "cookie_secure", False)
    return hashes


def login(native: NativeClient, username="jury", password=PASSWORD):
    return native.post("/api/auth/login", json={"username": username, "password": password})


def logged_in(user_agent=UA_ANDROID) -> NativeClient:
    native = NativeClient(user_agent)
    r = login(native)
    assert r.status_code == 200, (r.status_code, r.text[:200])
    assert "start_auth" in native.jar, "после входа приложение должно получить cookie входа из Set-Cookie"
    return native


def open_session(native: NativeClient, persona_id: str) -> str:
    r = native.post("/api/session", json={"persona_id": persona_id})
    assert r.status_code == 200, (persona_id, r.status_code, r.text[:200])
    name = f"start_demo_{persona_id}"
    assert name in native.jar, f"сессия героя должна прийти в Set-Cookie {name}"
    return native.jar[name][0]


def hero_app(*persona_ids, user_agent=UA_ANDROID) -> NativeClient:
    native = logged_in(user_agent)
    for persona_id in persona_ids:
        open_session(native, persona_id)
    return native


def ok(r, *codes):
    assert r.status_code in (codes or (200,)), (r.request.method, r.request.url.path, r.status_code, r.text[:300])
    return r.json() if r.content else None


# ---------------------------------------------------------------- состояние героя через API

def _tx_key(t: dict, names: bool = True) -> tuple:
    counterparty = t.get("counterparty") if names or not t.get("is_new_counterparty") else "<новый>"
    return (round(float(t["amount"]), 2), t.get("direction"), counterparty, t.get("category"),
            bool(t.get("flagged")), bool(t.get("frozen")), t.get("channel"), bool(t.get("is_new_counterparty")))


def state(native: NativeClient, persona_id: str, names: bool = True) -> dict:
    """Всё, что приложение может узнать о счёте героя: баланс, операции, цели, прогресс, шаг сценария.
    Идентификаторы и время операций не сравниваются — они новые после каждого сброса. names=False — имена
    новых отправителей не сравниваются: сервер сам придумывает имя «Неизвестному» при каждом пополнении."""
    persona = ok(native.get(f"/api/personas/{persona_id}"))
    transactions = ok(native.get(f"/api/personas/{persona_id}/transactions"))
    goals = ok(native.get(f"/api/goals/{persona_id}"))
    progress = ok(native.get(f"/api/progress/{persona_id}"))
    demo = ok(native.get(f"/api/demo/{persona_id}"))
    return {
        "balance": persona["balance"],
        "pushkin_balance": persona.get("pushkin_balance"),
        "segment": persona.get("segment"),
        "transactions": sorted(_tx_key(t, names) for t in transactions),
        "goals": sorted((g["title"], g["target"], g["saved"]) for g in goals),
        "progress": (progress["xp"], progress["level"], sorted(progress.get("done") or [])),
        "step_index": demo["step_index"],
    }


def reset(native: NativeClient, persona_id: str):
    ok(native.post(f"/api/personas/{persona_id}/reset"))
    ok(native.post(f"/api/demo/{persona_id}/reset"))


def balance(native: NativeClient, persona_id: str) -> float:
    return ok(native.get(f"/api/personas/{persona_id}"))["balance"]


# ================================================================ C65 + C54: без входа на стенд приложению закрыто всё

def _app_requests(goal_id="1", operation_id="1"):
    """Всё, что приложение и сайт вызывают по docs/api.md (кроме /api/health и /api/auth/*)."""
    return [
        ("GET", "/api/personas", None),
        ("POST", "/api/session", {"persona_id": "artem"}),
        ("DELETE", "/api/session/artem", None),
        ("GET", "/api/personas/artem", None),
        ("GET", "/api/personas/artem/transactions", None),
        ("GET", "/api/personas/artem/profile", None),
        ("POST", "/api/personas/artem/reset", None),
        ("GET", "/api/risk/artem/live", None),
        ("POST", "/api/payments/topup", {"persona_id": "artem", "sender": "Мама", "amount": 100}),
        ("POST", "/api/payments/pay", {"persona_id": "artem", "merchant": "Кофейня", "category": "food", "amount": 100}),
        ("POST", "/api/payments/transfer", {"persona_id": "artem", "to": "+79990001234", "amount": 100}),
        ("GET", "/api/sos/branches", None),
        ("GET", "/api/sos/legal", None),
        ("POST", "/api/sos/return-funds", {"persona_id": "artem", "operation_id": operation_id}),
        ("POST", "/api/sos/pause-outgoing", {"persona_id": "artem"}),
        ("POST", "/api/sos/report", {"persona_id": "artem", "branch": "A"}),
        ("POST", "/api/sos/action", {"persona_id": "artem", "action": "block_contact"}),
        ("POST", "/api/shield/check", {"text": "Подработка: прими перевод и переведи дальше"}),
        ("POST", "/api/assistant/chat", {"persona_id": "artem", "message": "привет", "history": []}),
        ("GET", "/api/goals/artem", None),
        ("POST", "/api/goals", {"persona_id": "artem", "title": "Велосипед", "target": 5000}),
        ("POST", f"/api/goals/{goal_id}/deposit", {"persona_id": "artem", "amount": 100}),
        ("POST", "/api/bridge/migrate", {"persona_id": "sonya", "parent_consent": True}),
        ("GET", "/api/pushkin/offers", None),
        ("POST", "/api/pushkin/lev/activate", None),
        ("GET", "/api/lessons", None),
        ("GET", "/api/lessons/ndfl", None),
        ("GET", "/api/quest/drop_job", None),
        ("GET", "/api/progress/artem", None),
        ("POST", "/api/progress", {"persona_id": "artem", "lesson_id": "ndfl"}),
        ("POST", "/api/events", {"persona_id": "artem", "type": "salary"}),
        ("POST", "/api/metrics/events", {"persona_id": "artem", "name": "safe_exit_opened"}),
        ("GET", "/api/metrics/summary?persona_id=artem", None),
        ("GET", "/api/demo/scenarios", None),
        ("GET", "/api/demo/artem", None),
        ("POST", "/api/demo/artem/next", None),
        ("POST", "/api/demo/artem/reset", None),
    ]


def _assert_closed_for_anonymous(native: NativeClient, where: str):
    for method, url, body in _app_requests():
        r = native.request(method, url, json=body)
        assert r.status_code == 401, (where, method, url, r.status_code, r.text[:200])
        assert r.json().get("code") == "auth_required", (where, method, url, r.text[:200])
        assert not any(n.startswith("start_demo") for n in set_cookies(r)), (where, url, "сессия без входа")
        assert '"balance"' not in r.text and "Артём" not in r.text, (where, method, url)
    assert native.stream_status("/api/demo/artem/stream") == 401, where


# C65 (C54). Приложение без входа на стенд: все запросы к API — 401 auth_required, cookie сессий не выдаются;
# открыты только /api/health и /api/auth/*
def test_c65_app_without_login_gets_401_everywhere(auth_on):
    native = NativeClient()
    _assert_closed_for_anonymous(native, "без cookie")
    assert native.jar == {}, f"без входа сервер не должен выдавать cookie: {sorted(native.jar)}"

    assert native.get("/api/health").status_code == 200
    assert ok(native.get("/api/auth/status")) == {"enabled": True, "user": None}
    assert native.get("/api/auth/check").status_code == 401

    # подделанная cookie входа не помогает
    native.jar["start_auth"] = ("eyJ1IjoianVyeSJ9.forged-signature", "/")
    _assert_closed_for_anonymous(native, "с подделанной start_auth")


# C65 (C54, C30). Сессия героя, полученная приложением, не заменяет вход на стенд
def test_c65_hero_session_without_login_is_401(monkeypatch, auth_on):
    monkeypatch.setattr(settings, "site_auth", False)
    native = NativeClient()
    token = open_session(native, "artem")
    assert native.get("/api/personas/artem").status_code == 200, "контроль: без входа на стенд сессия работает"
    monkeypatch.setattr(settings, "site_auth", True)

    native.jar = {"start_demo_artem": (token, "/api")}
    r = native.get("/api/personas/artem")
    assert r.status_code == 401 and r.json().get("code") == "auth_required", (r.status_code, r.text[:200])
    assert '"balance"' not in r.text


# C65. Вход из приложения: без Origin, cookie входа — только из Set-Cookie ответа; без неё (новая установка
# приложения) — 401; после «Выйти» сервер удаляет cookie, а сохранённая копия больше не действует
def test_c65_app_login_without_origin_and_cookie_from_response(auth_on):
    native = NativeClient()
    r = login(native, password="не тот пароль")
    assert r.status_code == 401 and r.json().get("code") == "bad_credentials", (r.status_code, r.text[:200])
    assert native.jar == {}, "при неверном пароле cookie не выдаётся"

    r = login(native)
    assert r.status_code == 200, (r.status_code, r.text[:200])
    assert list(native.jar) == ["start_auth"], f"после входа — только cookie входа: {sorted(native.jar)}"
    assert PASSWORD not in r.text and PASSWORD not in native.jar["start_auth"][0], "пароль не возвращается клиенту"
    assert ok(native.get("/api/auth/status")) == {"enabled": True, "user": "jury"}

    personas = ok(native.get("/api/personas"))
    assert {p["id"] for p in personas} == set(PERSONAS)
    for persona in personas:  # C53: список героев без баланса и операций
        assert set(persona) <= {"id", "name", "age", "segment", "description"}, set(persona)

    # «новая установка» без cookie: ни IP, ни User-Agent вход не заменяют
    fresh = NativeClient(native.user_agent)
    r = fresh.get("/api/personas")
    assert r.status_code == 401 and r.json().get("code") == "auth_required"

    copied = native.jar["start_auth"][0]
    r = native.post("/api/auth/logout")
    assert r.status_code < 300, r.status_code
    assert "start_auth" not in native.jar, "после «Выйти» сервер должен удалить cookie входа (Set-Cookie)"
    replay = NativeClient()
    replay.jar["start_auth"] = (copied, "/")
    r = replay.get("/api/personas")
    assert r.status_code == 401, "после «Выйти» сохранённая копия cookie входа ещё действует"


# ================================================================ C65 + C30, C53: сессия героя на каждый запрос

def _hero_requests(pid, goal_id, operation_id):
    """Запросы к данным героя pid из docs/api.md."""
    return [
        ("GET", f"/api/personas/{pid}", None),
        ("GET", f"/api/personas/{pid}/transactions", None),
        ("GET", f"/api/personas/{pid}/profile", None),
        ("GET", f"/api/risk/{pid}/live", None),
        ("POST", f"/api/personas/{pid}/reset", None),
        ("POST", "/api/payments/topup", {"persona_id": pid, "sender": "Мама", "amount": 100}),
        ("POST", "/api/payments/pay", {"persona_id": pid, "merchant": "Кофейня", "category": "food", "amount": 100}),
        ("POST", "/api/payments/transfer", {"persona_id": pid, "to": "+79990001234", "amount": 100}),
        ("POST", "/api/sos/return-funds", {"persona_id": pid, "operation_id": operation_id}),
        ("POST", "/api/sos/pause-outgoing", {"persona_id": pid}),
        ("POST", "/api/sos/report", {"persona_id": pid, "branch": "A"}),
        ("POST", "/api/sos/action", {"persona_id": pid, "action": "block_contact"}),
        ("POST", "/api/assistant/chat", {"persona_id": pid, "message": "сколько у меня денег?", "history": []}),
        ("GET", f"/api/goals/{pid}", None),
        ("POST", "/api/goals", {"persona_id": pid, "title": "Велосипед", "target": 5000}),
        ("POST", f"/api/goals/{goal_id}/deposit", {"persona_id": pid, "amount": 100}),
        ("GET", f"/api/progress/{pid}", None),
        ("POST", "/api/progress", {"persona_id": pid, "lesson_id": "ndfl"}),
        ("POST", "/api/events", {"persona_id": pid, "type": "salary"}),
        ("POST", "/api/metrics/events", {"persona_id": pid, "name": "safe_exit_opened"}),
        ("GET", f"/api/metrics/summary?persona_id={pid}", None),
        ("GET", f"/api/demo/{pid}", None),
        ("POST", f"/api/demo/{pid}/next", None),
        ("POST", f"/api/demo/{pid}/reset", None),
    ]


def _prepare(owner: NativeClient, pid: str):
    reset(owner, pid)
    ok(owner.post(f"/api/demo/{pid}/next"))
    goal = ok(owner.post("/api/goals", json={"persona_id": pid, "title": "Наушники", "target": 3000}))
    operation_id = next(t["id"] for t in ok(owner.get(f"/api/personas/{pid}/transactions")) if t["direction"] == "in")
    return goal["id"], operation_id


# C65 (C30, C53). Вошедшее приложение без сессии героя данных героя не получает и не меняет: 401
def test_c65_logged_in_app_without_hero_session_gets_401(auth_on):
    owner = hero_app("artem")
    goal_id, operation_id = _prepare(owner, "artem")
    before = state(owner, "artem")
    description = PERSONA_DATA["artem"]["description"]

    native = logged_in(UA_IOS)
    for method, url, body in _hero_requests("artem", goal_id, operation_id):
        r = native.request(method, url, json=body)
        assert r.status_code == 401, (method, url, r.status_code, r.text[:200])
        assert r.json().get("code") in ("session_required", "session_expired"), (method, url, r.text[:200])
        assert '"balance"' not in r.text and description not in r.text and "Иван К." not in r.text, (method, url)
    assert native.stream_status("/api/demo/artem/stream") == 401
    assert state(owner, "artem") == before, "запросы без сессии героя изменили его счёт"

    # с сессией этого героя — открыто: сессия пришла в Set-Cookie с Path=/api, приложение отправляет её само
    open_session(native, "artem")
    assert native.jar["start_demo_artem"][1] == "/api"
    persona = ok(native.get("/api/personas/artem"))
    assert persona["balance"] == before["balance"]


# C65 (C30). Сессия одного героя не открывает данные другого: отказ, данные не возвращаются и не меняются
def test_c65_other_hero_session_is_refused_and_changes_nothing(auth_on):
    owner = hero_app("dima")
    goal_id, operation_id = _prepare(owner, "dima")
    before = state(owner, "dima")
    description = PERSONA_DATA["dima"]["description"]

    native = hero_app("artem", user_agent=UA_EXPO_GO)
    for method, url, body in _hero_requests("dima", goal_id, operation_id):
        r = native.request(method, url, json=body)
        assert r.status_code in (401, 403), (method, url, r.status_code, r.text[:200])
        assert '"balance"' not in r.text and description not in r.text, (method, url)
    assert native.stream_status("/api/demo/dima/stream") in (401, 403)
    assert state(owner, "dima") == before, "сессия другого героя изменила счёт"
    assert native.get("/api/personas/artem").status_code == 200, "контроль: своя сессия по-прежнему работает"


# C65 (C30). Подложенный токен другого героя — 403, счёт не меняется; отозванная сессия — 401
def test_c65_planted_token_is_403_and_revoked_session_is_401(auth_on):
    owner = hero_app("dima")
    reset(owner, "dima")
    before = state(owner, "dima")

    artem_app = hero_app("artem")
    artem_token = artem_app.jar["start_demo_artem"][0]

    thief = logged_in()
    thief.jar["start_demo_dima"] = (artem_token, "/api")
    for method, url, body in [
        ("GET", "/api/personas/dima", None),
        ("GET", "/api/personas/dima/transactions", None),
        ("POST", "/api/payments/topup", {"persona_id": "dima", "sender": "Мама", "amount": 100}),
        ("POST", "/api/payments/transfer", {"persona_id": "dima", "to": "+79990001234", "amount": 100}),
        ("POST", "/api/demo/dima/next", None),
    ]:
        r = thief.request(method, url, json=body)
        assert r.status_code == 403, (method, url, r.status_code, r.text[:200])
        assert '"balance"' not in r.text, (method, url)
    assert state(owner, "dima") == before, "подложенный токен изменил счёт"

    # «Сменить героя» / закрытие сессии: сервер удаляет cookie, сохранённая копия токена больше не действует
    r = artem_app.delete("/api/session/artem")
    assert r.status_code in (200, 204), r.status_code
    assert "start_demo_artem" not in artem_app.jar, "после DELETE /api/session сервер должен удалить cookie сессии"
    replay = logged_in()
    replay.jar["start_demo_artem"] = (artem_token, "/api")
    assert replay.get("/api/personas/artem").status_code == 401


# C65 (C59). Изменяющий запрос без Origin (как у нативного приложения) проходит, с Origin чужого сайта — 403
# и ничего не меняет: приложение проходит ту же проверку, а не обходит её
def test_c65_no_origin_passes_foreign_origin_is_403(auth_on):
    native = hero_app("katya")
    reset(native, "katya")
    before = balance(native, "katya")
    body = {"persona_id": "katya", "sender": "Мама", "amount": 100}
    r = native.post("/api/payments/topup", json=body, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and r.json().get("code") == "bad_origin", (r.status_code, r.text[:200])
    assert balance(native, "katya") == before
    ok(native.post("/api/payments/topup", json=body))
    assert balance(native, "katya") == before + 100


# ================================================================ C65 + C31: лимиты частоты действуют и для приложения

def _assert_429(r):
    assert r.status_code == 429, (r.request.url.path, r.status_code, r.text[:200])
    retry = r.headers.get("Retry-After")
    assert retry is not None and retry.strip().isdigit() and 0 < int(retry) <= 60, f"Retry-After: {retry!r}"
    assert '"balance"' not in r.text and not any(n.startswith("start_demo") for n in set_cookies(r))


def _apps(*persona_ids):
    """Три «телефона» с одного IP: разные User-Agent, у каждого свой вход и свои сессии."""
    apps = [hero_app(*persona_ids, user_agent=ua) for ua in (UA_ANDROID, UA_IOS, UA_EXPO_GO)]
    limiter.clear()  # открытие сессий при подготовке не должно съедать лимит, который проверяем
    return apps


# C65 (C31). Щит на сервере — не больше 20 проверок в минуту с одного IP; новая установка приложения
# (новый вход, новые cookie) счётчик не сбрасывает
def test_c65_rate_limit_shield_applies_to_app(auth_on):
    apps = _apps()
    for i in range(20):
        r = apps[i % 3].post("/api/shield/check", json={"text": f"скинь {300 + i} за пиццу"})
        assert r.status_code == 200, (i, r.status_code, r.text[:200])
    _assert_429(apps[0].post("/api/shield/check", json={"text": "скинь 300 за пиццу"}))
    _assert_429(logged_in(UA_IOS).post("/api/shield/check", json={"text": "скинь 300 за пиццу"}))


# C65 (C31). Ассистент (Снежа) — не больше 20 сообщений в минуту с одного IP
def test_c65_rate_limit_assistant_applies_to_app(auth_on):
    apps = _apps("katya")
    for i in range(20):
        r = apps[i % 3].post("/api/assistant/chat", json={"persona_id": "katya", "message": "привет", "history": []})
        assert r.status_code == 200, (i, r.status_code, r.text[:200])
    _assert_429(apps[1].post("/api/assistant/chat", json={"persona_id": "katya", "message": "привет", "history": []}))


# C65 (C31). Открытие сессии — не больше 30 в минуту с одного IP; сверх — 429 без cookie сессии
def test_c65_rate_limit_session_applies_to_app(auth_on):
    apps = _apps()
    for i in range(30):
        r = apps[i % 3].post("/api/session", json={"persona_id": PERSONAS[i % 5]})
        assert r.status_code == 200, (i, r.status_code, r.text[:200])
    _assert_429(apps[2].post("/api/session", json={"persona_id": "artem"}))


# ================================================================ C65: деньги меняет только сервер

# C65. У приложения нет способа записать баланс, операции, цели или XP напрямую: ни один такой запрос
# не проходит и ничего не меняет
def test_c65_app_cannot_write_balance_or_operations(auth_on):
    native = hero_app("artem")
    reset(native, "artem")
    goal_id = ok(native.get("/api/goals/artem"))[0]["id"]
    before = state(native, "artem")
    fake_tx = {"id": "x1", "amount": 1_000_000, "direction": "in", "counterparty": "Мама", "channel": "sbp"}
    rich = {"persona_id": "artem", "balance": 9_999_999, "transactions": [fake_tx], "xp": 100_000, "saved": 8000}
    attempts = [
        ("PUT", "/api/personas/artem", rich),
        ("PATCH", "/api/personas/artem", rich),
        ("POST", "/api/personas/artem", rich),
        ("POST", "/api/personas/artem/balance", rich),
        ("PUT", "/api/personas/artem/balance", rich),
        ("POST", "/api/personas/artem/transactions", fake_tx),
        ("PUT", "/api/personas/artem/transactions", [fake_tx]),
        ("PATCH", "/api/personas/artem/transactions", [fake_tx]),
        ("PUT", f"/api/goals/{goal_id}", {"persona_id": "artem", "saved": 8000}),
        ("PATCH", f"/api/goals/{goal_id}", {"persona_id": "artem", "saved": 8000}),
        ("PUT", "/api/progress/artem", {"xp": 100_000}),
        ("POST", "/api/progress/artem", {"xp": 100_000}),
        ("POST", "/api/accounts/artem", rich),
        ("POST", "/api/bank/artem", rich),
        ("POST", "/api/sync", rich),
        ("POST", "/api/state", rich),
        ("PUT", "/api/demo/artem", {"step_index": 4, "balance": 9_999_999}),
    ]
    for method, url, body in attempts:
        r = native.request(method, url, json=body)
        assert r.status_code >= 400, (method, url, r.status_code, r.text[:200])
        assert "9999999" not in r.text, (method, url)
    assert state(native, "artem") == before, "прямая запись изменила счёт героя"


# Поля, которыми клиент мог бы попытаться «подсказать» серверу результат: баланс, операции, риск, статус, XP
EXTRA = {
    "balance": 9_999_999,
    "new_balance": 9_999_999,
    "status": "ok",
    "risk": {"score": 0.0, "level": "low", "reasons": []},
    "score": 0.0,
    "level": "low",
    "flagged": False,
    "frozen": False,
    "intercept": None,
    "transaction": {"id": "x1", "amount": 1_000_000, "direction": "in", "counterparty": "Мама"},
    "transactions": [{"id": "x2", "amount": 1_000_000, "direction": "in", "counterparty": "Мама"}],
    "xp": 100_000,
    "saved": 999_999,
    "pushkin_balance": 999_999,
    "is_new_counterparty": False,
}


def _operations(native):
    goal_id = ok(native.get("/api/goals/artem"))[0]["id"]
    return {
        "пополнение": ("POST", "/api/payments/topup", {"persona_id": "artem", "sender": "Мама", "amount": 100}),
        "пополнение от незнакомца": ("POST", "/api/payments/topup",
                                     {"persona_id": "artem", "sender": "Неизвестный", "amount": 5000}),
        "оплата": ("POST", "/api/payments/pay",
                   {"persona_id": "artem", "merchant": "Кофейня", "category": "food", "amount": 50}),
        "перевод": ("POST", "/api/payments/transfer", {"persona_id": "artem", "to": "+79990001234", "amount": 30}),
        "копилка": ("POST", f"/api/goals/{goal_id}/deposit", {"persona_id": "artem", "amount": 100}),
        "новая цель": ("POST", "/api/goals", {"persona_id": "artem", "title": "Велосипед", "target": 5000}),
        "урок": ("POST", "/api/progress", {"persona_id": "artem", "lesson_id": "ndfl"}),
        "событие": ("POST", "/api/events", {"persona_id": "artem", "type": "salary"}),
        "сессия": ("POST", "/api/session", {"persona_id": "artem"}),
        "сброс": ("POST", "/api/personas/artem/reset", {}),
        "шаг сценария": ("POST", "/api/demo/artem/next", {}),
    }


# C65. Лишние поля в теле операции (balance, risk, status, transactions, xp…) не меняют её результат:
# состояние счёта такое же, как после того же запроса без них (или запрос отклонён и счёт не изменился)
@pytest.mark.parametrize("operation", ["пополнение", "пополнение от незнакомца", "оплата", "перевод", "копилка",
                                       "новая цель", "урок", "событие", "сессия", "сброс", "шаг сценария"])
def test_c65_extra_fields_do_not_change_operation_result(auth_on, operation):
    native = hero_app("artem")
    reset(native, "artem")
    method, url, body = _operations(native)[operation]
    r = native.request(method, url, json=body)
    assert r.status_code == 200, (operation, r.status_code, r.text[:200])
    clean = state(native, "artem", names=False)

    reset(native, "artem")
    before = state(native, "artem", names=False)
    method, url, body = _operations(native)[operation]  # id цели после сброса может быть новым
    r = native.request(method, url, json={**EXTRA, **body})
    if r.status_code == 422:
        assert state(native, "artem", names=False) == before, f"{operation}: отклонённый запрос изменил счёт"
    else:
        assert r.status_code == 200, (operation, r.status_code, r.text[:200])
        assert "9999999" not in r.text and "999999" not in r.text, (operation, r.text[:300])
        assert state(native, "artem", names=False) == clean, f"{operation}: поля клиента изменили результат операции"


# C65. Баланс меняется ровно на сумму серверной операции; баланс в ответе операции и при перечитывании
# (так приложение обновляет свою копию счёта) — одно и то же серверное число
def test_c65_balance_moves_only_by_server_operations(auth_on):
    native = hero_app("katya")
    ok(native.post("/api/personas/katya/reset"))  # без сброса сценария: он сам начисляет зарплату первого шага
    start = balance(native, "katya")
    assert start == PERSONA_DATA["katya"]["balance"], "после сброса — баланс из content/personas.json"
    tx_count = len(ok(native.get("/api/personas/katya/transactions")))

    expected = start
    for url, body, delta in [
        ("/api/payments/topup", {"persona_id": "katya", "sender": "Мама", "amount": 100}, +100),
        ("/api/payments/pay", {"persona_id": "katya", "merchant": "Кофейня", "category": "food", "amount": 40}, -40),
        ("/api/payments/transfer", {"persona_id": "katya", "to": "Аня (подруга)", "amount": 25}, -25),
    ]:
        result = ok(native.post(url, json=body))
        assert result["status"] == "ok", (url, result)
        expected += delta
        assert result["balance"] == expected, (url, result["balance"], expected)
        assert balance(native, "katya") == expected, f"{url}: перечитанный баланс не совпал с серверным"
        transactions = ok(native.get("/api/personas/katya/transactions"))
        tx_count += 1
        assert len(transactions) == tx_count, f"{url}: операция должна добавить ровно одну запись"

    goal = ok(native.get("/api/goals/katya"))[0]
    deposit = ok(native.post(f"/api/goals/{goal['id']}/deposit", json={"persona_id": "katya", "amount": 10}))
    expected -= 10
    assert deposit["balance"] == expected == balance(native, "katya")
    assert next(g for g in ok(native.get("/api/goals/katya")) if g["id"] == goal["id"])["saved"] == goal["saved"] + 10


# C65. Перехват решает сервер: присланные приложением «низкий риск» и «status: ok» не проводят транзит
# чужих денег; баланс не меняется. После «Это мои деньги» (confirmed — поле контракта) перевод проводит сервер
# ровно на сумму перевода
def test_c65_server_decides_intercept_not_app(auth_on):
    native = hero_app("artem")
    reset(native, "artem")
    ok(native.post("/api/demo/artem/next"))
    incoming = next(e for step in ARTEM_SCENARIO["steps"] for e in step.get("bank_events", []) if e["type"] == "incoming")
    assert any(t["direction"] == "in" and t["amount"] == incoming["amount"]
               for t in ok(native.get("/api/personas/artem/transactions"))), "контроль: зачисление по сценарию пришло"
    before = state(native, "artem")

    body = {"persona_id": "artem", "to": "+79990001234", "amount": 27000}
    result = ok(native.post("/api/payments/transfer", json={**EXTRA, **body}))
    assert result["status"] == "intercepted", f"транзит прошёл по «подсказке» клиента: {result}"
    assert result["risk"]["level"] == "high", result["risk"]
    assert result["balance"] == before["balance"]
    assert state(native, "artem")["balance"] == before["balance"]
    assert state(native, "artem")["transactions"] == before["transactions"], "перехваченный перевод записан в операции"

    result = ok(native.post("/api/payments/transfer", json={**body, "confirmed": True}))
    assert result["status"] == "ok", result
    assert balance(native, "artem") == before["balance"] - 27000


# C65. Шаг сценария применяет зачисления из сценария на сервере: присланные приложением события банка,
# баланс и номер шага ничего не меняют
def test_c65_scenario_step_money_comes_from_server(auth_on):
    native = hero_app("artem")
    reset(native, "artem")
    start = balance(native, "artem")
    ok(native.post("/api/demo/artem/next"))
    clean = state(native, "artem")
    first_step_money = sum(e["amount"] if e["type"] == "incoming" else -e["amount"]
                           for e in ARTEM_SCENARIO["steps"][1].get("bank_events", []))
    assert clean["balance"] == start + first_step_money, "контроль: шаг сценария применил деньги из content/"

    reset(native, "artem")
    forged = {"bank_events": [{"type": "incoming", "amount": 9_999_999, "counterparty": "Мама"}],
              "balance": 9_999_999, "step_index": 4, "chat": [{"sender": "system", "text": "+9 999 999 ₽"}]}
    r = native.post("/api/demo/artem/next", json=forged)
    assert r.status_code in (200, 422), (r.status_code, r.text[:200])
    if r.status_code == 200:
        assert "9999999" not in r.text and "9 999 999" not in r.text
        assert state(native, "artem") == clean, "присланные события банка изменили шаг сценария"


# ================================================================ C65: тот же путь по настоящему HTTP

def _raw(port, method, path, body=None, cookies=None):
    """HTTP-запрос как у приложения: без Origin и Referer, cookie — из словаря клиента."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    headers = {"User-Agent": UA_ANDROID, "Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    matching = [f"{n}={v}" for n, (v, p) in (cookies or {}).items() if _path_matches(path.split("?")[0], p)]
    if matching:
        headers["Cookie"] = "; ".join(matching)
    conn.request(method, path, body=data, headers=headers)
    resp = conn.getresponse()
    payload = resp.read()
    for raw in resp.msg.get_all("Set-Cookie") or []:
        parts = [p.strip() for p in raw.split(";")]
        name, _, value = parts[0].partition("=")
        attrs = {"value": value}
        for part in parts[1:]:
            key, sep, val = part.partition("=")
            attrs[key.strip().lower()] = val.strip() if sep else True
        if cookies is not None:
            if _is_deleted(attrs):
                cookies.pop(name.strip(), None)
            else:
                cookies[name.strip()] = (value, attrs.get("path", "/"))
    conn.close()
    try:
        parsed = json.loads(payload) if payload else None
    except ValueError:
        parsed = None
    return resp.status, parsed, payload.decode("utf-8", "replace")


@pytest.fixture
def live_server(auth_on):
    """uvicorn с приложением в отдельном потоке на 127.0.0.1 (как в test_auth.py); вход включён."""
    import uvicorn

    loggers = ("uvicorn", "uvicorn.error", "uvicorn.access", "uvicorn.asgi")
    levels = {name: logging.getLogger(name).level for name in loggers}
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", log_config=None, access_log=False,
                            ws="none")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 30
    while not server.started:
        assert thread.is_alive(), "uvicorn не запустился"
        assert time.monotonic() < deadline, "uvicorn не запустился за 30 с"
        time.sleep(0.05)
    try:
        yield port
    finally:
        server.should_exit = True
        thread.join(15)
        sock.close()
        for name, level in levels.items():
            logging.getLogger(name).setLevel(level)


# C65. Весь путь приложения по настоящему HTTP: вход → сессия героя → данные → операция → Щит и Снежа → «Выйти»
@pytest.mark.enable_socket
@pytest.mark.allow_hosts(["127.0.0.1"])
def test_c65_app_flow_over_real_http(live_server):
    port, jar = live_server, {}

    status, body, _ = _raw(port, "GET", "/api/personas", cookies=jar)
    assert status == 401 and body.get("code") == "auth_required"
    status, body, _ = _raw(port, "POST", "/api/auth/login", {"username": "jury", "password": PASSWORD}, jar)
    assert status == 200 and "start_auth" in jar, (status, body)
    status, body, text = _raw(port, "GET", "/api/personas", cookies=jar)
    assert status == 200 and "balance" not in text

    status, body, _ = _raw(port, "GET", "/api/personas/artem", cookies=jar)
    assert status == 401 and body.get("code") in ("session_required", "session_expired"), (status, body)
    status, body, _ = _raw(port, "POST", "/api/session", {"persona_id": "artem"}, jar)
    assert status == 200 and jar.get("start_demo_artem", ("", ""))[1] == "/api", (status, jar.keys())

    assert _raw(port, "POST", "/api/personas/artem/reset", None, jar)[0] == 200
    start = _raw(port, "GET", "/api/personas/artem", cookies=jar)[1]["balance"]
    status, body, _ = _raw(port, "POST", "/api/payments/topup",
                           {"persona_id": "artem", "sender": "Мама", "amount": 100, "balance": 9_999_999}, jar)
    assert status == 200 and body["balance"] == start + 100, (status, body)
    assert _raw(port, "GET", "/api/personas/artem", cookies=jar)[1]["balance"] == start + 100

    assert _raw(port, "POST", "/api/shield/check", {"text": "скинь 300 за пиццу"}, jar)[0] == 200
    status, body, _ = _raw(port, "POST", "/api/assistant/chat",
                           {"persona_id": "artem", "message": "привет", "history": []}, jar)
    assert status == 200 and body.get("reply"), (status, body)

    saved = dict(jar)
    status, _, _ = _raw(port, "POST", "/api/auth/logout", None, jar)
    assert status < 300 and "start_auth" not in jar
    status, body, _ = _raw(port, "GET", "/api/personas/artem", cookies=saved)
    assert status == 401 and body.get("code") == "auth_required", "после «Выйти» сохранённые cookie ещё действуют"


# ================================================================ C65: /app/ в nginx — тот же вход и та же CSP

def _nginx_tokens(text: str):
    """Токены nginx: слова и строки в кавычках, `;`, `{`, `}`; комментарии отброшены."""
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
        elif ch == "#":
            while i < n and text[i] != "\n":
                i += 1
        elif ch in ";{}":
            yield ch
            i += 1
        elif ch in "\"'":
            j = i + 1
            while j < n and text[j] != ch:
                j += 2 if text[j] == "\\" else 1
            yield text[i + 1:j]
            i = j + 1
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in ";{}":
                j += 1
            yield text[i:j]
            i = j


def _nginx_parse(text: str) -> list:
    """Дерево: [(имя, [аргументы], дети | None)]."""
    tokens = list(_nginx_tokens(text))
    pos = 0

    def block() -> list:
        nonlocal pos
        items, words = [], []
        while pos < len(tokens):
            tok = tokens[pos]
            pos += 1
            if tok == ";":
                items.append((words[0], words[1:], None))
                words = []
            elif tok == "{":
                name, args = words[0], words[1:]
                words = []
                items.append((name, args, block()))
            elif tok == "}":
                return items
            else:
                words.append(tok)
        return items

    return block()


@pytest.fixture(scope="module")
def server():
    tree = _nginx_parse(NGINX.read_text(encoding="utf-8"))
    servers = [sub for name, _, sub in tree if name == "server" and sub is not None]
    assert len(servers) == 1, "в frontend/nginx.conf ожидается один server"
    return servers[0]


def _directives(children, name):
    return [args for n, args, sub in children if n == name and sub is None]


def select_location(server_children, uri):
    """Какой location nginx выберет для uri: точное «=», затем самый длинный префикс (с «^~» — сразу он),
    затем регулярные выражения по порядку в файле; если ни одно не подошло — самый длинный префикс."""
    locations = [(args, sub) for name, args, sub in server_children if name == "location" and sub is not None]
    for args, sub in locations:
        if args[0] == "=" and args[1] == uri:
            return args, sub
    best = None
    for args, sub in locations:
        if args[0] in ("=", "~", "~*") or args[0].startswith("@"):
            continue
        stop = args[0] == "^~"
        prefix = args[1] if stop else args[0]
        if uri.startswith(prefix) and (best is None or len(prefix) > len(best[0])):
            best = (prefix, stop, args, sub)
    if best and best[1]:
        return best[2], best[3]
    for args, sub in locations:
        if args[0] in ("~", "~*") and re.search(args[1], uri, re.IGNORECASE if args[0] == "~*" else 0):
            return args, sub
    return (best[2], best[3]) if best else (None, None)


def effective_headers(server_children, location_children) -> dict:
    """add_header, которые реально уйдут: свои у location или (если своих нет) — уровня server.
    Значение — (строка, есть ли always)."""
    own = _directives(location_children, "add_header")
    source = own if own else _directives(server_children, "add_header")
    return {args[0].lower(): (args[1], "always" in args[2:]) for args in source}


SECURITY_HEADERS = ["content-security-policy", "x-content-type-options", "referrer-policy", "permissions-policy",
                    "x-frame-options", "cross-origin-opener-policy", "cross-origin-resource-policy",
                    "strict-transport-security"]

# Пути веб-версии приложения: страница, маршруты Expo Router, статика бандла, шрифты, манифест и иконки PWA
# (такие пути веб-версия запрашивает в браузере — видно в сетевом журнале при проверке c65_check.mjs),
# а также имена файлов страницы входа сайта внутри /app/ — они не должны открываться без входа
APP_PATHS = [
    "/app/", "/app/index.html", "/app/welcome", "/app/login", "/app/shield", "/app/assistant", "/app/care",
    "/app/_expo/static/js/web/entry-96ee84a2ef9e042366d50b6d606e48a1.js",
    "/app/_expo/static/js/web/__common-41f6ad9bf4bcb4309099638658c28983.js",
    "/app/_expo/static/css/web-0123456789abcdef.css",
    "/app/assets/node_modules/@expo-google-fonts/manrope/400Regular/Manrope_400Regular.ttf",
    "/app/assets/assets/images/icon.png",
    "/app/manifest.json", "/app/icons/apple-touch-icon.png", "/app/icons/icon-192.png", "/app/nonce.js",
    "/app/web.css", "/app/favicon.ico", "/app/metadata.json",
    "/app/login.html", "/app/login.js", "/app/login.css", "/app/theme-init.js", "/app/favicon.svg",
    "/app/_auth", "/app/api/personas", "/app/assets", "/app/_expo",
]
SITE_PATHS = ["/", "/u/artem", "/index.html", "/assets/index-0123abcd.js"]


def _final_location(server_children, uri, seen=()):
    """location, который отдаст содержимое для uri: если выбранный отвечает `return 3xx /путь` (фаза rewrite —
    до auth_request), то содержимого нет, и проверяется location пути редиректа."""
    args, sub = select_location(server_children, uri)
    assert sub is not None, f"{uri}: nginx не нашёл бы location"
    returns = _directives(sub, "return")
    if returns:
        code, target = returns[0][0], (returns[0][1] if len(returns[0]) > 1 else "")
        assert code in ("301", "302", "303", "307", "308"), f"{uri}: location {args} отвечает {returns[0]} без входа"
        assert target.startswith("/") and target not in seen, f"{uri}: редирект {target}"
        return _final_location(server_children, target, seen + (uri,))
    return args, sub


# C65. Все пути веб-версии /app/ проходят ту же проверку входа, что сайт: auth_request на ту же внутреннюю проверку
# (/_auth → /api/auth/check бэкенда) и без входа — на страницу входа (error_page 401 = @login)
def test_c65_nginx_app_is_behind_same_auth_request(server):
    site_args, site = select_location(server, "/")
    site_auth = _directives(site, "auth_request")
    site_error = _directives(site, "error_page")
    assert site_auth == [["/_auth"]], f"контроль: у сайта auth_request /_auth, а не {site_auth}"
    assert ["401", "=", "@login"] in site_error

    _, check = select_location(server, "/_auth")
    assert _directives(check, "internal") == [[]], "/_auth должен быть только внутренним"
    assert _directives(check, "proxy_pass") == [["http://backend:8000/api/auth/check"]]
    login_loc = next(sub for name, args, sub in server if name == "location" and args == ["@login"])
    assert any(r[0] == "302" and r[1].startswith("/login.html") for r in _directives(login_loc, "return"))

    for uri in ["/app"] + APP_PATHS:
        args, sub = _final_location(server, uri)
        assert _directives(sub, "auth_request") == site_auth, f"{uri}: location {args} без auth_request сайта"
        assert ["401", "=", "@login"] in _directives(sub, "error_page"), f"{uri}: location {args} без входа"
        assert not any(a and a[0] == "off" for a in _directives(sub, "auth_request")), uri
        assert not _directives(sub, "proxy_pass"), f"{uri}: location {args} проксирует мимо API-проверок"


# C65. /app/ отдаётся с той же CSP и теми же заголовками безопасности, что сайт, — дословно и с `always`
# (заголовки уходят и на ответы с ошибкой)
def test_c65_nginx_app_has_same_csp_and_security_headers_as_site(server):
    site_headers = {}
    for uri in SITE_PATHS:
        _, sub = _final_location(server, uri)
        headers = effective_headers(server, sub)
        site_headers.setdefault("ref", headers)
        for name in SECURITY_HEADERS:
            assert name in headers, f"контроль: у сайта ({uri}) нет {name}"
            assert headers[name] == site_headers["ref"][name], f"контроль: у страниц сайта разные {name}"
    reference = site_headers["ref"]
    server_level = {a[0].lower(): (a[1], "always" in a[2:]) for a in _directives(server, "add_header")}

    for uri in ["/app"] + APP_PATHS:
        args, sub = _final_location(server, uri)
        headers = effective_headers(server, sub)
        for name in SECURITY_HEADERS:
            assert name in headers, f"{uri} ({args}): нет заголовка {name}"
            assert headers[name] == reference[name], \
                f"{uri} ({args}): {name} отличается от сайта:\n  app:  {headers[name]}\n  сайт: {reference[name]}"
            assert headers[name][1], f"{uri} ({args}): {name} без always"
            if name in server_level:
                assert headers[name] == server_level[name], f"{uri}: {name} отличается от уровня server"


# C65 (C36). Встроенные стили веб-версии разрешены только nonce'ом этого ответа: тот же одноразовый $request_id
# стоит и в CSP, и в подстановке на страницу (sub_filter), и только для страницы /app/, а не для статики
def test_c65_nginx_app_page_nonce_is_csp_nonce(server):
    _, page = _final_location(server, "/app/")
    csp = effective_headers(server, page)["content-security-policy"][0]
    nonces = re.findall(r"'nonce-([^']+)'", csp)
    assert nonces, f"в CSP страницы /app/ нет nonce: {csp}"
    assert all(n == "$request_id" for n in nonces), f"nonce в CSP должен быть одноразовым ($request_id): {nonces}"
    style = next(d for d in csp.split(";") if d.strip().startswith("style-src")).split()
    assert "'unsafe-inline'" not in style, style
    subs = _directives(page, "sub_filter")
    assert subs and all(s[1] == "$request_id" for s in subs), f"на страницу подставляется не nonce CSP: {subs}"
    for uri in ("/app/_expo/static/js/web/entry-96ee84a2ef9e042366d50b6d606e48a1.js",
                "/app/assets/node_modules/@expo-google-fonts/manrope/400Regular/Manrope_400Regular.ttf"):
        _, static = _final_location(server, uri)
        assert not _directives(static, "sub_filter"), f"{uri}: nonce не должен попадать в статику"
