"""Тесты на утверждения C54–C60 о закрытом стенде (docs/security/claims.md, раздел 4а).

Написаны отдельной сессией по тексту утверждений, а не по коду. Вход включается на время теста через
monkeypatch (settings читаются в момент запроса); хэши паролей в тестах — scrypt с N = 2^14 ради скорости,
кроме тестов, которые проверяют сами параметры хэша (C55). Только стандартная библиотека и зависимости
из requirements.txt. Тесты C60 поднимают настоящий uvicorn на 127.0.0.1 — для CI с --disable-socket
они помечены enable_socket / allow_hosts.
"""

import base64
import binascii
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.security.auth import hash_password
from app.services import store
from app.services.bank import bank

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent

PASSWORD = "Жюри-пароль-2026!"
TEAM_PASSWORD = "командный-пароль-team"
SECRET = "тестовый-ключ-подписи-cookie-" + "k" * 40
BAD_CREDENTIALS = "Неверный логин или пароль"


# ---------------------------------------------------------------- помощники

@pytest.fixture(scope="module")
def hashes():
    return {"jury": hash_password(PASSWORD, n=2**14), "team": hash_password(TEAM_PASSWORD, n=2**14)}


def users(**entries) -> str:
    return ",".join(f"{login}={hashed}" for login, hashed in entries.items())


@pytest.fixture
def auth_on(monkeypatch, hashes):
    """Вход на стенд включён: два пользователя, свой ключ подписи, cookie без Secure (TestClient ходит по http)."""
    monkeypatch.setattr(settings, "site_auth", True)
    monkeypatch.setattr(settings, "site_users", users(jury=hashes["jury"], team=hashes["team"]))
    monkeypatch.setattr(settings, "auth_secret", SECRET)
    monkeypatch.setattr(settings, "cookie_secure", False)
    return hashes


def new_client() -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


def login(client, username="jury", password=PASSWORD, headers=None):
    return client.post("/api/auth/login", json={"username": username, "password": password}, headers=headers or {})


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


def auth_cookie(response) -> str:
    assert response.status_code < 300, (response.status_code, response.text[:200])
    cookie = set_cookies(response).get("start_auth")
    assert cookie and cookie["value"], "после входа должна прийти cookie start_auth"
    return cookie["value"]


def check(cookie) -> int:
    """GET /api/auth/check с этой cookie — новым клиентом, чтобы cookie шла именно та, что передали."""
    return new_client().get("/api/auth/check", headers={"Cookie": f"start_auth={cookie}"}).status_code


def stream_status(client, url, timeout=5.0):
    """SSE в TestClient не заканчивается сам: запрос в отдельном потоке; None — ответа не было за timeout."""
    box = {}

    def run():
        try:
            with client.stream("GET", url) as r:
                box["status"] = r.status_code
        except BaseException as exc:  # noqa: BLE001 — передаём в тест
            box["error"] = exc

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    thread.join(timeout)
    if "error" in box:
        raise box["error"]
    return box.get("status")


def snapshot(persona_id) -> str:
    return json.dumps(store.to_state(bank.get(persona_id)), ensure_ascii=False, sort_keys=True, default=str)


def _compose_env(name: str, service: str) -> dict:
    """environment сервиса из docker-compose*.yml (без PyYAML — его нет в зависимостях CI): ключ → значение как есть."""
    env, in_service, in_env, env_indent = {}, False, False, None
    for line in (ROOT / name).read_text(encoding="utf-8").splitlines():
        text = line.split(" #", 1)[0].rstrip()
        if not text.strip() or text.lstrip().startswith("#"):
            continue
        indent = len(text) - len(text.lstrip())
        if indent == 2 and text.strip().endswith(":"):
            in_service, in_env = text.strip()[:-1] == service, False
            continue
        if not in_service:
            continue
        if text.strip() == "environment:":
            in_env, env_indent = True, None
            continue
        if in_env:
            env_indent = indent if env_indent is None else env_indent
            if indent < env_indent:
                in_env = False
            elif indent == env_indent:
                key, _, value = text.strip().partition(":")
                env[key.strip()] = value.strip()
    assert env, f"{name}: у сервиса {service} не найден environment"
    return env


def _decodings(text: str) -> list:
    """Возможные байты строки: hex, base64, base64url (с дополнением и без)."""
    out = []
    if re.fullmatch(r"[0-9a-fA-F]+", text) and len(text) % 2 == 0:
        out.append(bytes.fromhex(text))
    for decode in (base64.b64decode, base64.urlsafe_b64decode):
        try:
            out.append(decode(text + "=" * (-len(text) % 4)))
        except (binascii.Error, ValueError):
            pass
    return out


def scrypt_matches(password: str, entry: str) -> bool:
    """entry = scrypt:N:r:p:соль:хэш — совпадает ли с hashlib.scrypt(password)."""
    _, n, r, p, salt, digest = entry.split(":")
    for salt_bytes in _decodings(salt) or [salt.encode()]:
        for digest_bytes in _decodings(digest):
            computed = hashlib.scrypt(password.encode(), salt=salt_bytes, n=int(n), r=int(r), p=int(p),
                                      dklen=len(digest_bytes), maxmem=256 * 1024 * 1024)
            if computed == digest_bytes:
                return True
    return False


# ================================================================ C54 — без входа /api закрыт, nginx тоже

