"""Каналы роста «Старта»: цели и копилка, мост из «Детского банка» в 14 лет, витрина для «Пушкинской карты».

В демо всё живёт в памяти фейкового банка. В реальном ВТБ: копилка — накопительный счёт 14–25,
мост — API «Детского банка» + согласие родителя в его приложении, «Пушкинская карта» — витрина в ВТБ Онлайн.
"""
import uuid

from fastapi import APIRouter, HTTPException, Request

from app import content
from app.api.params import PathId
from app.api.learning import ACTION_XP
from app.schemas import (
    BridgeRequest,
    BridgeResponse,
    Goal,
    GoalCreate,
    GoalDeposit,
    GoalResponse,
    PushkinActivateResponse,
)
from app.security import access
from app.services import deposits
from app.services.bank import bank
from app.services.demo import engine

router = APIRouter(prefix="/api", tags=["channels"])

# Офферы витрины. «Молодёжь Плюс» (Яндекс Плюс, −50% на связь ВТБ Мобайл) — условия ВТБ с FINOPOLIS 2025
PUSHKIN_OFFERS = [
    "Карта «Старт» бесплатно: обслуживание и переводы без комиссии",
    "Яндекс Плюс — бесплатно в «Молодёжь Плюс»",
    "−50% на мобильную связь ВТБ Мобайл",
    "Копилка на накопительном счёте для 14–25 лет",
    "Защита от вербовки в дропы и «Безопасный выход»",
]


def _check(persona_id: str, request: Request) -> None:
    """Есть такой герой и запрос пришёл с его сессией (C30)."""
    if persona_id not in content.personas():
        raise HTTPException(404, f"Нет персонажа {persona_id}")
    access.require(request, persona_id)


def _award(account, action: str) -> int:
    """XP один раз за действие — как в /api/progress."""
    key = f"action:{action}"
    if key in account.done:
        return 0
    account.done.add(key)
    account.xp += ACTION_XP.get(action, 0)
    return ACTION_XP.get(action, 0)


def _rub(x: float) -> str:
    return f"{x:,.0f} ₽".replace(",", " ")


# ---------- Цели и копилка ----------
@router.get("/goals/{persona_id}", response_model=list[Goal])
def goals(persona_id: PathId, request: Request):
    _check(persona_id, request)
    return bank.get(persona_id).goals


@router.post("/goals", response_model=Goal)
def create_goal(req: GoalCreate, request: Request):
    _check(req.persona_id, request)
    try:
        rate = deposits.rate_for(req.kind, req.term_months)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    goal = Goal(
        id=uuid.uuid4().hex[:6], title=req.title, target=req.target,
        kind=req.kind, rate=rate, term_months=req.term_months if req.kind == "term" else None,
        parent_confirm=req.parent_confirm,
    )
    bank.get(req.persona_id).goals.append(goal)
    return goal


@router.get("/goals-products", response_model=dict)
def goal_products():
    """Виды копилки и ставки — для окна «Новая цель». Не персональные данные."""
    return deposits.products()


@router.post("/goals/{goal_id}/deposit", response_model=GoalResponse)
def deposit(goal_id: PathId, req: GoalDeposit, request: Request):
    _check(req.persona_id, request)
    account = bank.get(req.persona_id)
    goal = next((g for g in account.goals if g.id == goal_id), None)
    if not goal:
        raise HTTPException(404, "Нет такой цели")
    if req.amount > bank.available(req.persona_id):
        raise HTTPException(422, "Недостаточно средств")
    account.persona.balance -= req.amount
    goal.saved += req.amount
    gained = _award(account, "first_goal_deposit")
    left = max(goal.target - goal.saved, 0)
    msg = f"В копилке «{goal.title}» {_rub(goal.saved)}"
    msg += " — цель достигнута!" if left == 0 else f", осталось {_rub(left)}"
    if gained:
        msg += f" · +{gained} XP"
    engine.publish_for_persona(req.persona_id)
    return GoalResponse(goal=goal, balance=account.balance, message=msg)


