import base64
import binascii

from fastapi import APIRouter, HTTPException

from app import content
from app.schemas import ShieldRequest, ShieldResponse
from app.services import metrics, shield
from app.services.bank import bank

router = APIRouter(prefix="/api/shield", tags=["shield"])


# Сигнатуры форматов картинок: проверяем содержимое, а не расширение или подпись data:-URL
_IMAGE_SIGNATURES = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")


def _is_image(image_base64: str) -> bool:
    try:
        raw = base64.b64decode(image_base64.split(",", 1)[-1], validate=True)
    except (binascii.Error, ValueError):
        return False
    is_webp = raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
    return raw.startswith(_IMAGE_SIGNATURES) or is_webp


@router.post("/check", response_model=ShieldResponse)
def check(req: ShieldRequest):
    if not req.text and not req.image_base64:
        raise HTTPException(422, "Нужен text или image_base64")
    if req.image_base64 and not _is_image(req.image_base64):
        raise HTTPException(422, "Это не картинка: пришлите скриншот в PNG, JPEG или WEBP")
    try:
        result = shield.check(req.text, req.image_base64)
    except shield.OcrUnavailable as e:
        raise HTTPException(503, str(e))
    except ValueError:
        raise HTTPException(422, "Не удалось прочитать картинку")
    if req.persona_id in content.personas():
        metrics.log(bank.get(req.persona_id), "shield_checked", risk=result.risk)
    return result