CLOSED = [
    ("GET", "/api/personas", None),
    ("GET", "/api/personas/artem", None),
    ("GET", "/api/personas/artem/transactions", None),
    ("GET", "/api/demo/scenarios", None),
    ("GET", "/api/demo/artem", None),
    ("POST", "/api/demo/artem/next", None),
    ("GET", "/api/lessons", None),
    ("GET", "/api/lessons/ndfl", None),
    ("GET", "/api/quest/drop_job", None),
    ("GET", "/api/sos/branches", None),
    ("GET", "/api/sos/legal", None),
    ("GET", "/api/pushkin/offers", None),
    ("POST", "/api/shield/check", {"text": "Подработка: прими перевод и переведи дальше"}),
    ("POST", "/api/session", {"persona_id": "artem"}),
    ("DELETE", "/api/session/artem", None),
    ("POST", "/api/payments/topup", {"persona_id": "artem", "sender": "Мама", "amount": 100}),
    ("POST", "/api/assistant/chat", {"persona_id": "artem", "message": "привет", "history": []}),
    ("GET", "/api/metrics/summary?persona_id=artem", None),
    ("PUT", "/api/personas/artem", {}),
    ("GET", "/api/avatar/artem", None),
    ("PUT", "/api/avatar", {"persona_id": "artem", "selected": {"hair": "hair_long"}}),
    # несуществующие пути тоже закрыты (наружу не видно, какие маршруты есть)
    ("GET", "/api/no-such-endpoint", None),
    ("POST", "/api/no-such-endpoint", {}),
    ("GET", "/api/docs", None),
    ("GET", "/api/openapi.json", None),
    # исключения — ровно /api/health и /api/auth/*, а не всё, что начинается так же
    ("GET", "/api/healthz", None),
    ("GET", "/api/health-check", None),
    ("GET", "/api/authx", None),
    ("GET", "/api/auth-bypass", None),
]


def test_c54_api_requires_login_except_health_and_auth(auth_on):
    client = new_client()
    for method, url, body in CLOSED:
        r = client.request(method, url, json=body)
        assert r.status_code == 401, (method, url, r.status_code, r.text[:200])
        assert r.json().get("code") == "auth_required", (method, url, r.text[:200])
        assert '"balance"' not in r.text and "Артём" not in r.text, (method, url)
    assert stream_status(client, "/api/demo/artem/stream") == 401

    assert client.get("/api/health").status_code == 200
    status = client.get("/api/auth/status")
    assert status.status_code == 200 and status.json() == {"enabled": True, "user": None}
    assert client.get("/api/auth/check").status_code == 401


def test_c54_after_login_api_opens(auth_on):
    client = new_client()
    auth_cookie(login(client))
    assert client.get("/api/personas").status_code == 200
    assert client.get("/api/lessons").status_code == 200
    assert client.get("/api/auth/status").json() == {"enabled": True, "user": "jury"}


def test_c54_demo_session_does_not_replace_login(monkeypatch, auth_on):
    # сессия героя, открытая до включения входа, без входа на стенд ничего не открывает
    monkeypatch.setattr(settings, "site_auth", False)
    client = new_client()
    assert client.post("/api/session", json={"persona_id": "artem"}).status_code == 200
    assert client.get("/api/personas/artem").status_code == 200
    monkeypatch.setattr(settings, "site_auth", True)
    r = client.get("/api/personas/artem")
    assert r.status_code == 401 and r.json().get("code") == "auth_required"


def _strip_comments(conf: str) -> str:
    return re.sub(r"#[^\n]*", "", conf)


def _locations(conf: str) -> dict:
    """location <аргументы> → тело блока."""
    text = _strip_comments(conf)
    out = {}
    for m in re.finditer(r"location\s+([^{;]+?)\s*\{", text):
        depth, i = 1, m.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        out[m.group(1).strip()] = text[m.end():i - 1]
    return out


