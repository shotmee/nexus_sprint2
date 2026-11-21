"""Сессия демо: фронт открывает её при выборе героя (П4), дальше все запросы к данным героя идут с ней (Б5)."""
from datetime import datetime

from fastapi import APIRouter, Request, Response

from app.api.params import PathId
from app.config import settings
from app.schemas import SessionRequest, SessionResponse
from app.security import access, ratelimit

router = APIRouter(prefix="/api/session", tags=["session"])


@router.post("", response_model=SessionResponse)
def open_session(req: SessionRequest, request: Request, response: Response):
    ratelimit.check(request, "session", settings.rate_session_per_minute)
    expires = access.open_session(req.persona_id, response)
    return SessionResponse(persona_id=req.persona_id, expires_at=datetime.fromtimestamp(expires))


@router.delete("/{persona_id}")
def close_session(persona_id: PathId, request: Request, response: Response):
    access.close_session(request, persona_id, response)
    return {"ok": True}