@router.post("/goals/{goal_id}/withdraw", response_model=GoalResponse)
def withdraw(goal_id: PathId, req: GoalDeposit, request: Request):
    """Снять деньги с копилки на карту. Со вклада на срок до конца срока снять нельзя."""
    _check(req.persona_id, request)
    account = bank.get(req.persona_id)
    goal = next((g for g in account.goals if g.id == goal_id), None)
    if not goal:
        raise HTTPException(404, "Нет такой цели")
    if goal.kind == "term":
        raise HTTPException(409, f"Деньги лежат на вкладе {goal.term_months} мес. и вернутся на карту в конце срока")
    if req.amount > goal.saved:
        raise HTTPException(422, "В копилке меньше денег")
    if goal.parent_confirm:
        # Снятие ждёт подтверждения родителя: деньги пока на месте
        goal.pending_withdraw = req.amount
        return GoalResponse(goal=goal, balance=account.balance, message=f"Запрос на снятие {_rub(req.amount)} отправлен родителю — деньги вернутся на карту после подтверждения")
    goal.saved -= req.amount
    account.persona.balance += req.amount
    engine.publish_for_persona(req.persona_id)
    return GoalResponse(goal=goal, balance=account.balance, message=f"Со счёта копилки «{goal.title}» снято {_rub(req.amount)}")


@router.post("/goals/{goal_id}/confirm-withdraw", response_model=GoalResponse)
def confirm_withdraw(goal_id: PathId, req: GoalDeposit, request: Request):
    """Родитель подтвердил снятие (в демо — кнопка). Сумму берём из запроса, который ждёт подтверждения, а не из тела."""
    _check(req.persona_id, request)
    account = bank.get(req.persona_id)
    goal = next((g for g in account.goals if g.id == goal_id), None)
    if not goal:
        raise HTTPException(404, "Нет такой цели")
    if goal.pending_withdraw is None:
        raise HTTPException(409, "Нет запроса на снятие")
    amount = min(goal.pending_withdraw, goal.saved)
    goal.saved -= amount
    goal.pending_withdraw = None
    account.persona.balance += amount
    engine.publish_for_persona(req.persona_id)
    return GoalResponse(goal=goal, balance=account.balance, message=f"Родитель подтвердил: со счёта копилки «{goal.title}» снято {_rub(amount)}")


# ---------- Мост «Детский банк» → «Старт» ----------
@router.post("/bridge/migrate", response_model=BridgeResponse)
def bridge(req: BridgeRequest, request: Request):
    """Ребёнку исполнилось 14: детский кабинет становится разделом «Старт» в одно касание.
    Цели, копилка, XP и пройденные истории сохраняются. Счёт 14–17 — только с согласия родителя (с 01.08.2025)."""
    _check(req.persona_id, request)
    account = bank.get(req.persona_id)
    if account.persona.segment != "kids":
        raise HTTPException(409, "Аккаунт уже в «Старте»")
    if not req.parent_consent:
        raise HTTPException(403, "Нужно согласие родителя: запрос приходит в его ВТБ Онлайн")
    account.persona.segment = "start"
    account.persona.age = max(account.persona.age, 14)
    _award(account, "bridge")
    stories = sum(1 for k in account.done if k.startswith("lesson:"))
    engine.publish_for_persona(req.persona_id)
    return BridgeResponse(
        persona=account.persona,
        carried_goals=account.goals,
        carried_xp=account.xp,
        carried_stories=stories,
        message="Добро пожаловать в «Старт»! Цели, копилка и опыт сохранены, карта теперь оформлена на вас.",
    )


# ---------- «Пушкинская карта» → «Старт» ----------
@router.get("/pushkin/offers", response_model=list[str])
def pushkin_offers():
    return PUSHKIN_OFFERS


@router.post("/pushkin/{persona_id}/activate", response_model=PushkinActivateResponse)
def pushkin_activate(persona_id: PathId, request: Request):
    """Держатель «Пушкинской карты» ВТБ открывает карту «Старт» прямо из витрины."""
    _check(persona_id, request)
    account = bank.get(persona_id)
    if account.persona.segment != "pushkin":
        raise HTTPException(409, "Карта «Старт» уже оформлена")
    account.persona.segment = "start"
    _award(account, "pushkin_start")
    engine.publish_for_persona(persona_id)
    return PushkinActivateResponse(
        persona=account.persona,
        offers=PUSHKIN_OFFERS,
        message="Карта «Старт» оформлена. «Пушкинская карта» остаётся в приложении рядом.",
    )
