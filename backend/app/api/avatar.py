"""Аватар героя (внутренний план команды, 1.8): рисованный, без фото и распознавания лица.

Храним только коды выбранных предметов у своего героя (C30, C66). Часть предметов открывается за уроки, квест, действия и уровни —
проверяем на сервере, чтобы закрытый предмет нельзя было надеть запросом в обход интерфейса.
"""
from fastapi import APIRouter, HTTPException, Request

from app import content
from app.api.params import PathId
from app.schemas import AvatarRequest, AvatarState
from app.security import access
from app.services.bank import bank

router = APIRouter(prefix="/api", tags=["avatar"])


def _check(persona_id: str, request: Request) -> None:
    if persona_id not in content.personas():
        raise HTTPException(404, f"Нет персонажа {persona_id}")
    access.require(request, persona_id)


def _is_open(item: dict, xp: int, done: set[str]) -> bool:
    for cond in item.get("unlock", []):
        if cond.startswith("xp:"):
            if xp < int(cond[3:]):
                return False
        elif cond not in done:
            return False
    return True


def _pick(cat: dict, gender: str | None, unlocked: set[str], wanted: str | None) -> str:
    """Предмет категории для этого пола: сохранённый, если он подходит и открыт, иначе первый открытый."""
    fits = [i for i in cat["items"] if i.get("gender") in (None, gender)]
    if wanted and any(i["id"] == wanted for i in fits) and wanted in unlocked:
        return wanted
    return next((i["id"] for i in fits if i["id"] in unlocked), fits[0]["id"])


def _state(account) -> AvatarState:
    categories = content.avatar()["categories"]
    unlocked = [i["id"] for c in categories for i in c["items"] if _is_open(i, account.xp, account.done)]
    opened = set(unlocked)
    # Пол — первая категория: от него зависят причёска и одежда. Сохранённый выбор берём, только пока предмет есть
    # в этой категории каталога, подходит полу и открыт (каталог мог измениться, пол — смениться)
    selected: dict[str, str] = {}
    for cat in categories:
        selected[cat["id"]] = _pick(cat, selected.get("gender"), opened, account.avatar.get(cat["id"]))
    return AvatarState(categories=categories, selected=selected, unlocked=unlocked)


@router.get("/avatar/{persona_id}", response_model=AvatarState)
def get_avatar(persona_id: PathId, request: Request):
    _check(persona_id, request)
    return _state(bank.get(persona_id))


@router.put("/avatar", response_model=AvatarState)
def save_avatar(req: AvatarRequest, request: Request):
    _check(req.persona_id, request)
    account = bank.get(req.persona_id)
    items = {c["id"]: {i["id"]: i for i in c["items"]} for c in content.avatar()["categories"]}
    for cat, item_id in req.selected.items():
        item = items.get(cat, {}).get(item_id)
        if item is None:
            raise HTTPException(400, "Такого предмета нет в каталоге")
        if not _is_open(item, account.xp, account.done):
            raise HTTPException(403, "Этот предмет ещё не открыт: он откроется за урок, квест или уровень")
    # Причёска и одежда — для выбранного пола: новый пол из запроса, иначе нынешний
    gender = req.selected.get("gender") or _state(account).selected.get("gender")
    for cat, item_id in req.selected.items():
        if items[cat][item_id].get("gender") not in (None, gender):
            raise HTTPException(400, "Этот предмет для другого варианта аватара")
    account.avatar = {**account.avatar, **req.selected}
    return _state(account)
