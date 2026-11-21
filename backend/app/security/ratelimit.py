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

    def blocked_for(self, key: str, limit: int, period: float) -> float | None:
        """Проверить без учёта нового запроса (для неудачных входов: считаем только ошибки)."""
        now = time.monotonic()
        with self._lock:
            hits = self._window(key, period, now)
            return max(hits[0] + period - now, 0.0) if len(hits) >= limit else None

    def add(self, key: str, period: float) -> None:
        now = time.monotonic()
        with self._lock:
            self._window(key, period, now).append(now)

    def clear(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)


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


def check(request: Request, bucket: str, per_minute: int) -> None:
    """Пропустить запрос или ответить 429 с Retry-After."""
    if not settings.rate_limit_enabled:
        return
    wait = limiter.hit(f"{bucket}:{client_ip(request)}", per_minute, 60.0)
    if wait is not None:
        raise too_many(wait)
