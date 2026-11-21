from fastapi import APIRouter, HTTPException, Request

from app import content
from app.config import settings
from app.schemas import ShieldRequest, ShieldResponse
from app.security import access, ratelimit
from app.services import metrics, shield
from app.services.bank import bank

router = APIRouter(prefix="/api/shield", tags=["shield"])


@router.post("/check", response_model=ShieldResponse)
def check(req: ShieldRequest, request: Request):
    """Проверка сообщения. Без героя — открытый инструмент; с persona_id — пишет событие в метрики героя,
    поэтому нужна его сессия. Не чаще RATE_SHIELD_PER_MINUTE с одного IP (C31): так вербовщику дороже
    подбирать текст, который Щит пропустит."""
    if not req.text and not req.image_base64:
        raise HTTPException(422, "Нужен text или image_base64")
    if req.persona_id is not None:
        if req.persona_id not in content.personas():
            raise HTTPException(404, f"Нет персонажа {req.persona_id}")
        access.require(request, req.persona_id)
    ratelimit.check(request, "shield", settings.rate_shield_per_minute)
    try:
        result = shield.check(req.text, req.image_base64)
    except shield.OcrUnavailable as e:
        raise HTTPException(503, str(e))
    except ValueError as e:
        if str(e) == "too_large":
            raise HTTPException(413, "Картинка больше 5 МБ или 25 млн пикселей") from None
        raise HTTPException(422, "Это не картинка: пришлите скриншот в PNG, JPEG или WEBP") from None
    if req.persona_id is not None:
        metrics.log(bank.get(req.persona_id), "shield_checked", risk=result.risk)
    return result
