"""Вход на стенд: весь сайт закрыт логином и паролем, пока его не открыли члены команды или жюри.

- Пароли хранятся только хэшем scrypt в переменной SITE_USERS («логин=хэш,логин=хэш»), хэш делает
  `python -m app.security.users add <логин>`.
- После входа — cookie `start_auth`: HttpOnly, SameSite=Strict, Secure, подписана HMAC-SHA256 (AUTH_SECRET),
  живёт AUTH_TTL_HOURS. В подпись входит отпечаток хэша пароля: смена пароля или удаление логина
  сразу закрывает все старые входы. «Выйти» отзывает cookie на сервере.
- Подбор пароля: после LOGIN_MAX_FAILURES ошибок с одного IP или LOGIN_MAX_FAILURES_USER ошибок в один логин
  за LOGIN_WINDOW_MINUTES вход закрывается на LOGIN_LOCKOUT_MINUTES (30 — ГОСТ Р 57580.1, РД.11) от последней
  ошибки, с 429 даже на верный пароль. Ответ на неверный логин и неверный пароль одинаковый и по тексту,
  и по времени (для неизвестного логина тоже считаем scrypt).
- nginx спрашивает /api/auth/check перед отдачей любой страницы и статики (frontend/nginx.conf), а бэкенд
  сам проверяет cookie у каждого запроса к /api (main.py) — на случай, если его откроют в обход nginx.
"""
import base64
import hashlib
import hmac
import json
import logging
import re
import secrets
import threading
import time
from functools import lru_cache

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field

from app.config import settings
from app.security import AccessDenied
from app.security.ratelimit import client_ip, limiter, login_locked

log = logging.getLogger(__name__)

COOKIE = "start_auth"
USERNAME_RE = re.compile(r"^[a-z0-9_.-]{1,32}$")

# scrypt: N=2^15, r=8 — 32 МБ памяти и ~0,1 с на проверку; перебор на GPU становится дорогим
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**15, 8, 1
_MAXMEM = 64 * 1024 * 1024


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


# ---------- Пароли ----------
def hash_password(password: str, *, n: int = SCRYPT_N, r: int = SCRYPT_R, p: int = SCRYPT_P) -> str:
    """Хэш в формате scrypt:N:r:p:соль:хэш — без «$» и «=», чтобы docker compose не портил его в .env."""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, maxmem=_MAXMEM, dklen=32)
    return f"scrypt:{n}:{r}:{p}:{_b64(salt)}:{_b64(digest)}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algo, n, r, p, salt, expected = encoded.split(":")
        if algo != "scrypt":
            return False
        digest = hashlib.scrypt(
            password.encode(), salt=_unb64(salt), n=int(n), r=int(r), p=int(p), maxmem=_MAXMEM, dklen=32
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest, _unb64(expected))


# Для неизвестного логина тоже считаем scrypt: по времени ответа нельзя понять, есть ли такой логин
_DUMMY_HASH = hash_password(secrets.token_urlsafe(16), n=SCRYPT_N)


@lru_cache(maxsize=8)
def _parse_users(raw: str) -> dict[str, str]:
    users = {}
    for item in raw.split(","):
        name, sep, encoded = item.strip().partition("=")
        name = name.strip().lower()
        if not sep or not USERNAME_RE.match(name) or not encoded.startswith("scrypt:"):
            if item.strip():
                log.error("SITE_USERS: пропущена неверная запись для «%s»", name[:32])
            continue
        users[name] = encoded.strip()
    return users


def users() -> dict[str, str]:
    return _parse_users(settings.site_users)


# ---------- Подписанный токен входа ----------
_random_secret = secrets.token_bytes(32)
_secret_warned = False


def _secret() -> bytes:
    global _secret_warned
    if settings.auth_secret:
        return settings.auth_secret.encode()
    if not _secret_warned:
        log.warning("AUTH_SECRET не задан: входы будут сброшены при перезапуске бэкенда")
        _secret_warned = True
    return _random_secret


def _fingerprint(encoded_hash: str) -> str:
    return hashlib.sha256(encoded_hash.encode()).hexdigest()[:16]


def _sign(payload: bytes) -> str:
    return _b64(hmac.new(_secret(), payload, hashlib.sha256).digest())


def issue_token(username: str) -> str:
    payload = json.dumps(
        {
            "u": username,
            "exp": int(time.time()) + settings.auth_ttl_hours * 3600,
            "n": secrets.token_urlsafe(12),
            "p": _fingerprint(users()[username]),
        },
        separators=(",", ":"),
    ).encode()
    return f"{_b64(payload)}.{_sign(payload)}"


_revoked: dict[str, int] = {}  # отозванные «Выйти» токены: nonce → когда истекает
_revoked_lock = threading.Lock()


def _decode(token: str) -> dict | None:
    try:
        body, sig = token.split(".")
        payload = _unb64(body)
    except ValueError:
        return None
    if not hmac.compare_digest(sig, _sign(payload)):
        return None
    try:
        data = json.loads(payload)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def verify_token(token: str | None) -> str | None:
    """Логин, если cookie настоящая, не истекла, не отозвана и пароль с тех пор не меняли. Иначе None."""
    if not token or len(token) > 512:
        return None
    data = _decode(token)
    if not data:
        return None
    user, exp, nonce, fp = data.get("u"), data.get("exp"), data.get("n"), data.get("p")
    if not isinstance(user, str) or not isinstance(exp, int) or exp < time.time():
        return None
    encoded = users().get(user)
    if not encoded or not isinstance(fp, str) or not hmac.compare_digest(fp, _fingerprint(encoded)):
        return None
    with _revoked_lock:
        if nonce in _revoked:
            return None
    return user