def test_c54_nginx_serves_pages_and_static_only_after_login():
    nginx = (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    locations = _locations(nginx)
    assert "auth_request off" not in _strip_comments(nginx)

    # страницы (SPA) и статика — только через проверку входа, без входа — редирект на страницу входа
    for key in ("/", "/assets/"):
        assert key in locations, f"нет location {key}"
        assert re.search(r"\bauth_request\s+/_auth\s*;", locations[key]), key
        assert re.search(r"\berror_page\s+401\s*=\s*@login\s*;", locations[key]), key
    assert re.search(r"\breturn\s+302\s+/login\.html", locations["@login"])
    check_location = locations["= /_auth"]
    assert re.search(r"\binternal\s*;", check_location)
    assert re.search(r"\bproxy_pass\s+http://backend:8000/api/auth/check\s*;", check_location)

    # файлы страницы входа — она сама и то, что она подключает (src/href на свои пути)
    login_html = (ROOT / "frontend" / "public" / "login.html").read_text(encoding="utf-8")
    login_files = {"login.html"} | {ref.lstrip("/") for ref in re.findall(r'(?:src|href)="(/[^"/?#]+)"', login_html)}

    # всё, что открыто без auth_request: API (его бэкенд закрывает сам, C54) и страница входа с её файлами
    open_files = set()
    for args, body in locations.items():
        if args in ("= /_auth", "@login") or re.search(r"\bauth_request\s+/_auth\s*;", body):
            continue
        if "proxy_pass" in body:
            assert args.split()[-1].startswith("/api/"), f"location {args}: прокси без проверки входа не в /api/"
            assert re.search(r"\bproxy_pass\s+http://backend:8000\s*;", body), args
            continue
        m = re.fullmatch(r"~\*?\s*\^/\((.+)\)\$", args)
        assert m, f"location {args} открыт без входа"
        for alternative in m.group(1).split("|"):
            name = alternative.replace("\\.", ".")
            assert re.fullmatch(r"[\w.-]+", name), f"без входа открыт шаблон, а не файл: {alternative}"
            open_files.add(name)
    assert "login.html" in open_files, "страница входа должна быть открыта"
    assert open_files <= login_files, f"без входа открыты не файлы страницы входа: {open_files - login_files}"


# ================================================================ C55 — пароли только хэшем scrypt

def test_c55_users_cli_stores_scrypt_hash_n15_r8():
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PERSIST_STATE": "0", "SITE_AUTH": "0"}
    out = subprocess.run([sys.executable, "-m", "app.security.users", "add", "jury", "--generate"], cwd=BACKEND,
                         env=env, capture_output=True, text=True, encoding="utf-8", timeout=180,
                         stdin=subprocess.DEVNULL)
    assert out.returncode == 0, out.stderr[-2000:]
    lines = [line.strip() for line in out.stdout.splitlines() if line.strip().startswith("jury=")]
    assert len(lines) == 1, out.stdout
    entry = lines[0].removeprefix("jury=")
    parts = entry.split(":")
    assert parts[0] == "scrypt" and len(parts) == 6, entry
    assert int(parts[1]) == 2**15 and int(parts[2]) == 8, f"параметры scrypt: N={parts[1]}, r={parts[2]}"

    # пароль показан один раз (stderr) — и именно его хэш записан в строку для SITE_USERS
    candidates = set()
    for line in out.stderr.splitlines():
        for token in line.split() + [line.strip()]:
            candidates |= {token, token.strip("\"'«»():,.;")}
    matched = [c for c in candidates if c and scrypt_matches(c, entry)]
    assert matched, "в stderr нет пароля, хэш которого записан в строку jury=scrypt:..."
    assert matched[0] not in out.stdout, "пароль не должен попадать в строку для SITE_USERS"


def test_c55_hash_password_default_is_scrypt_n15_r8():
    hashed = hash_password("пароль-для-проверки-параметров")
    parts = hashed.split(":")
    assert parts[0] == "scrypt" and int(parts[1]) == 2**15 and int(parts[2]) == 8, hashed
    assert scrypt_matches("пароль-для-проверки-параметров", hashed)
    assert "пароль-для-проверки-параметров" not in hashed
    assert hash_password("пароль-для-проверки-параметров") != hashed, "у каждого хэша своя соль"


def test_c55_plaintext_password_in_site_users_does_not_log_in(monkeypatch, auth_on):
    monkeypatch.setattr(settings, "site_users", f"jury={PASSWORD}")
    r = login(new_client())
    assert r.status_code >= 400, r.status_code
    assert "start_auth" not in set_cookies(r)


def test_c55_wrong_login_and_wrong_password_get_same_answer(auth_on):
    client = new_client()
    attempts = {
        "неверный логин": login(client, "nobody", PASSWORD),
        "неверный пароль": login(client, "jury", "не тот пароль"),
        "пароль другого": login(client, "jury", TEAM_PASSWORD),
    }
    answers = set()
    for name, r in attempts.items():
        assert r.status_code == 401, (name, r.status_code)
        assert r.json().get("detail") == BAD_CREDENTIALS, (name, r.text)
        assert r.json().get("code") == "bad_credentials", (name, r.text)
        assert "start_auth" not in set_cookies(r), name
        answers.add((r.status_code, r.text))
    assert len(answers) == 1, f"ответы различаются: {answers}"

    # пустой пароль может отсекаться проверкой формы — но одинаково для существующего и выдуманного логина
    existing, missing = login(client, "jury", ""), login(client, "nobody", "")
    assert (existing.status_code, existing.text) == (missing.status_code, missing.text)
    assert existing.status_code >= 400 and "start_auth" not in set_cookies(existing)


# ================================================================ C56 — cookie входа

def test_c56_cookie_flags(monkeypatch, auth_on):
    assert type(settings).model_fields["cookie_secure"].get_default(call_default_factory=True) is True, \
        "по умолчанию COOKIE_SECURE должен быть включён"

    cookie = set_cookies(login(new_client()))["start_auth"]
    assert cookie.get("httponly") is True
    assert str(cookie.get("samesite", "")).lower() == "strict"
    assert "secure" not in cookie  # COOKIE_SECURE выключен в тесте

    monkeypatch.setattr(settings, "cookie_secure", True)
    cookie = set_cookies(login(new_client()))["start_auth"]
    assert cookie.get("secure") is True
    assert cookie.get("httponly") is True and str(cookie.get("samesite", "")).lower() == "strict"

    # на prod-стенде Secure включён, если его не выключили явно
    value = _compose_env("docker-compose.prod.yml", "backend").get("COOKIE_SECURE", "")
    assert re.fullmatch(r"(?i)\"?true\"?|\$\{COOKIE_SECURE:-true\}", value), f"COOKIE_SECURE в prod: {value!r}"


B64URL = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"


def _flip(value: str, index: int) -> str:
    """Меняет символ так, чтобы изменились значимые биты (и в hex, и в base64url)."""
    ch = value[index]
    if ch in B64URL:
        new = B64URL[B64URL.index(ch) ^ 32]
    else:
        new = "A" if ch != "A" else "B"
    return value[:index] + new + value[index + 1:]


def _signed_with_hmac_sha256(value: str, secret: str) -> bool:
    """Есть ли в cookie подпись = HMAC-SHA256(secret, данные cookie) — в hex или base64(url), над данными как есть
    или над их раскодированным видом."""
    for sep in ".:|~!":
        if sep not in value:
            continue
        message, tag = value.rsplit(sep, 1)
        tags = [t for t in _decodings(tag) if len(t) == 32]
        messages = [message.encode(), *_decodings(message)]
        for msg in messages:
            if hmac.new(secret.encode(), msg, hashlib.sha256).digest() in tags:
                return True
    return False


def test_c56_cookie_is_signed_and_tampering_is_401(monkeypatch, auth_on):
    cookie = auth_cookie(login(new_client()))
    assert check(cookie) == 204
    assert _signed_with_hmac_sha256(cookie, SECRET), f"подпись cookie — не HMAC-SHA256 ключом AUTH_SECRET: {cookie!r}"

    tampered = {
        "первый символ": _flip(cookie, 0),
        "середина": _flip(cookie, len(cookie) // 2),
        "предпоследний": _flip(cookie, len(cookie) - 2),
        "без последнего": cookie[:-1],
        "лишний символ": cookie + "A",
        "без подписи": re.split(r"[.:|~!]", cookie)[0],
        "пустая": "",
        "случайная": secrets.token_urlsafe(48),
    }
    # подмена пользователя в данных cookie при старой подписи
    if "jury" in cookie:
        tampered["другой пользователь"] = cookie.replace("jury", "team")
    for part in re.split(r"[.:|~!]", cookie):
        for decoded in _decodings(part):
            if b"jury" in decoded:
                swapped = base64.urlsafe_b64encode(decoded.replace(b"jury", b"team")).decode().rstrip("=")
                tampered["другой пользователь в данных"] = cookie.replace(part, swapped)
    for name, value in tampered.items():
        if value != cookie:
            assert check(value) == 401, name
            r = new_client().get("/api/personas", headers={"Cookie": f"start_auth={value}"})
            assert r.status_code == 401, name

    # подпись зависит от AUTH_SECRET: с другим ключом та же cookie не принимается
    monkeypatch.setattr(settings, "auth_secret", SECRET + "-другой")
    assert check(cookie) == 401
    monkeypatch.setattr(settings, "auth_secret", SECRET)
    assert check(cookie) == 204


def test_c56_expired_cookie_is_401(monkeypatch, auth_on):
    monkeypatch.setattr(settings, "auth_ttl_hours", 1)  # настройка в целых часах
    cookie = auth_cookie(login(new_client()))
    assert check(cookie) == 204
    real_time = time.time
    monkeypatch.setattr(time, "time", lambda: real_time() + 30 * 60)  # через полчаса — ещё действует
    assert check(cookie) == 204
    monkeypatch.setattr(time, "time", lambda: real_time() + 2 * 3600)  # через два часа — просрочена
    assert check(cookie) == 401
    assert new_client().get("/api/personas", headers={"Cookie": f"start_auth={cookie}"}).status_code == 401


def test_c56_cookie_is_not_accepted_after_logout(auth_on):
    client = new_client()
    cookie = auth_cookie(login(client))
    assert check(cookie) == 204
    r = client.post("/api/auth/logout")
    assert r.status_code < 300, r.status_code
    assert check(cookie) == 401, "после «Выйти» сохранённая копия cookie всё ещё действует"


def test_c56_password_change_revokes_all_cookies(monkeypatch, auth_on):
    first = auth_cookie(login(new_client()))
    second = auth_cookie(login(new_client()))
    assert check(first) == check(second) == 204

    new_password = "новый-пароль-жюри"
    monkeypatch.setattr(settings, "site_users", users(jury=hash_password(new_password, n=2**14), team=auth_on["team"]))
    assert check(first) == 401 and check(second) == 401
    assert login(new_client(), "jury", PASSWORD).status_code == 401
    assert check(auth_cookie(login(new_client(), "jury", new_password))) == 204


def test_c56_removed_login_cookies_are_revoked(monkeypatch, auth_on):
    cookie = auth_cookie(login(new_client()))
    assert check(cookie) == 204
    monkeypatch.setattr(settings, "site_users", users(team=auth_on["team"]))
    assert check(cookie) == 401
    assert new_client().get("/api/personas", headers={"Cookie": f"start_auth={cookie}"}).status_code == 401


# ================================================================ C57 — подбор пароля
# «После 10 неудачных входов с одного IP за 15 минут (или 30 — в один логин со всех IP) вход с этого IP
# (в этот логин) закрывается на 30 минут от последней ошибки — 429 и Retry-After, даже с верным паролем.
# Срок не зависит от того, как растянуты ошибки; попытки во время блокировки её не продлевают; после
# блокировки счёт ошибок начинается заново». Часы сдвигаются через _shift_clock: сдвиг каждый раз
# абсолютный — от реального времени, в которое сделаны первые ошибки теста, а не от прошлого сдвига.

MINUTE = 60
WINDOW_SECONDS = 15 * MINUTE  # ошибки считаются за 15 минут
LOCK_SECONDS = 30 * MINUTE  # блокировка — 30 минут от последней ошибки (ГОСТ Р 57580.1: не меньше 30)


def _assert_locked(r, high=LOCK_SECONDS, low=0):
    """429, Retry-After в (low, high] секунд, вход не выполняется даже с верным паролем."""
    assert r.status_code == 429, (r.status_code, r.text[:200])
    retry_after = int(r.headers["Retry-After"])
    assert low < retry_after <= high, (retry_after, low, high)
    assert "start_auth" not in set_cookies(r), "при блокировке вход не выполняется даже с верным паролем"


def _assert_just_locked(r):
    """Блокировка только что началась: до конца почти все 30 минут."""
    _assert_locked(r, high=LOCK_SECONDS, low=LOCK_SECONDS - MINUTE)


def _assert_lock_ends_within_a_minute(r):
    """Через 29 минут после последней ошибки ещё закрыто, но Retry-After — не больше минуты."""
    _assert_locked(r, high=MINUTE)


def _assert_logs_in(client, username="jury", password=PASSWORD, headers=None):
    assert check(auth_cookie(login(client, username, password, headers))) == 204


def _fail(client, count, username="jury", headers=None, tag="неверный"):
    for i in range(count):
        r = login(client, username, f"{tag}-{i}", headers)
        assert r.status_code == 401, (tag, i, r.status_code, r.text[:200])


def _ip(n: int) -> dict:
    return {"X-Real-IP": f"198.51.100.{n}"}


def _fail_from_many_ips(client, count, first_ip, username="jury"):
    """count ошибок в один логин, каждая со своего IP — до блокировки по IP (10) не доходит ни один."""
    for n in range(first_ip, first_ip + count):
        r = login(client, username, f"неверный-{n}", _ip(n))
        assert r.status_code == 401, (n, r.status_code, r.text[:200])


def _shift_clock(monkeypatch, seconds):
    """Сдвигает и настенные, и монотонные часы (неизвестно, какими считает приложение)."""
    real_time, real_monotonic = _REAL_TIME, _REAL_MONOTONIC
    monkeypatch.setattr(time, "time", lambda: real_time() + seconds)
    monkeypatch.setattr(time, "monotonic", lambda: real_monotonic() + seconds)


_REAL_TIME, _REAL_MONOTONIC = time.time, time.monotonic


# ---------------------------------------------------------------- блокировка IP: 10 ошибок за 15 минут

def test_c57_ten_failures_from_one_ip_lock_login(auth_on):
    client = new_client()
    _fail(client, 10)
    _assert_just_locked(login(client, "jury", PASSWORD))
    _assert_locked(login(client, "team", TEAM_PASSWORD))  # блокируется IP, а не только логин


def test_c57_nine_failures_still_allow_correct_password(auth_on):
    client = new_client()
    _fail(client, 9)
    _assert_logs_in(client)


def test_c57_failures_older_than_15_minutes_do_not_count(monkeypatch, auth_on):
    client = new_client()
    _fail(client, 9, tag="старый")
    _shift_clock(monkeypatch, WINDOW_SECONDS + MINUTE)
    _fail(client, 9, tag="новый")  # всего 18 ошибок, но в любые 15 минут — не больше 9
    _assert_logs_in(client)


def test_c57_lock_lasts_30_minutes(monkeypatch, auth_on):
    client = new_client()
    _fail(client, 10)
    _assert_just_locked(login(client, "jury", PASSWORD))
    _shift_clock(monkeypatch, WINDOW_SECONDS + 30)  # окно ошибок прошло, блокировка — нет
    _assert_locked(login(client, "jury", PASSWORD), high=LOCK_SECONDS - WINDOW_SECONDS)
    _shift_clock(monkeypatch, LOCK_SECONDS - MINUTE)  # через 29 минут ещё закрыто
    _assert_lock_ends_within_a_minute(login(client, "jury", PASSWORD))
    _shift_clock(monkeypatch, LOCK_SECONDS + MINUTE)
    _assert_logs_in(client)


def test_c57_lock_counts_from_last_failure_however_spread(monkeypatch, auth_on):
    """10 ошибок растянуты на 14 мин 15 с — блокировка всё равно 30 минут от последней, а не от первой."""
    client = new_client()
    step = 95
    last = 9 * step  # 855 с: все 10 ошибок в пределах 15 минут
    for i in range(10):
        _shift_clock(monkeypatch, i * step)
        r = login(client, "jury", f"неверный-{i}")
        assert r.status_code == 401, (i, r.status_code, r.text[:200])
    _assert_just_locked(login(client, "jury", PASSWORD))
    _shift_clock(monkeypatch, last + LOCK_SECONDS - MINUTE)  # от первой ошибки уже 43 мин 15 с
    _assert_lock_ends_within_a_minute(login(client, "jury", PASSWORD))
    _shift_clock(monkeypatch, last + LOCK_SECONDS + MINUTE)
    _assert_logs_in(client)


def test_c57_attempts_during_lock_do_not_extend_it(monkeypatch, auth_on):
    client = new_client()
    _fail(client, 10)
    for minute in (1, 5, 10, 15, 20, 25, 28, 29):
        _shift_clock(monkeypatch, minute * MINUTE)
        left = LOCK_SECONDS - minute * MINUTE  # Retry-After не растёт от попыток
        _assert_locked(login(client, "jury", f"во-время-блокировки-{minute}"), high=left)
        _assert_locked(login(client, "jury", PASSWORD), high=left)
        _assert_locked(login(client, "team", TEAM_PASSWORD), high=left)
    _shift_clock(monkeypatch, LOCK_SECONDS + MINUTE)  # 30 минут от последней ошибки, а не от последней попытки
    _assert_logs_in(client)


def test_c57_failure_count_starts_over_after_lock(monkeypatch, auth_on):
    client = new_client()
    _fail(client, 10)
    for i in range(10):  # попытки в последние 15 минут блокировки: после неё они ещё были бы в окне
        _shift_clock(monkeypatch, 20 * MINUTE + i * 50)
        _assert_locked(login(client, "jury", f"во-время-блокировки-{i}"))
    _shift_clock(monkeypatch, LOCK_SECONDS + MINUTE)
    _fail(client, 9, tag="после-блокировки")  # счёт с нуля: 9 новых ошибок ещё не блокируют
    _assert_logs_in(client)


def test_c57_ten_new_failures_after_lock_lock_again_for_30_minutes(monkeypatch, auth_on):
    client = new_client()
    _fail(client, 10, tag="первая-серия")
    start = LOCK_SECONDS + MINUTE
    _shift_clock(monkeypatch, start)
    _fail(client, 10, tag="вторая-серия")
    _assert_just_locked(login(client, "jury", PASSWORD))
    _shift_clock(monkeypatch, start + LOCK_SECONDS - MINUTE)
    _assert_lock_ends_within_a_minute(login(client, "jury", PASSWORD))
    _shift_clock(monkeypatch, start + LOCK_SECONDS + MINUTE)
    _assert_logs_in(client)


# ---------------------------------------------------------------- какой IP считается

def test_c57_lock_is_per_ip_behind_proxy(monkeypatch, auth_on):
    monkeypatch.setattr(settings, "trust_proxy", True)
    client = new_client()
    attacker, other = {"X-Real-IP": "203.0.113.10"}, {"X-Real-IP": "203.0.113.11"}
    _fail(client, 10, headers=attacker)
    _assert_just_locked(login(client, "jury", PASSWORD, attacker))
    _assert_logs_in(client, "jury", PASSWORD, other)  # у другого IP своя попытка


def test_c57_ip_headers_are_not_trusted_without_proxy(monkeypatch, auth_on):
    monkeypatch.setattr(settings, "trust_proxy", False)
    client = new_client()
    for i in range(10):
        ip = {"X-Real-IP": f"192.0.2.{i + 1}", "X-Forwarded-For": f"192.0.2.{i + 1}"}
        assert login(client, "jury", f"неверный-{i}", ip).status_code == 401, i
    _assert_just_locked(login(client, "jury", PASSWORD, {"X-Real-IP": "192.0.2.99", "X-Forwarded-For": "192.0.2.99"}))


# ---------------------------------------------------------------- блокировка логина: 30 ошибок со всех IP

def test_c57_thirty_failures_on_one_login_from_all_ips_lock_it(monkeypatch, auth_on):
    monkeypatch.setattr(settings, "trust_proxy", True)
    client = new_client()
    _fail_from_many_ips(client, 30, first_ip=1)
    _assert_just_locked(login(client, "jury", PASSWORD, _ip(200)))
    _assert_logs_in(client, "team", TEAM_PASSWORD, _ip(201))  # блокируется логин, а не весь стенд


def test_c57_login_lock_lasts_30_minutes(monkeypatch, auth_on):
    monkeypatch.setattr(settings, "trust_proxy", True)
    client = new_client()
    _fail_from_many_ips(client, 30, first_ip=1)
    _assert_just_locked(login(client, "jury", PASSWORD, _ip(200)))
    _shift_clock(monkeypatch, WINDOW_SECONDS + 30)  # окно ошибок прошло, блокировка — нет
    _assert_locked(login(client, "jury", PASSWORD, _ip(201)), high=LOCK_SECONDS - WINDOW_SECONDS)
    _shift_clock(monkeypatch, LOCK_SECONDS - MINUTE)
    _assert_lock_ends_within_a_minute(login(client, "jury", PASSWORD, _ip(202)))
    _shift_clock(monkeypatch, LOCK_SECONDS + MINUTE)
    _assert_logs_in(client, "jury", PASSWORD, _ip(203))


def test_c57_login_lock_counts_from_last_failure_however_spread(monkeypatch, auth_on):
    monkeypatch.setattr(settings, "trust_proxy", True)
    client = new_client()
    step = 29
    last = 29 * step  # 841 с: все 30 ошибок в пределах 15 минут
    for i in range(30):
        _shift_clock(monkeypatch, i * step)
        r = login(client, "jury", f"неверный-{i}", _ip(i + 1))
        assert r.status_code == 401, (i, r.status_code, r.text[:200])
    _assert_just_locked(login(client, "jury", PASSWORD, _ip(200)))
    _shift_clock(monkeypatch, last + LOCK_SECONDS - MINUTE)  # от первой ошибки уже 43 мин
    _assert_lock_ends_within_a_minute(login(client, "jury", PASSWORD, _ip(201)))
    _shift_clock(monkeypatch, last + LOCK_SECONDS + MINUTE)
    _assert_logs_in(client, "jury", PASSWORD, _ip(202))


def test_c57_login_lock_is_not_extended_and_count_starts_over(monkeypatch, auth_on):
    monkeypatch.setattr(settings, "trust_proxy", True)
    client = new_client()
    _fail_from_many_ips(client, 30, first_ip=1)
    for i in range(10):  # попытки во время блокировки, в её последние 15 минут
        offset = 20 * MINUTE + i * 40
        _shift_clock(monkeypatch, offset)
        _assert_locked(login(client, "jury", f"во-время-блокировки-{i}", _ip(31 + i)), high=LOCK_SECONDS - offset)
    _assert_locked(login(client, "jury", PASSWORD, _ip(41)), high=LOCK_SECONDS - offset)
    _shift_clock(monkeypatch, LOCK_SECONDS + MINUTE)  # не продлена: открыто через 30 минут от последней ошибки
    _fail_from_many_ips(client, 29, first_ip=51)  # счёт с нуля: 29 новых ошибок ещё не блокируют
    _assert_logs_in(client, "jury", PASSWORD, _ip(200))


# ================================================================ C58 — закрыто по умолчанию

def _startup_error():
    """Исключение, с которым не стартует приложение (или None); группы исключений раскрываются."""
    try:
        with TestClient(app):
            return None
    except BaseException as exc:  # noqa: BLE001
        pending = [exc]
        while pending:
            current = pending.pop()
            if isinstance(current, RuntimeError):
                return current
            pending += list(getattr(current, "exceptions", ()))
            pending += [e for e in (current.__cause__, current.__context__) if e is not None]
        return exc


def test_c58_site_auth_is_on_by_default():
    assert type(settings).model_fields["site_auth"].get_default(call_default_factory=True) is True


def test_c58_prod_does_not_start_without_users_and_secret():
    env = _compose_env("docker-compose.prod.yml", "backend")
    for key in ("SITE_USERS", "AUTH_SECRET"):
        assert re.fullmatch(r"\$\{" + key + r":?\?[^}]*\}", env.get(key, "")), \
            f"{key} = {env.get(key)!r}: без значения prod-стенд должен падать (${{{key}:?...}})"


def test_c54_prod_stand_is_always_closed_by_login():
    env = _compose_env("docker-compose.prod.yml", "backend")
    assert env.get("SITE_AUTH", "").strip('"').lower() == "true", \
        f"SITE_AUTH в prod = {env.get('SITE_AUTH')!r}: должен быть зашит true, а не браться из окружения"


def test_c58_backend_does_not_start_without_users(monkeypatch, auth_on):
    assert _startup_error() is None, "контроль: с пользователями приложение стартует"
    monkeypatch.setattr(settings, "site_users", "")
    error = _startup_error()
    assert isinstance(error, RuntimeError), f"без SITE_USERS приложение должно падать при старте, а не {error!r}"


def test_c58_requests_are_rejected_without_users(monkeypatch, auth_on):
    monkeypatch.setattr(settings, "site_users", "")
    client = new_client()
    for method, url, body in [("GET", "/api/personas", None), ("GET", "/api/lessons", None),
                              ("POST", "/api/shield/check", {"text": "привет"}),
                              ("POST", "/api/session", {"persona_id": "artem"}),
                              ("GET", "/api/no-such-endpoint", None)]:
        r = client.request(method, url, json=body)
        assert r.status_code == 503, (method, url, r.status_code)
        assert r.json().get("code") == "auth_not_configured", (method, url, r.text[:200])
    r = login(client, "jury", PASSWORD)
    assert r.status_code >= 400 and "start_auth" not in set_cookies(r)
    assert client.get("/api/auth/check").status_code != 204


def test_c58_auth_check_for_nginx(auth_on):
    client = new_client()
    assert client.get("/api/auth/check").status_code == 401
    assert check("forged." + secrets.token_urlsafe(32)) == 401
    auth_cookie(login(client))
    r = client.get("/api/auth/check")
    assert r.status_code == 204 and r.content == b""


# ================================================================ C59 — защита от CSRF

FOREIGN_ORIGINS = ["https://evil.example", "http://testserver.evil.example", "http://evil-testserver", "null"]


def _mutations():
    return [
        ("POST", "/api/shield/check", {"text": "привет"}),
        ("POST", "/api/session", {"persona_id": "artem"}),
        ("DELETE", "/api/session/artem", None),
        ("POST", "/api/payments/topup", {"persona_id": "artem", "sender": "Мама", "amount": 100}),
        ("POST", "/api/payments/transfer", {"persona_id": "artem", "to": "+79990001234", "amount": 100}),
        ("POST", "/api/personas/artem/reset", None),
        ("PUT", "/api/personas/artem", {}),
        ("PATCH", "/api/personas/artem", {}),
        ("POST", "/api/auth/login", {"username": "jury", "password": PASSWORD}),
        ("POST", "/api/auth/logout", None),
        ("POST", "/api/no-such-endpoint", {}),
    ]


def test_c59_foreign_origin_mutation_is_403_and_changes_nothing():
    client = new_client()
    assert client.post("/api/session", json={"persona_id": "artem"}).status_code == 200
    client.post("/api/personas/artem/reset")
    before = snapshot("artem")
    for origin in FOREIGN_ORIGINS:
        for method, url, body in _mutations():
            r = client.request(method, url, json=body, headers={"Origin": origin})
            assert r.status_code == 403, (origin, method, url, r.status_code)
            assert r.json().get("code") == "bad_origin", (origin, method, url, r.text[:200])
            assert "start_auth" not in set_cookies(r)
    assert snapshot("artem") == before, "запрос с чужим Origin изменил аккаунт"
    assert client.get("/api/personas/artem").status_code == 200, "сессия не должна была закрыться"


def test_c59_same_origin_and_reads_are_allowed():
    client = new_client()
    assert client.post("/api/shield/check", json={"text": "привет"}, headers={"Origin": "http://testserver"}).status_code == 200
    assert client.post("/api/shield/check", json={"text": "привет"}).status_code == 200  # без Origin (не браузер)
    assert client.get("/api/personas", headers={"Origin": "https://evil.example"}).status_code == 200


def test_c59_logged_in_user_is_protected_from_csrf(auth_on):
    client = new_client()
    cookie = auth_cookie(login(client))
    for method, url, body in _mutations():
        r = client.request(method, url, json=body, headers={"Origin": "https://evil.example"})
        assert r.status_code == 403, (method, url, r.status_code)
    assert check(cookie) == 204, "чужой сайт не должен был разлогинить пользователя"


def test_c59_cookies_are_samesite_strict(auth_on):
    login_cookie = set_cookies(login(new_client()))["start_auth"]
    assert str(login_cookie.get("samesite", "")).lower() == "strict"
    client = new_client()
    auth_cookie(login(client))
    demo_cookie = set_cookies(client.post("/api/session", json={"persona_id": "artem"}))["start_demo_artem"]
    assert str(demo_cookie.get("samesite", "")).lower() == "strict"


# ================================================================ C60 — подделанный Host не обходит проверки

# TestClient может нормализовать Host, поэтому здесь — живой uvicorn на 127.0.0.1 (loopback разрешён запретом сети, C20)
# и сырые HTTP/1.1-запросы через сокет: Host уходит ровно таким, как написан.

CLAIMED_HOSTS = ["x?", "x#", "x/"]
MORE_HOSTS = ["localhost/", "localhost?a=", "localhost#x", "x:80/"]


@dataclass
class RawResponse:
    status: int
    headers: list
    body: bytes

    @property
    def json(self) -> dict:
        try:
            return json.loads(self.body)
        except ValueError:
            return {}

    def set_cookie_names(self) -> set:
        return {v.split("=", 1)[0].strip() for k, v in self.headers if k == "set-cookie"}

    def cookie(self, name):
        for key, value in self.headers:
            if key == "set-cookie" and value.split("=", 1)[0].strip() == name:
                return value.split(";", 1)[0].split("=", 1)[1]
        return None


def raw_request(port, method, path, host, body=None, headers=()) -> RawResponse:
    payload = json.dumps(body).encode() if body is not None else b""
    lines = [f"{method} {path} HTTP/1.1", f"Host: {host}", "Connection: close", *headers]
    if body is not None:
        lines.append("Content-Type: application/json")
    if body is not None or method in ("POST", "PUT", "PATCH", "DELETE"):
        lines.append(f"Content-Length: {len(payload)}")
    data = ("\r\n".join(lines) + "\r\n\r\n").encode("latin-1") + payload
    with socket.create_connection(("127.0.0.1", port), timeout=15) as conn:
        conn.sendall(data)
        chunks = []
        while chunk := conn.recv(65536):
            chunks.append(chunk)
    head, _, rest = b"".join(chunks).partition(b"\r\n\r\n")
    head_lines = head.decode("latin-1").split("\r\n")
    status = int(head_lines[0].split(" ", 2)[1])
    parsed = [(k.strip().lower(), v.strip()) for k, _, v in (line.partition(":") for line in head_lines[1:])]
    if ("transfer-encoding", "chunked") in parsed:
        decoded = b""
        while rest:
            size_line, _, rest = rest.partition(b"\r\n")
            size = int(size_line.split(b";")[0], 16)
            if size == 0:
                break
            decoded, rest = decoded + rest[:size], rest[size + 2:]
        rest = decoded
    return RawResponse(status, parsed, rest)


@pytest.fixture
def live_server(auth_on):
    """uvicorn с приложением в отдельном потоке; вход включён (auth_on), настройки читаются в момент запроса."""
    import uvicorn

    loggers = ("uvicorn", "uvicorn.error", "uvicorn.access", "uvicorn.asgi")
    levels = {name: logging.getLogger(name).level for name in loggers}
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    # log_config=None — не трогать настройки журнала остальных тестов; ws="none" — WebSocket в API нет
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


A7_REQUESTS = [
    ("GET", "/api/personas", None),
    ("POST", "/api/session", {"persona_id": "artem"}),
    ("GET", "/api/personas/artem", None),
    ("GET", "/api/lessons", None),
    ("POST", "/api/shield/check", {"text": "привет"}),
]


# CI запускает pytest --disable-socket (pytest-socket): этим тестам нужен настоящий сокет, но только на 127.0.0.1
LIVE_SOCKET = [pytest.mark.enable_socket, pytest.mark.allow_hosts(["127.0.0.1"])]


@LIVE_SOCKET[0]
@LIVE_SOCKET[1]
def test_c60_forged_host_gets_same_401_as_normal_host(live_server):
    port = live_server
    for method, path, body in A7_REQUESTS:
        normal = raw_request(port, method, path, "localhost", body)
        assert normal.status == 401 and normal.json.get("code") == "auth_required", \
            (method, path, normal.status, normal.body[:200])
        for host in CLAIMED_HOSTS + MORE_HOSTS:
            r = raw_request(port, method, path, host, body)
            assert (r.status, r.json) == (normal.status, normal.json), (host, method, path, r.status, r.body[:200])
            assert not any(name.startswith("start_demo") for name in r.set_cookie_names()), (host, path)
            assert b'"balance"' not in r.body and "Артём".encode() not in r.body, (host, path)


@LIVE_SOCKET[0]
@LIVE_SOCKET[1]
def test_c60_forged_host_does_not_bypass_origin_check(monkeypatch, live_server):
    port = live_server
    evil = ("Origin: https://evil.example",)
    method, path, body = "POST", "/api/session", {"persona_id": "artem"}

    # вход выключен — остаётся только проверка Origin: ровно 403
    monkeypatch.setattr(settings, "site_auth", False)
    assert raw_request(port, method, path, "localhost", body).status == 200, "контроль: без Origin сессия открывается"
    for host in ["localhost"] + CLAIMED_HOSTS + MORE_HOSTS:
        r = raw_request(port, method, path, host, body, evil)
        assert r.status == 403 and r.json.get("code") == "bad_origin", (host, r.status, r.body[:200])
        assert not any(name.startswith("start_demo") for name in r.set_cookie_names()), host

    # вход включён, но не выполнен — в любом случае не 2xx (401 или 403)
    monkeypatch.setattr(settings, "site_auth", True)
    for host in CLAIMED_HOSTS:
        r = raw_request(port, method, path, host, body, evil)
        assert r.status in (401, 403), (host, r.status, r.body[:200])

    # вход выполнен (настоящая CSRF-ситуация): чужой Origin с подделанным Host — 403
    logged_in = raw_request(port, "POST", "/api/auth/login", "localhost", {"username": "jury", "password": PASSWORD})
    cookie = logged_in.cookie("start_auth")
    assert logged_in.status < 300 and cookie, (logged_in.status, logged_in.body[:200])
    with_cookie = (f"Cookie: start_auth={cookie}",)
    assert raw_request(port, method, path, "localhost", body, with_cookie).status == 200, "контроль: cookie действует"
    for host in CLAIMED_HOSTS:
        r = raw_request(port, method, path, host, body, with_cookie + evil)
        assert r.status == 403 and r.json.get("code") == "bad_origin", (host, r.status, r.body[:200])
        r = raw_request(port, "POST", "/api/auth/logout", host, None, with_cookie + evil)
        assert r.status == 403, (host, r.status)
    assert check(cookie) == 204, "чужой сайт не должен был разлогинить пользователя"


def _server_level(conf: str) -> str:
    text = _strip_comments(conf)
    for body in _locations(conf).values():
        text = text.replace(body, "")
    return text


def test_c60_nginx_rejects_odd_host_with_400():
    nginx = (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    server = _server_level(nginx)  # проверка должна стоять на уровне server — до выбора location, для всех путей
    m = re.search(r'if\s*\(\s*\$http_host\s+!~(\*?)\s*"([^"]+)"\s*\)\s*\{\s*return\s+400\s*;\s*\}', server)
    assert m, "в server нет проверки $http_host с ответом 400"
    allowed = re.compile(m.group(2), re.IGNORECASE if m.group(1) else 0)

    for good in ("localhost", "localhost:8080", "start.example.ru", "Start.Example.RU:443", "127.0.0.1", "127.0.0.1:80",
                 "my-stand.example"):
        assert allowed.search(good), f"nginx отвечал бы 400 на нормальный Host {good!r}"
    for bad in ("x?", "x#", "x/", "localhost/", "localhost?a=", "x y", "", "x:", "x:123456", "[::1]", "user@host",
                "host\\evil", "x%2F", "x_y", "хост.рф"):
        assert not allowed.search(bad), f"nginx пропустил бы Host {bad!r}"


# C64. «Входы на стенд записываются в журнал: успешный вход — логин и IP, выход — логин.
# При неудачном входе логин не пишется, только IP». Проверяем, что строка доходит до вывода контейнера (stderr),
# а не только создаётся: без настройки журнала Python молча выбрасывает записи уровня INFO.
def test_c64_logins_reach_container_log(auth_on):
    import io
    import logging

    handlers = [h for h in logging.getLogger("app").handlers if isinstance(h, logging.StreamHandler)]
    assert handlers, "у журнала приложения нет вывода — записи INFO теряются"
    assert logging.getLogger("app.security.auth").isEnabledFor(logging.INFO)
    buf = io.StringIO()
    old = handlers[0].setStream(buf)
    try:
        client = new_client()
        assert login(client).status_code == 200
        assert login(client, username="jury", password="неверный-пароль-c64").status_code == 401
        client.post("/api/auth/logout")
    finally:
        handlers[0].setStream(old)
    err = buf.getvalue()
    assert "Вход на стенд: «jury»" in err, "успешный вход не попал в журнал"
    assert "Выход со стенда: «jury»" in err, "выход не попал в журнал"
    assert "Неудачный вход с" in err, "неудачный вход не попал в журнал"
    assert "неверный-пароль-c64" not in err  # пароль никогда не пишется
    failed = [line for line in err.splitlines() if "Неудачный вход" in line]
    assert failed and all("jury" not in line for line in failed), "при неудачном входе логин не пишется"
