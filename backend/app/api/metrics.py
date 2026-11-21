from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app import content
from app.api.params import QueryId
from app.security import access
from app.services import metrics
from app.services.bank import bank

router = APIRouter(prefix="/api/metrics", tags=["metrics"])


class ClientEvent(BaseModel):
    persona_id: str = Field(min_length=1, max_length=32, pattern=r"^[a-z0-9_]+$")
    name: Literal["intercept_cancelled", "safe_exit_opened"]
    action: str | None = Field(None, max_length=32)  # для intercept_cancelled: cancel, call_bank или offered_job


@router.post("/events")
def client_event(req: ClientEvent, request: Request):
    """События, которые решаются в интерфейсе без запроса к банку: отмена после перехвата, открытие «Безопасного выхода»."""
    if req.persona_id not in content.personas():
        raise HTTPException(404, f"Нет персонажа {req.persona_id}")
    access.require(request, req.persona_id)
    data = {"action": req.action} if req.action else {}
    metrics.log(bank.get(req.persona_id), req.name, **data)
    return {"ok": True}


@router.get("/summary")
def summary(persona_id: QueryId, request: Request):
    """Метрики демо по аккаунту героя — только с его сессией. Сводки «по всем аккаунтам» наружу больше нет:
    это были бы данные чужих сессий (C30)."""
    if persona_id not in content.personas():
        raise HTTPException(404, f"Нет персонажа {persona_id}")
    access.require(request, persona_id)
    return metrics.summary([bank.get(persona_id)])
