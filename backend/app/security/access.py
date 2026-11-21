"""Сессия демо: доступ только к данным своего героя (C30, C53).

При выборе героя фронт вызывает POST /api/session {persona_id}. Сервер выдаёт случайный токен
(256 бит), привязанный к этому герою, и кладёт его в cookie `start_demo_<герой>`: HttpOnly, SameSite=Strict,
Path=/api. На сервере хранится только SHA-256 токена. Любой запрос к данным героя — операции, баланс,
профиль, переводы, «Безопасный выход», ассистент, цели, метрики, шаги и поток сценария — проходит через
require(): без сессии этого героя — 401, с токеном другого героя — 403, с истёкшим или выдуманным — 401.

Cookie у каждого героя своя, поэтому в двух вкладках можно держать двух разных героев.
"""
import hashlib
import re
import secrets
import threading
import time
from dataclasses import dataclass

from fastapi import Request, Response

from app import content
from app.config import settings
from app.security import AccessDenied

COOKIE_PREFIX = "start_demo_"
PERSONA_ID_RE = re.compile(r"^[a-z0-9_]{1,32}$")
MAX_SESSIONS = 20_000


@dataclass
class _Session:
    persona_id: str
    expires_at: float


_sessions: dict[str, _Session] = {}  # sha256(токен) → сессия
_lock = threading.Lock()


def cookie_name(persona_id: str) -> str:
    return COOKIE_PREFIX + persona_id


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _cleanup(now: float) -> None:
    for key in [k for k, s in _sessions.items() if s.expires_at <= now]:
        del _sessions[key]
    while len(_sessions) >= MAX_SESSIONS:  # самые старые уходят первыми
        del _sessions[min(_sessions, key=lambda k: _sessions[k].expires_at)]


def open_session(persona_id: str, response: Response) -> float:
    """Новая сессия героя; возвращает время окончания (unix)."""
    if not PERSONA_ID_RE.match(persona_id) or persona_id not in content.personas():
        raise AccessDenied(404, "unknown_persona", f"Нет персонажа {persona_id[:32]}")
    token = secrets.token_urlsafe(32)
    ttl = settings.demo_session_ttl_hours * 3600
    now = time.time()
    with _lock:
        _cleanup(now)
        _sessions[_digest(token)] = _Session(persona_id, now + ttl)
    response.set_cookie(
        cookie_name(persona_id), token, max_age=ttl, path="/api",
        httponly=True, secure=settings.cookie_secure, samesite="strict",
    )
    return now + ttl


def close_session(request: Request, persona_id: str, response: Response) -> None:
    if PERSONA_ID_RE.match(persona_id):
        token = request.cookies.get(cookie_name(persona_id))
        if token:
            with _lock:
                _sessions.pop(_digest(token), None)
        response.delete_cookie(
            cookie_name(persona_id), path="/api", httponly=True, secure=settings.cookie_secure, samesite="strict"
        )


def require(request: Request, persona_id: str | None) -> None:
    """Пропустить запрос к данным героя или отказать: 401 — нет или истекла сессия, 403 — сессия чужого героя."""
    if not persona_id or not PERSONA_ID_RE.match(persona_id):
        raise AccessDenied(401, "session_required", "Откройте кабинет героя заново")
    token = request.cookies.get(cookie_name(persona_id))
    if not token or len(token) > 128:
        raise AccessDenied(401, "session_required", "Откройте кабинет героя заново")
    with _lock:
        session = _sessions.get(_digest(token))
    if session is None or session.expires_at <= time.time():
        raise AccessDenied(401, "session_expired", "Сессия истекла — откройте кабинет героя заново")
    if session.persona_id != persona_id:
        raise AccessDenied(403, "forbidden_persona", "Нет доступа к данным другого героя")


def require_scenario(request: Request, scenario_id: str) -> None:
    """Сценарий принадлежит своему герою: шаги и поток доступны только с его сессией."""
    require(request, content.scenario(scenario_id)["persona_id"])


def reset_all() -> None:
    """Для тестов."""
    with _lock:
        _sessions.clear()