def revoke(token: str | None) -> None:
    data = _decode(token) if token else None
    if not data:
        return
    now = int(time.time())
    with _revoked_lock:
        for n, exp in list(_revoked.items()):
            if exp < now:
                del _revoked[n]
        _revoked[str(data.get("n"))] = int(data.get("exp") or now)


def current_user(request: Request) -> str | None:
    return verify_token(request.cookies.get(COOKIE))


# Без входа доступны только они: проверка «жив ли сервер», сам вход и его статус
PUBLIC_PATHS = {"/api/health", "/api/auth/login", "/api/auth/logout", "/api/auth/check", "/api/auth/status"}


def require_site_auth(request: Request) -> None:
    """Для middleware в main.py: любой запрос, кроме PUBLIC_PATHS, — только после входа."""
    # scope["path"], а не request.url.path: второй собирается из заголовка Host и подделывается (C60)
    if not settings.site_auth or request.scope["path"] in PUBLIC_PATHS:
        return
    if not users():
        raise AccessDenied(503, "auth_not_configured", "Вход на стенд не настроен: задайте SITE_USERS")
    if current_user(request) is None:
        raise AccessDenied(401, "auth_required", "Войдите на стенд")


def check_configuration() -> None:
    """При старте: с включённым входом и без пользователей бэкенд не поднимается — закрыто по умолчанию."""
    if not settings.site_auth:
        log.warning("SITE_AUTH=false: сайт открыт без входа — так можно только локально")
        return
    if not users():
        raise RuntimeError(
            "SITE_AUTH включён, но SITE_USERS пуст. Создайте пользователя: python -m app.security.users add jury "
            "(или SITE_AUTH=false для локальной разработки)"
        )
    if len(settings.auth_secret) < 32:
        log.warning("AUTH_SECRET короче 32 символов или не задан: python -m app.security.users secret")


# ---------- API ----------
router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE, token, max_age=settings.auth_ttl_hours * 3600, path="/",
        httponly=True, secure=settings.cookie_secure, samesite="strict",
    )


@router.post("/login")
def login(req: LoginRequest, request: Request, response: Response):
    """Вход. Синхронная функция: scrypt считается в пуле потоков и не блокирует остальные запросы."""
    window = settings.login_window_minutes * 60
    lockout = settings.login_lockout_minutes * 60
    username = req.username.strip().lower()
    ip_key, user_key = f"login-ip:{client_ip(request)}", f"login-user:{username[:32]}"
    if settings.rate_limit_enabled:
        for key in (ip_key, user_key):
            wait = limiter.locked_for(key)
            if wait is not None:
                raise login_locked(wait)

    encoded = users().get(username) if settings.site_auth else None
    ok = verify_password(req.password, encoded or _DUMMY_HASH) and encoded is not None
    if not ok:
        if settings.rate_limit_enabled:
            for key, limit, what in ((ip_key, settings.login_max_failures, "IP"),
                                     (user_key, settings.login_max_failures_user, "логин")):
                if limiter.fail(key, limit, window, lockout):
                    # Сам логин не пишем (C64): туда иногда по ошибке вводят пароль
                    log.warning("Вход закрыт на %s мин: %s неудачных попыток за %s мин на %s (последняя с %s)",
                                settings.login_lockout_minutes, limit, settings.login_window_minutes, what,
                                client_ip(request))
        log.info("Неудачный вход с %s", client_ip(request))
        raise AccessDenied(401, "bad_credentials", "Неверный логин или пароль")

    limiter.clear(ip_key)
    _set_cookie(response, issue_token(username))
    # Кто и когда входил (C64): у каждого свой логин, поэтому вход связан с человеком. Логин здесь — из SITE_USERS,
    # а не произвольный текст; при неудачном входе логин не пишем — туда иногда по ошибке вводят пароль
    log.info("Вход на стенд: «%s» с %s", username, client_ip(request))
    return {"user": username}


@router.post("/logout")
def logout(request: Request, response: Response):
    user = current_user(request) if settings.site_auth else None
    if user:
        log.info("Выход со стенда: «%s»", user)
    revoke(request.cookies.get(COOKIE))
    response.delete_cookie(COOKIE, path="/", httponly=True, secure=settings.cookie_secure, samesite="strict")
    return {"ok": True}


@router.get("/check", status_code=204)
def check(request: Request):
    """Для nginx auth_request: 204 — пускать, 401 — вести на страницу входа."""
    if settings.site_auth and current_user(request) is None:
        raise AccessDenied(401, "auth_required", "Войдите на стенд")
    return Response(status_code=204)


@router.get("/status")
def status(request: Request):
    """Включён ли вход и кто вошёл — чтобы фронт показал кнопку «Выйти»."""
    return {"enabled": settings.site_auth, "user": current_user(request) if settings.site_auth else None}
