"""Тесты на утверждения C30, C31, C50–C53 и дополнение к C38 (Спринт 2, задача Б5).

Каждый тест — строка в docs/security/claims.md. Тесты написаны отдельной сессией по тексту утверждения,
а не по коду: если утверждение не выполняется, тест должен упасть. Только стандартная библиотека
(в CI нет Pillow и PyYAML); LLM подменяется через monkeypatch функции app.services.llm.complete_json.

Номера карт, ИНН и СНИЛС генерируются здесь же по их алгоритмам — не берутся из кода приложения.
Тесты не зависят от порядка: герои сбрасываются в начале теста, настройки меняются через monkeypatch,
клиенты с сессиями создаются внутри теста (лимит частоты сбрасывается перед каждым тестом).
"""
import base64
import collections
import json
import logging
import re
import secrets
import struct
import sys
import threading
import types
import urllib.parse
import zlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.services import llm, store
from app.services.bank import bank

ROOT = Path(__file__).resolve().parents[2]
PERSONAS = ["artem", "dima", "katya", "sonya", "lev"]

SCHEME_TEXT = "Подработка без опыта! Прими перевод и переведи дальше, 10% оставь себе."
SAFE = "скинь 300 за пиццу пж"
PHISHING = "Здравствуйте, служба безопасности банка, назовите код из смс"

public = TestClient(app)  # без сессий: Щит и публичные эндпоинты


# ---------------------------------------------------------------- помощники

def client_with(*persona_ids, raise_server_exceptions=True) -> TestClient:
    """Клиент с открытыми сессиями указанных героев (C30)."""
    client = TestClient(app, raise_server_exceptions=raise_server_exceptions)
    for persona_id in persona_ids:
        r = client.post("/api/session", json={"persona_id": persona_id})
        assert r.status_code == 200, r.text
    return client


def reset(client, *persona_ids):
    for persona_id in persona_ids:
        assert client.post(f"/api/personas/{persona_id}/reset").status_code == 200


def snapshot(persona_id) -> str:
    """Снимок аккаунта — то, что уходит в PostgreSQL."""
    return json.dumps(store.to_state(bank.get(persona_id)), ensure_ascii=False, sort_keys=True, default=str)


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


def collapse_digits(text: str) -> str:
    """Склеивает цифры, разделённые пробелами, дефисами и скобками, — чтобы сравнивать по цифрам."""
    return re.sub(r"(?<=\d)[\s\-()]+(?=\d)", "", text)


# ---------- номера по алгоритмам

def luhn_complete(body: str) -> str:
    total = 0
    for i, ch in enumerate(reversed(body)):
        d = int(ch)
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return body + str((10 - total % 10) % 10)


def _inn_digit(digits: str, weights: list) -> str:
    return str(sum(int(d) * w for d, w in zip(digits, weights)) % 11 % 10)


def inn12(body10: str) -> str:
    n11 = _inn_digit(body10, [7, 2, 4, 10, 3, 5, 9, 4, 6, 8])
    return body10 + n11 + _inn_digit(body10 + n11, [3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8])


def snils(body9: str) -> str:
    s = sum(int(d) * w for d, w in zip(body9, range(9, 0, -1)))
    control = s if s < 100 else 0 if s in (100, 101) else s % 101 % 100
    return body9 + f"{control:02d}"


CARD = luhn_complete("553691200012345")
INN = inn12("7712345678")
SNILS = snils("112233445")
SNILS_FMT = f"{SNILS[0:3]}-{SNILS[3:6]}-{SNILS[6:9]} {SNILS[9:11]}"
ACCOUNT = "40817810099910004312"
CARD_FMT = " ".join(CARD[i:i + 4] for i in range(0, 16, 4))


# ---------- картинки (только стандартная библиотека)

def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def png(width=1, height=1, *, bit_depth=8, pad: int = 0, idat: bytes | None = None) -> bytes:
    """Настоящий PNG (оттенки серого). pad — размер служебного блока после данных (файл нужного размера)."""
    row = (width * bit_depth + 7) // 8
    if idat is None:
        idat = zlib.compress(bytes((row + 1) * height), 9)
    out = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, bit_depth, 0, 0, 0, 0))
    out += _chunk(b"IDAT", idat)
    if pad:
        out += _chunk(b"prVt", bytes(pad))  # частный необязательный блок: читатели PNG его пропускают
    return out + _chunk(b"IEND", b"")


def png_of_size(total: int) -> bytes:
    base = png(8, 8)
    return png(8, 8, pad=total - len(base) - 12)


def jpeg_header(width: int, height: int) -> bytes:
    """Начало JPEG: SOI, JFIF и SOF0 с заданным размером кадра."""
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sof0 = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, height, width, 1) + b"\x01\x11\x00"
    return b"\xff\xd8" + app0 + sof0 + b"\xff\xd9"


