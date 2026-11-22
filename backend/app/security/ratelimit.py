"""Ограничение частоты запросов с одного IP (C31): скользящее окно в памяти процесса.

Бэкенд работает одним процессом (docs/deploy.md), поэтому общего хранилища не нужно. Перед ним nginx
ставит свой грубый лимит (frontend/nginx.conf), а здесь — точный, по видам запросов, и он проверяется тестами.
"""
import math
import threading
import time
from collections import deque

from fastapi import Request

from app.config import settings
from app.security import AccessDenied

_MAX_KEYS = 50_000  # чтобы поток запросов с разных IP не съел память


class SlidingWindow:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._locks: dict[str, float] = {}  # ключ → до какого момента (time.monotonic) вход закрыт
        self._lock = threading.Lock()

    def _window(self, key: str, period: float, now: float) -> deque[float]:
        hits = self._hits.get(key)
        if hits is None:
            if len(self._hits) >= _MAX_KEYS:
                self._hits.clear()  # аварийный сброс лучше, чем падение процесса
            hits = self._hits[key] = deque()
        while hits and hits[0] <= now - period:
            hits.popleft()
        return hits

    def hit(self, key: str, limit: int, period: float) -> float | None:
        """Засчитать запрос. None — можно; число — через сколько секунд повторить."""
        now = time.monotonic()
        with self._lock:
            hits = self._window(key, period, now)
            if len(hits) >= limit:
                return max(hits[0] + period - now, 0.0)
            hits.append(now)
            return None

    # ---- Блокировка после неудачных входов (C57, ГОСТ Р 57580.1, РД.11) ----
    # Ошибки считаются в скользящем окне, но блокировка — отдельно и на фиксированный срок от последней ошибки.
    # Раньше «блокировкой» было само окно: вход открывался, как только самая ранняя ошибка выходила из окна,
    # и при растянутых ошибках это занимало пару минут вместо 15.

    def locked_for(self, key: str) -> float | None:
        """Сколько секунд ещё действует блокировка ключа; None — не заблокирован."""
        now = time.monotonic()
        with self._lock:
            until = self._locks.get(key)
            if until is None:
                return None
            if until <= now:
                del self._locks[key]
                return None
            return until - now

    def fail(self, key: str, limit: int, period: float, lock_seconds: float) -> bool:
        """Засчитать неудачную попытку. На limit-й за period — блокировка на lock_seconds от этой попытки,
        счёт ошибок начинается заново. Возвращает True, если ключ только что заблокирован."""
        now = time.monotonic()
        with self._lock:
            hits = self._window(key, period, now)
            hits.append(now)
            if len(hits) < limit:
                return False
            if len(self._locks) >= _MAX_KEYS:
                self._locks = {k: t for k, t in self._locks.items() if t > now}
            self._locks[key] = now + lock_seconds
            self._hits.pop(key, None)
            return True

    def clear(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._hits.clear()
                self._locks.clear()
            else:
                self._hits.pop(key, None)
                self._locks.pop(key, None)


limiter = SlidingWindow()


def client_ip(request: Request) -> str:
    """IP клиента. X-Real-IP ставит наш nginx и перезаписывает присланный клиентом, поэтому верим ему
    только с TRUST_PROXY=true — когда бэкенд закрыт от внешнего мира и доступен лишь через nginx."""
    if settings.trust_proxy:
        real = request.headers.get("x-real-ip", "").strip()
        if real:
            return real[:64]
    return request.client.host if request.client else "unknown"


def too_many(retry_after: float) -> AccessDenied:
    seconds = max(1, math.ceil(retry_after))
    return AccessDenied(
        429, "rate_limited", f"Слишком много запросов. Повторите через {seconds} с.", {"Retry-After": str(seconds)}
    )


def login_locked(retry_after: float) -> AccessDenied:
    """429 на вход во время блокировки: срок в минутах, чтобы человек понял, сколько ждать."""
    seconds = max(1, math.ceil(retry_after))
    minutes = math.ceil(seconds / 60)
    return AccessDenied(
        429, "login_locked",
        f"Слишком много неудачных попыток входа. Вход закрыт, попробуйте через {minutes} мин.",
        {"Retry-After": str(seconds)},
    )


def check(request: Request, bucket: str, per_minute: int) -> None:
    """Пропустить запрос или ответить 429 с Retry-After."""
    if not settings.rate_limit_enabled:
        return
    wait = limiter.hit(f"{bucket}:{client_ip(request)}", per_minute, 60.0)
    if wait is not None:
        raise too_many(wait)
