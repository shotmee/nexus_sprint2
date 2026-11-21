"""Защита стенда: вход по логину (auth), доступ только к своему герою (access), частота запросов (ratelimit).

Утверждения и тесты к ним — docs/security/claims.md.
"""
from fastapi import Request
from fastapi.responses import JSONResponse


class AccessDenied(Exception):
    """Отказ с машиночитаемым кодом: фронт по нему решает — вести на вход, открыть сессию или показать ошибку."""

    def __init__(self, status: int, code: str, message: str, headers: dict | None = None) -> None:
        super().__init__(message)
        self.status, self.code, self.message, self.headers = status, code, message, headers or {}


def denied_response(e: AccessDenied) -> JSONResponse:
    return JSONResponse({"detail": e.message, "code": e.code}, status_code=e.status, headers=e.headers)


async def access_denied_handler(_: Request, e: AccessDenied) -> JSONResponse:
    return denied_response(e)