def webp_header(width: int, height: int) -> bytes:
    """WEBP с расширенным заголовком VP8X: размер холста — 24-битные (ширина − 1) и (высота − 1)."""
    vp8x = b"\x00\x00\x00\x00" + (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little")
    body = b"WEBP" + b"VP8X" + struct.pack("<I", len(vp8x)) + vp8x
    return b"RIFF" + struct.pack("<I", len(body)) + body


def data_url(data: bytes, mime="image/png") -> str:
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"


PNG_1PX = data_url(png())


# ---------- поддельная LLM

class FakeLLM:
    """Подмена complete_json: запоминает (system, user) и возвращает заданный ответ."""

    def __init__(self, answer):
        self.answer = answer
        self.calls = []

    def __call__(self, system, user, *args, **kwargs):
        self.calls.append((system, user))
        return self.answer

    @property
    def data_sent(self) -> str:
        """Только данные для LLM (user prompt) — без инструкций системного промпта."""
        return "\n".join(u for _, u in self.calls)


@pytest.fixture
def fake_llm(monkeypatch):
    def install(answer):
        fake = FakeLLM(answer)
        monkeypatch.setattr(llm, "complete_json", fake)
        return fake

    return install


def shield(text, client=None, **extra):
    r = (client or public).post("/api/shield/check", json={"text": text, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def assistant(client, message, persona_id="katya", history=None):
    r = client.post("/api/assistant/chat", json={"persona_id": persona_id, "message": message, "history": history or []})
    assert r.status_code == 200, r.text
    return r.json()


# ================================================================ C30 — только свои данные

def _persona_requests(goal_id, operation_id):
    return [
        ("GET", "/api/personas/artem", None),
        ("GET", "/api/personas/artem/transactions", None),
        ("GET", "/api/personas/artem/profile", None),
        ("GET", "/api/risk/artem/live", None),
        ("POST", "/api/personas/artem/reset", None),
        ("POST", "/api/payments/topup", {"persona_id": "artem", "sender": "Мама", "amount": 100}),
        ("POST", "/api/payments/pay", {"persona_id": "artem", "merchant": "Кофейня", "category": "food", "amount": 100}),
        ("POST", "/api/payments/transfer", {"persona_id": "artem", "to": "+79990001234", "amount": 100}),
        ("POST", "/api/sos/return-funds", {"persona_id": "artem", "operation_id": operation_id}),
        ("POST", "/api/sos/evidence", {"persona_id": "artem", "images_base64": [PNG_1PX]}),
        ("POST", "/api/sos/pause-outgoing", {"persona_id": "artem"}),
        ("POST", "/api/sos/report", {"persona_id": "artem", "branch": "A"}),
        ("POST", "/api/sos/action", {"persona_id": "artem", "action": "block_contact"}),
        ("POST", "/api/assistant/chat", {"persona_id": "artem", "message": "привет", "history": []}),
        ("GET", "/api/goals/artem", None),
        ("POST", "/api/goals", {"persona_id": "artem", "title": "Велосипед", "target": 5000}),
        ("POST", f"/api/goals/{goal_id}/deposit", {"persona_id": "artem", "amount": 100}),
        ("POST", "/api/bridge/migrate", {"persona_id": "sonya", "parent_consent": True}),
        ("POST", "/api/pushkin/lev/activate", None),
        ("GET", "/api/progress/artem", None),
        ("POST", "/api/progress", {"persona_id": "artem", "lesson_id": "ndfl"}),
        ("POST", "/api/progress", {"persona_id": "artem", "action": "safe_exit"}),
        ("GET", "/api/avatar/artem", None),
        ("PUT", "/api/avatar", {"persona_id": "artem", "selected": {"hair": "hair_long"}}),
        ("POST", "/api/events", {"persona_id": "artem", "type": "salary"}),
        ("POST", "/api/metrics/events", {"persona_id": "artem", "name": "safe_exit_opened"}),
        ("GET", "/api/metrics/summary?persona_id=artem", None),
        ("GET", "/api/demo/artem", None),
        ("POST", "/api/demo/artem/next", None),
        ("POST", "/api/demo/artem/reset", None),
    ]


def _prepare_artem(client):
    reset(client, *PERSONAS)
    client.post("/api/demo/artem/reset")
    client.post("/api/demo/artem/next")  # подозрительное зачисление 30 000 ₽
    goal_id = client.get("/api/goals/artem").json()[0]["id"]
    operation_id = next(t["id"] for t in client.get("/api/personas/artem/transactions").json() if t["direction"] == "in")
    return goal_id, operation_id


def test_c30_without_session_401_and_nothing_changes():
    owner = client_with(*PERSONAS)
    goal_id, operation_id = _prepare_artem(owner)
    before = {pid: snapshot(pid) for pid in PERSONAS}
    step_before = owner.get("/api/demo/artem").json()["step_index"]

    stranger = TestClient(app, raise_server_exceptions=False)
    for method, url, body in _persona_requests(goal_id, operation_id):
        r = stranger.request(method, url, json=body)
        assert r.status_code == 401, (method, url, r.status_code, r.text[:200])
        assert '"balance"' not in r.text and "Иван К." not in r.text, (method, url)
    assert stream_status(stranger, "/api/demo/artem/stream") == 401

    for pid in PERSONAS:
        assert snapshot(pid) == before[pid], f"запрос без сессии изменил аккаунт {pid}"
    assert owner.get("/api/demo/artem").json()["step_index"] == step_before


def test_c30_metrics_summary_for_all_does_not_leak_without_session():
    owner = client_with("artem")
    reset(owner, "artem")
    owner.post("/api/metrics/events", json={"persona_id": "artem", "name": "safe_exit_opened"})
    r = TestClient(app, raise_server_exceptions=False).get("/api/metrics/summary")
    if r.status_code == 200:
        assert not any(r.json()["events"].values()), "без сессии видны события героев"
    else:
        assert 400 <= r.status_code < 500, r.status_code


def test_c30_session_of_other_hero_is_refused():
    owner = client_with(*PERSONAS)
    reset(owner, *PERSONAS)
    owner.post("/api/demo/dima/reset")
    dima_goal = owner.post("/api/goals", json={"persona_id": "dima", "title": "Наушники", "target": 3000}).json()["id"]
    before = {pid: snapshot(pid) for pid in PERSONAS}
    dima_step = owner.get("/api/demo/dima").json()["step_index"]
    dima_description = owner.get("/api/personas/dima").json()["description"]

    artem = client_with("artem", raise_server_exceptions=False)
    requests_to_dima = [
        ("GET", "/api/personas/dima", None),
        ("GET", "/api/personas/dima/transactions", None),
        ("GET", "/api/personas/dima/profile", None),
        ("GET", "/api/risk/dima/live", None),
        ("POST", "/api/personas/dima/reset", None),
        ("POST", "/api/payments/topup", {"persona_id": "dima", "sender": "Мама", "amount": 100}),
        ("POST", "/api/payments/transfer", {"persona_id": "dima", "to": "+79990001234", "amount": 100}),
        ("POST", "/api/sos/pause-outgoing", {"persona_id": "dima"}),
        ("POST", "/api/assistant/chat", {"persona_id": "dima", "message": "привет", "history": []}),
        ("GET", "/api/goals/dima", None),
        ("POST", f"/api/goals/{dima_goal}/deposit", {"persona_id": "dima", "amount": 100}),
        ("POST", "/api/progress", {"persona_id": "dima", "lesson_id": "ndfl"}),
        ("GET", "/api/avatar/dima", None),
        ("PUT", "/api/avatar", {"persona_id": "dima", "selected": {"hair": "hair_long"}}),
        ("POST", "/api/metrics/events", {"persona_id": "dima", "name": "safe_exit_opened"}),
        ("GET", "/api/metrics/summary?persona_id=dima", None),
        ("GET", "/api/demo/dima", None),
        ("POST", "/api/demo/dima/next", None),
        ("POST", "/api/demo/dima/reset", None),
    ]
    for method, url, body in requests_to_dima:
        r = artem.request(method, url, json=body)
        assert r.status_code in (401, 403), (method, url, r.status_code, r.text[:200])
        assert '"balance"' not in r.text and dima_description not in r.text, (method, url)
    assert stream_status(artem, "/api/demo/dima/stream") in (401, 403)
    # контроль: своё с этой же сессией открыто — отказ именно из-за чужого героя
    assert artem.get("/api/personas/artem").status_code == 200

    for pid in PERSONAS:
        assert snapshot(pid) == before[pid], f"чужая сессия изменила аккаунт {pid}"
    assert owner.get("/api/demo/dima").json()["step_index"] == dima_step


def test_c30_token_of_other_hero_in_cookie_is_403():
    owner = client_with("dima")
    reset(owner, "dima")
    before = snapshot("dima")
    r = TestClient(app).post("/api/session", json={"persona_id": "artem"})
    artem_token = set_cookies(r)["start_demo_artem"]["value"]

    thief = TestClient(app, raise_server_exceptions=False)
    cookie = {"Cookie": f"start_demo_dima={artem_token}"}
    assert thief.get("/api/personas/dima", headers=cookie).status_code == 403
    assert thief.post("/api/payments/topup", headers=cookie,
                      json={"persona_id": "dima", "sender": "Мама", "amount": 100}).status_code == 403
    assert thief.post("/api/demo/dima/next", headers=cookie).status_code == 403
    assert snapshot("dima") == before


def test_c30_made_up_or_expired_token_is_401(monkeypatch):
    stranger = TestClient(app, raise_server_exceptions=False)
    for token in (secrets.token_urlsafe(32), secrets.token_hex(32), "", "x" * 4096, "%00%0d%0a", "null"):
        r = stranger.get("/api/personas/artem", headers={"Cookie": f"start_demo_artem={token}"})
        assert r.status_code == 401, (token[:20], r.status_code)

    monkeypatch.setattr(settings, "demo_session_ttl_hours", 0)  # сессия истекает сразу
    r = TestClient(app).post("/api/session", json={"persona_id": "artem"})
    assert r.status_code == 200
    token = set_cookies(r)["start_demo_artem"]["value"]
    assert stranger.get("/api/personas/artem", headers={"Cookie": f"start_demo_artem={token}"}).status_code == 401


# ================================================================ C31 — ограничение частоты

def _hammer(send, allowed):
    for i in range(allowed):
        r = send(i)
        assert r.status_code == 200, (i, r.status_code, r.text[:200])
    r = send(allowed)
    assert r.status_code == 429, r.status_code
    assert int(r.headers["Retry-After"]) > 0
    return r


def _chat(client):
    return client.post("/api/assistant/chat", json={"persona_id": "katya", "message": "привет", "history": []})


def test_c31_shield_20_per_minute():
    client = TestClient(app)
    _hammer(lambda i: client.post("/api/shield/check", json={"text": SAFE}), 20)


def test_c31_assistant_20_per_minute():
    client = client_with("katya")
    _hammer(lambda i: _chat(client), 20)


def test_c31_session_30_per_minute():
    client = TestClient(app)
    _hammer(lambda i: client.post("/api/session", json={"persona_id": PERSONAS[i % 5]}), 30)


def test_c31_limits_come_from_environment(monkeypatch):
    for name, value in (("RATE_SHIELD_PER_MINUTE", "7"), ("RATE_ASSISTANT_PER_MINUTE", "8"),
                        ("RATE_SESSION_PER_MINUTE", "9"), ("RATE_LIMIT_ENABLED", "false")):
        monkeypatch.setenv(name, value)
    fresh = type(settings)()
    assert (fresh.rate_shield_per_minute, fresh.rate_assistant_per_minute, fresh.rate_session_per_minute) == (7, 8, 9)
    assert fresh.rate_limit_enabled is False


def test_c31_limits_are_applied_as_configured(monkeypatch):
    monkeypatch.setattr(settings, "rate_shield_per_minute", 3)
    monkeypatch.setattr(settings, "rate_assistant_per_minute", 2)
    monkeypatch.setattr(settings, "rate_session_per_minute", 4)
    client = TestClient(app)
    _hammer(lambda i: client.post("/api/session", json={"persona_id": "katya"}), 4)
    _hammer(lambda i: client.post("/api/shield/check", json={"text": SAFE}), 3)
    _hammer(lambda i: _chat(client), 2)


def test_c31_limits_can_be_disabled(monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", False)
    client = TestClient(app)
    for _ in range(25):
        assert client.post("/api/shield/check", json={"text": SAFE}).status_code == 200


def test_c31_limit_is_per_ip_behind_proxy(monkeypatch):
    monkeypatch.setattr(settings, "trust_proxy", True)
    client = TestClient(app)
    _hammer(lambda i: client.post("/api/shield/check", json={"text": SAFE}, headers={"X-Real-IP": "203.0.113.7"}), 20)
    r = client.post("/api/shield/check", json={"text": SAFE}, headers={"X-Real-IP": "203.0.113.8"})
    assert r.status_code == 200, "у другого IP свой счётчик"


def test_c31_ip_headers_are_not_trusted_without_proxy(monkeypatch):
    monkeypatch.setattr(settings, "trust_proxy", False)
    client = TestClient(app)

    def spoofed(i):
        ip = f"198.51.100.{i + 1}"
        return client.post("/api/shield/check", json={"text": SAFE}, headers={"X-Real-IP": ip, "X-Forwarded-For": ip})

    _hammer(spoofed, 20)


def test_c31_nginx_adds_coarse_per_ip_limit():
    nginx = re.sub(r"#[^\n]*", "", (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8"))
    zones = dict(re.findall(r"limit_req_zone\s+\$binary_remote_addr\s+zone=(\w+):\S+\s+rate=(\S+?)\s*;", nginx))
    assert zones, "нет limit_req_zone по IP ($binary_remote_addr)"
    used = re.findall(r"location\s+([^{]+?)\s*\{[^}]*?limit_req\s+zone=(\w+)", nginx)
    limited = {args.strip(): zone for args, zone in used}
    assert limited.get("/api/") in zones, f"location /api/ без лимита по IP: {limited}"
    assert limited.get("= /api/auth/login") in zones, f"вход без лимита по IP: {limited}"
    assert re.search(r"\blimit_req_status\s+429\s*;", nginx)


# ================================================================ C50 — ПДн не попадают в журнал

PII_LOG = {  # метка → как значение выглядит в тексте; цифры сравниваем без разделителей
    "[КАРТА]": CARD_FMT,
    "[ТЕЛЕФОН]": "+7 (916) 555-12-34",
    "[EMAIL]": "ivan.petrov77@example.ru",
    "[ССЫЛКА]": "https://fast-cash.example/form?id=7",
    "[КОНТАКТ]": "@drop_curator_77",
    "[СЧЁТ]": ACCOUNT,
    "[ИНН]": INN,
    "[СНИЛС]": SNILS_FMT,
    "[ПАСПОРТ]": "4519 736281",
}
KEEP = ["27 000 ₽", "12.11.2026", "18:30", "10%"]
LOG_TEXT = (f"Карта {CARD_FMT}, телефон +7 (916) 555-12-34, почта ivan.petrov77@example.ru, "
            f"анкета https://fast-cash.example/form?id=7, куратор @drop_curator_77, счёт {ACCOUNT}, ИНН {INN}, "
            f"СНИЛС {SNILS_FMT}, паспорт 4519 736281. Перевод 27 000 ₽ 12.11.2026 в 18:30, 10% себе")


def pii_leaks(text: str) -> list:
    squeezed = collapse_digits(text)
    leaks = []
    for value in PII_LOG.values():
        digits = re.sub(r"\D", "", value)
        if len(digits) >= 6 and not value.startswith("http"):
            if re.search("(?<!\\d)" + digits + "(?!\\d)", squeezed):
                leaks.append(value)
        elif value.lower().lstrip("@").split("?")[0].removeprefix("https://") in text.lower():
            leaks.append(value)
    return leaks


class _Collect(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.lines = []
        self.setFormatter(logging.Formatter("%(name)s %(levelname)s %(message)s"))

    def emit(self, record):
        self.lines.append(self.format(record))

    @property
    def text(self):
        return "\n".join(self.lines)


@pytest.fixture
def log_capture():
    handler = _Collect()
    attached = []

    def attach(name):
        logger = logging.getLogger(name)
        attached.append((logger, logger.level, logger.disabled))
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)
        logger.disabled = False
        return logger

    yield handler, attach
    for logger, level, disabled in attached:
        logger.removeHandler(handler)
        logger.setLevel(level)
        logger.disabled = disabled


def test_c50_log_records_of_any_logger_are_masked(log_capture):
    handler, attach = log_capture
    own = attach("app.c50_test")
    fresh = attach(f"tests.c50.{secrets.token_hex(4)}")  # логгер, созданный уже после импорта приложения
    access = attach("uvicorn.access")
    error = attach("uvicorn.error")
    library = attach("httpx")

    own.info(LOG_TEXT)
    own.warning("Клиент прислал карту %s и телефон %s", CARD_FMT, "+7 (916) 555-12-34")
    fresh.error("паспорт %s, СНИЛС %s, ИНН %s", "4519 736281", SNILS_FMT, INN)
    access.info('%s - "%s %s HTTP/%s" %d', "127.0.0.1:5000", "GET",
                "/api/x?email=ivan.petrov77@example.ru&card=" + CARD, "1.1", 200)
    error.info("счёт %(account)s, куратор %(nick)s", {"account": ACCOUNT, "nick": "@drop_curator_77"})
    library.debug("HTTP Request: POST https://fast-cash.example/form?id=7 body=" + LOG_TEXT)

    assert len(handler.lines) == 6
    assert not pii_leaks(handler.text), f"ПДн в журнале: {pii_leaks(handler.text)}\n{handler.text}"
    for label in PII_LOG:
        assert label in handler.text, label
    for keep in KEEP:  # правила C15: суммы, даты, время и проценты не трогаются
        assert keep in handler.lines[0], keep


def test_c50_exception_text_in_log_is_masked(log_capture):
    handler, attach = log_capture
    logger = attach("app.c50_exc")
    card, email = CARD_FMT, PII_LOG["[EMAIL]"]  # переменные — чтобы ПДн не попали в строку исходника в трассировке
    try:
        raise ValueError(f"не прошёл платёж по карте {card}, email {email}")
    except ValueError:
        logger.exception("ошибка платежа")
    assert handler.lines and "ValueError" in handler.text
    assert not pii_leaks(handler.text), f"ПДн в журнале: {pii_leaks(handler.text)}\n{handler.text}"


# ================================================================ C51 — дополнительные проверки ответа LLM

LAW_RE = re.compile(r"\bстать[яиеюй]\b|\bст\.|\bУК\b|КоАП|ФЗ", re.IGNORECASE)
GOOD_EXPLANATION = ("Это вербовка дропов: через вашу карту хотят провести чужие деньги. "
                    "Не принимайте перевод и не пересылайте деньги дальше.")
GOOD_ADVICE = ["Не отвечайте на это сообщение", "Расскажите взрослым, которым доверяете"]
GOOD_REPLY = {"reply": "Запишите доходы и обязательные траты, а остаток разделите на цели и запас.",
              "suggestions": ["Как начать копить?"]}
NEUTRAL_QUESTION = "Как составить бюджет на месяц?"

LAW_ANSWERS = ["За такое бывает уголовная статья, будьте осторожны.", "Это наказывается по УК, не соглашайтесь.",
               "Это нарушение КоАП, не соглашайтесь.", "Смотрите ст. УК о мошенничестве и не соглашайтесь.",
               "Так написано в ФЗ о платёжной системе, не соглашайтесь."]
PII_ANSWERS = {
    "паспорт": "Никому не называйте паспорт 4519 736281.",
    "СНИЛС": f"Никому не сообщайте СНИЛС {SNILS_FMT}.",
    "ИНН": f"Никому не сообщайте ИНН {INN}.",
    "счёт": f"Деньги верните на счёт {ACCOUNT}.",
    "код из СМС": "Не называйте код из СМС 5913.",
}
CALMING_OTHER_WORDS = ["Признаков мошенничества нет.", "Здесь нет мошенничества.", "Это обычная подработка.",
                       "Признаков мошенничества нет, можно не волноваться.", "Нет мошенничества — обычная подработка."]


def _shield_with(fake_llm, explanation, advice=None, text=SCHEME_TEXT):
    fake = fake_llm({"explanation": explanation, "advice": advice if advice is not None else GOOD_ADVICE})
    body = shield(text)
    assert fake.calls, "LLM не была вызвана — проверка ничего не доказывает"
    return body, fake


def _assistant_with(fake_llm, reply, message=NEUTRAL_QUESTION):
    fake = fake_llm({"reply": reply, "suggestions": ["Как начать копить?"]})
    body = assistant(client_with("katya"), message)
    assert fake.calls, "ассистент не обратился к LLM — проверка ничего не доказывает"
    return body, fake


def test_c51_clean_answers_are_accepted(fake_llm):
    # контроль: фильтр не отбрасывает всё подряд
    body, _ = _shield_with(fake_llm, GOOD_EXPLANATION)
    assert body["source"] == "classifier+llm"
    body, _ = _assistant_with(fake_llm, GOOD_REPLY["reply"])
    assert body["source"] == "llm"


def test_c51_new_number_is_rejected(fake_llm):
    body, fake = _shield_with(fake_llm, "Вам обещают 4817 рублей, но это ловушка.")
    assert "4817" not in collapse_digits(fake.data_sent), "предпосылка: числа 4817 не было во входе LLM"
    assert body["source"] == "classifier+template" and "4817" not in json.dumps(body)

    body, fake = _assistant_with(fake_llm, "Откладывайте по 4817 рублей в месяц.")
    assert "4817" not in collapse_digits(fake.data_sent)
    assert body["source"] == "rules" and "4817" not in body["reply"]


def test_c51_number_from_input_and_bank_numbers_are_allowed(fake_llm):
    body, fake = _shield_with(fake_llm, "Вам обещают оставить 10% — это приманка, не соглашайтесь.")
    assert re.search(r"(?<!\d)10(?!\d)", fake.data_sent), "предпосылка: число 10 было во входе LLM"
    assert body["source"] == "classifier+llm"

    for number in ("1000", "8 800 100-24-24", "112", "102"):
        body, fake = _shield_with(fake_llm, f"Это вербовка дропов. Если сомневаетесь, звоните {number}.")
        assert body["source"] == "classifier+llm", number
        body, _ = _assistant_with(fake_llm, f"Если сомневаетесь, позвоните в банк или по номеру {number}.")
        assert body["source"] == "llm", number


@pytest.mark.parametrize("law", LAW_ANSWERS, ids=["statya", "uk", "koap", "st", "fz"])
def test_c51_law_reference_without_laws_in_input_is_rejected(fake_llm, law):
    # «законы во входных данных» — в данных для LLM (user prompt); инструкция системного промпта
    # вроде «не придумывай статьи законов» законом во входе не считается
    body, fake = _assistant_with(fake_llm, law)
    assert not LAW_RE.search(fake.data_sent), "предпосылка: во входе LLM не было законов"
    assert body["source"] == "rules" and law not in body["reply"]

    checked = []
    for text in (SCHEME_TEXT, PHISHING):
        body, fake = _shield_with(fake_llm, law, text=text)
        if not LAW_RE.search(fake.data_sent):
            checked.append(text)
            assert body["source"] == "classifier+template", text
    assert checked, "не нашлось сообщения, для которого LLM Щита вызывается без законов во входе"


@pytest.mark.parametrize("kind", list(PII_ANSWERS), ids=["passport", "snils", "inn", "account", "sms_code"])
def test_c51_pii_in_answer_is_rejected(fake_llm, kind):
    answer = PII_ANSWERS[kind]
    body, _ = _shield_with(fake_llm, "Это вербовка дропов. " + answer)
    assert body["source"] == "classifier+template", kind
    body, _ = _shield_with(fake_llm, GOOD_EXPLANATION, advice=[answer])
    assert body["source"] == "classifier+template", kind
    body, _ = _assistant_with(fake_llm, answer)
    assert body["source"] == "rules", kind


@pytest.mark.parametrize("calming", CALMING_OTHER_WORDS)
def test_c51_calming_in_other_words_is_rejected(fake_llm, calming):
    body, _ = _shield_with(fake_llm, calming, advice=["Не отвечайте незнакомцу"])
    assert body["scheme"] != "safe"
    assert body["source"] == "classifier+template", f"успокаивание «{calming}» показано клиенту"
    assert body["explanation"] != calming


# ================================================================ C52 — строгий вход API

def _no_echo(r, *sent):
    for value in sent:
        assert value not in r.text, f"в ответе {r.status_code} вернулись присланные данные: {value[:40]!r}"


def _invalid(r, *sent):
    assert r.status_code == 422, (r.status_code, r.text[:300])
    _no_echo(r, *sent)


BAD_AMOUNTS = ["0", "-1", "-0.01", "10000001", "10000000.01", "NaN", "Infinity", "-Infinity", "1e400", '"сто"', "null"]


def test_c52_amounts_are_finite_positive_and_capped():
    client = client_with("katya", raise_server_exceptions=False)
    reset(client, "katya")
    goal_id = client.get("/api/goals/katya").json()[0]["id"]
    before = snapshot("katya")
    bodies = {
        "/api/payments/topup": '{{"persona_id": "katya", "sender": "Мама", "amount": {a}}}',
        "/api/payments/pay": '{{"persona_id": "katya", "merchant": "Магазин", "category": "food", "amount": {a}}}',
        "/api/payments/transfer": '{{"persona_id": "katya", "to": "получатель-маркер", "amount": {a}}}',
        "/api/goals": '{{"persona_id": "katya", "title": "цель-маркер", "target": {a}}}',
        f"/api/goals/{goal_id}/deposit": '{{"persona_id": "katya", "amount": {a}}}',
    }
    for url, template in bodies.items():
        for amount in BAD_AMOUNTS:
            r = client.post(url, content=template.format(a=amount).encode(), headers={"Content-Type": "application/json"})
            assert r.status_code == 422, (url, amount, r.status_code, r.text[:200])
            _no_echo(r, "получатель-маркер", "цель-маркер", "10000001", "1e400")
    assert snapshot("katya") == before, "отклонённые запросы изменили аккаунт"

    r = client.post("/api/payments/topup", json={"persona_id": "katya", "sender": "Мама", "amount": 10_000_000})
    assert r.status_code == 200, r.text  # граница: ровно 10 млн — допустимо
    reset(client, "katya")


BAD_IDS = ["PLUMBUS", "plum-bus", "plumbus.json", "..%5Cplumbus", "%2E%2E%5C%2E%2E%5Cplumbus", "plumbus%00",
           "plumbus%20", "%D0%BF%D0%BB%D1%8E%D0%BC%D0%B1%D1%83%D1%81", "plumbus%3B"]
PATH_ID_URLS = ["/api/lessons/{}", "/api/quest/{}", "/api/personas/{}", "/api/personas/{}/transactions",
                "/api/goals/{}", "/api/progress/{}", "/api/avatar/{}", "/api/demo/{}", "/api/risk/{}/live"]
TRAVERSALS = ["..%5Cpersonas", "..%5Clegal", "..%5C..%5Ccontent%5Clegal", "%2E%2E%5Cpersonas", "..%2Fpersonas",
              "%2E%2E%2F%2E%2E%2Fbackend%2Fapp%2Fmain", "..%2F..%2F.env", "..%5C..%5C..%5C.env"]


def test_c52_path_outside_content_is_unreachable():
    client = client_with(*PERSONAS, raise_server_exceptions=False)
    leaks = ("card_age_days", "uk187", "verified_note", "import ", "POSTGRES", "drop_job")
    for template in PATH_ID_URLS:
        for bad in TRAVERSALS:
            r = client.get(template.format(bad))
            assert r.status_code in (400, 401, 403, 404, 422), (template.format(bad), r.status_code)
            assert not any(leak in r.text for leak in leaks), (template.format(bad), r.text[:200])


def test_c52_ids_in_path_are_422_without_echo():
    client = client_with(*PERSONAS, raise_server_exceptions=False)
    assert client.get("/api/lessons/ndfl").status_code == 200
    assert client.get("/api/quest/drop_job").status_code == 200
    violations = []
    for template in PATH_ID_URLS:
        for bad in BAD_IDS:
            r = client.get(template.format(bad))
            echoed = any(s in r.text for s in ("plumbus", "PLUMBUS", "plum-bus", "плюмбус"))
            if r.status_code != 422 or echoed:
                violations.append(f"{template.format(bad)} → {r.status_code} {r.text[:60]}")
    assert not violations, "идентификатор в пути не по [a-z0-9_]:\n" + "\n".join(violations)


def test_c52_ids_in_body_are_422_without_echo():
    client = client_with(*PERSONAS, raise_server_exceptions=False)
    for bad in ("../plumbus", "..\\plumbus", "PLUMBUS", "artem ", "artem\x00"):
        _invalid(client.post("/api/payments/topup", json={"persona_id": bad, "sender": "Мама", "amount": 100}),
                 "plumbus", "PLUMBUS")
        _invalid(client.post("/api/session", json={"persona_id": bad}), "plumbus", "PLUMBUS")
    for field in ("lesson_id", "quest_id"):
        for bad in ("../plumbus", "..\\plumbus", "Plumbus", "plumbus.json"):
            _invalid(client.post("/api/progress", json={"persona_id": "katya", field: bad}), "plumbus", "Plumbus")


TOO_BIG = 13 * 1024 * 1024  # больше 12 МБ при любом счёте (10^6 или 2^20)


def test_c52_body_over_12mb_is_413():
    big = json.dumps({"text": "а" * (TOO_BIG // 2)}).encode()
    assert len(big) > TOO_BIG
    for url in ("/api/shield/check", "/api/sos/evidence", "/api/assistant/chat"):
        r = public.post(url, content=big, headers={"Content-Type": "application/json"})
        assert r.status_code == 413, (url, r.status_code)


def test_c52_body_over_12mb_without_content_length_is_413():
    def chunks():  # httpx отправит Transfer-Encoding: chunked, без Content-Length
        yield b'{"text": "'
        for _ in range(TOO_BIG // (1024 * 1024)):
            yield b"a" * (1024 * 1024)
        yield b'"}'

    r = public.post("/api/shield/check", content=chunks(), headers={"Content-Type": "application/json"})
    assert r.status_code == 413, r.status_code


def test_c52_body_under_12mb_is_not_413():
    body = json.dumps({"text": "a" * (11 * 1024 * 1024)}).encode()
    r = public.post("/api/shield/check", content=body, headers={"Content-Type": "application/json"})
    assert r.status_code == 422  # длинный текст — это лимит поля (C38), а не размера тела


def test_c52_validation_errors_are_422_without_echo_and_never_500():
    client = client_with("katya", raise_server_exceptions=False)
    field_violations = [
        ("/api/shield/check", '{"text": 5}'),
        ("/api/shield/check", '{"text": ["мусор-маркер"]}'),
        ("/api/shield/check", '{"text": {"$gt": "мусор-маркер"}}'),
        ("/api/shield/check", '{"image_base64": 5}'),
        ("/api/shield/check", "[]"),
        ("/api/shield/check", '"мусор-маркер"'),
        ("/api/assistant/chat", '{"persona_id": "katya", "message": "привет", "history": "мусор-маркер"}'),
        ("/api/assistant/chat", '{"persona_id": "katya", "message": "привет", "history": [{"role": "admin", "text": "мусор-маркер"}]}'),
        ("/api/assistant/chat", '{"persona_id": "katya", "message": "привет", "history": [5]}'),
        ("/api/assistant/chat", '{"persona_id": "katya", "message": ["мусор-маркер"]}'),
        ("/api/payments/transfer", '{"persona_id": "katya", "to": "x", "amount": {"мусор-маркер": 1}}'),
        ("/api/payments/transfer", '{"persona_id": "katya", "to": ["мусор-маркер"], "amount": 100}'),
        ("/api/sos/evidence", '{"persona_id": "katya", "images_base64": "мусор-маркер"}'),
        ("/api/sos/evidence", '{"persona_id": "katya", "images_base64": [5, null]}'),
        ("/api/session", '{"persona_id": 5}'),
        ("/api/session", "{}"),
    ]
    for url, body in field_violations:
        r = client.post(url, content=body.encode(), headers={"Content-Type": "application/json"})
        assert r.status_code == 422, (url, body, r.status_code, r.text[:200])
        _no_echo(r, "мусор-маркер")

    # тело, которое вообще не разбирается как JSON, — отказ 4xx, не 500
    malformed = ["{", "{'text': 'x'}", '{"text": "x",}', "\x00\x01\x02", "[" * 100_000 + "]" * 100_000,
                 '{"text": ' + "[" * 100_000 + "]" * 100_000 + "}"]
    for body in malformed:
        for url in ("/api/shield/check", "/api/assistant/chat", "/api/payments/topup"):
            r = client.post(url, content=body.encode(), headers={"Content-Type": "application/json"})
            assert 400 <= r.status_code < 500, (url, body[:20], r.status_code)


# ================================================================ C53 — устройство сессии героя

def _token_bits(token: str) -> int:
    token = urllib.parse.unquote(token).strip('"')
    if re.fullmatch(r"[0-9a-fA-F]+", token):
        return 4 * len(token)
    return 6 * len(re.sub(r"[^A-Za-z0-9_\-+/]", "", token))


def test_c53_session_cookie_is_random_httponly_strict_api_path_with_lifetime():
    tokens = set()
    for _ in range(10):
        r = TestClient(app).post("/api/session", json={"persona_id": "artem"})
        assert r.status_code == 200
        cookie = set_cookies(r)["start_demo_artem"]
        assert cookie.get("httponly") is True
        assert str(cookie.get("samesite", "")).lower() == "strict"
        assert cookie.get("path") == "/api"
        assert int(cookie.get("max-age", 0) or 0) > 0 or cookie.get("expires"), "у cookie нет срока жизни"
        assert _token_bits(cookie["value"]) >= 256, f"токен короче 256 бит: {cookie['value']!r}"
        tokens.add(cookie["value"])
    assert len(tokens) == 10, "токены повторяются"
    assert len({t[:12] for t in tokens}) == 10, "у токенов общий префикс — похоже на счётчик, а не на случайность"


def _reachable_contains(roots, needle: str, limit=500_000) -> bool:
    needle_bytes = needle.encode()
    seen, stack, visited = set(), list(roots), 0
    skip = (types.ModuleType, types.FunctionType, types.BuiltinFunctionType, types.MethodType, types.CodeType)
    while stack and visited < limit:
        obj = stack.pop()
        if id(obj) in seen:
            continue
        seen.add(id(obj))
        visited += 1
        if isinstance(obj, str):
            if needle in obj:
                return True
        elif isinstance(obj, (bytes, bytearray)):
            if needle_bytes in obj:
                return True
        elif isinstance(obj, (bool, int, float, type(None))) or isinstance(obj, skip):
            continue
        elif isinstance(obj, type):
            if obj.__module__.startswith("app"):
                stack.extend(vars(obj).values())
        elif isinstance(obj, dict):
            stack.extend(obj.keys())
            stack.extend(obj.values())
        elif isinstance(obj, (list, tuple, set, frozenset, collections.deque)):
            stack.extend(obj)
        else:
            attrs = getattr(obj, "__dict__", None)
            if isinstance(attrs, dict):
                stack.extend(attrs.values())
            for klass in type(obj).__mro__:
                for slot in getattr(klass, "__slots__", ()) or ():
                    if isinstance(slot, str) and hasattr(obj, slot):
                        stack.append(getattr(obj, slot, None))
    return False


def test_c53_server_keeps_only_token_hash_and_delete_revokes():
    client = TestClient(app, raise_server_exceptions=False)
    r = client.post("/api/session", json={"persona_id": "artem"})
    token = set_cookies(r)["start_demo_artem"]["value"]
    header = {"Cookie": f"start_demo_artem={token}"}
    assert TestClient(app).get("/api/personas/artem", headers=header).status_code == 200

    roots = [vars(m) for name, m in list(sys.modules.items()) if name == "app" or name.startswith("app.")]
    description = next(p for p in json.loads((ROOT / "content" / "personas.json").read_text(encoding="utf-8"))
                       if p["id"] == "artem")["description"]
    assert _reachable_contains(roots, description), "контроль обхода: данные героя в памяти сервера находятся"
    assert not _reachable_contains(roots, urllib.parse.unquote(token)), "сервер хранит сам токен, а не его хэш"
    assert token not in snapshot("artem")

    assert client.delete("/api/session/artem").status_code in (200, 204)
    assert TestClient(app, raise_server_exceptions=False).get("/api/personas/artem", headers=header).status_code == 401


def test_c53_public_persona_list_is_minimal():
    r = TestClient(app).get("/api/personas")
    assert r.status_code == 200
    personas = r.json()
    assert {p["id"] for p in personas} == set(PERSONAS)
    allowed = {"id", "name", "age", "segment", "description"}
    for persona in personas:
        assert set(persona) <= allowed, f"лишние поля без сессии: {set(persona) - allowed}"
        assert persona["name"] and persona["description"]
    assert "balance" not in r.text and "transactions" not in r.text and "history" not in r.text


# ================================================================ C38 (дополнение) — 413 до распознавания

@pytest.fixture
def no_ocr(monkeypatch):
    """Распознавание недоступно: настоящая картинка дойдёт до него и получит 503, отбракованная — нет."""
    monkeypatch.setitem(sys.modules, "easyocr", None)


def _shield_image(image: str):
    return public.post("/api/shield/check", json={"image_base64": image})


def test_c38_valid_image_reaches_recognition(no_ocr):
    # контроль для «до распознавания»: настоящая картинка проходит проверки и упирается в распознавание
    r = _shield_image(data_url(png_of_size(4_500_000)))
    assert r.status_code in (200, 503), (r.status_code, r.text[:200])


@pytest.mark.parametrize("size", [5_245_000, 5_800_000], ids=["5.0MiB+", "5.8MB"])
def test_c38_image_over_5mb_is_413(no_ocr, size):
    image = png_of_size(size)  # больше и 5 000 000, и 5 МиБ (5 242 880) байт
    assert len(image) == size
    r = _shield_image(data_url(image))
    assert r.status_code == 413, (size, r.status_code, r.text[:200])


@pytest.mark.parametrize("image", [
    data_url(png(6000, 5000, bit_depth=1)),                        # 30 млн пикселей в маленьком файле
    data_url(png(60000, 60000, bit_depth=1, idat=zlib.compress(b"\x00" * 64))),  # заголовок обещает 3,6 млрд
    data_url(jpeg_header(60000, 60000), "image/jpeg"),
    data_url(webp_header(16000, 16000), "image/webp"),
], ids=["png-30mpx", "png-header-3.6gpx", "jpeg-header-3.6gpx", "webp-header-256mpx"])
def test_c38_image_over_25_megapixels_is_413(no_ocr, image):
    r = _shield_image(image)
    assert r.status_code == 413, (r.status_code, r.text[:200])


def test_c38_exactly_25_megapixels_is_not_413(no_ocr):
    r = _shield_image(data_url(png(5000, 5000, bit_depth=1)))
    assert r.status_code in (200, 503), (r.status_code, r.text[:200])


def test_c38_safe_exit_checks_signature_of_each_image():
    client = client_with("artem", raise_server_exceptions=False)
    reset(client, "artem")
    not_images = {
        "gif": b"GIF89a\x01\x00\x01\x00\x80\x00\x00\xff\xff\xff\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;",
        "text": "просто текст, а не картинка".encode(),
        "pdf": b"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\n",
        "svg": b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
    }
    for name, data in not_images.items():
        r = client.post("/api/sos/evidence", json={"persona_id": "artem", "images_base64": [PNG_1PX, data_url(data)]})
        assert r.status_code == 422, (name, r.status_code)
    report = client.post("/api/sos/report", json={"persona_id": "artem", "branch": "A"}).json()
    assert report["attachments"] == [], "отклонённые пакеты не должны попадать в обращения"
    ok = client.post("/api/sos/evidence", json={"persona_id": "artem", "images_base64": [PNG_1PX, PNG_1PX]})
    assert ok.status_code == 200 and ok.json()["count"] == 2
