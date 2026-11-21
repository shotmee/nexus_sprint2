from fastapi import APIRouter, HTTPException, Request

from app import content
from app.config import settings
from app.schemas import AssistantRequest, AssistantResponse
from app.security import access, ratelimit
from app.services import assistant
from app.services.bank import bank

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


@router.post("/chat", response_model=AssistantResponse)
def chat(req: AssistantRequest, request: Request):
    """Ответ ассистента. Он видит сводку по счёту героя — поэтому только с сессией этого героя (C30)."""
    if req.persona_id not in content.personas():
        raise HTTPException(404, f"Нет персонажа {req.persona_id}")
    access.require(request, req.persona_id)
    ratelimit.check(request, "assistant", settings.rate_assistant_per_minute)
    history = [m.model_dump() for m in req.history]
    return assistant.reply(bank.get(req.persona_id), req.message, history)
