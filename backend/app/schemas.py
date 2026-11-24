"""Pydantic-схемы. Это код-версия контрактов из docs/api.md — меняем вместе."""
import json
import re
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator

RiskLevel = Literal["high", "medium", "low"]

# Лимиты входных данных (docs/security/claims.md, C38, C52): длинный текст и огромные картинки — путь к отказу
# в обслуживании (распознавание скриншотов тяжёлое), а не к работе продукта.
MAX_ID = 32
MAX_NAME = 64
MAX_SHIELD_TEXT = 4000
# Длина строки base64 — с запасом: точный лимит картинки (5 МБ, 25 млн пикселей) проверяет Щит и отвечает 413,
# а запрос целиком ограничен 12 МБ (main.py)
MAX_SHIELD_IMAGE_B64 = 10_000_000
MAX_ASSISTANT_MESSAGE = 1000
MAX_ASSISTANT_HISTORY = 20
MAX_HISTORY_TEXT = 2000
# Идентификаторы — только латиница в нижнем регистре, цифры и «_»: путь к файлу контента из них не собрать
PersonaId = Annotated[str, Field(min_length=1, max_length=MAX_ID, pattern=r"^[a-z0-9_]+$")]
ContentId = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[a-z0-9_]+$")]
Name = Annotated[str, Field(min_length=1, max_length=MAX_NAME)]
# Сумма: положительная, конечная (без inf и NaN) и не больше 10 млн ₽ — для демо этого хватает с запасом
Amount = Annotated[float, Field(gt=0, le=10_000_000, allow_inf_nan=False)]


# ---------- Банк ----------
class Transaction(BaseModel):
    id: str
    ts: datetime
    amount: float
    direction: Literal["in", "out"]
    counterparty: str
    is_new_counterparty: bool
    channel: Literal["sbp", "card", "cash", "salary"] = "sbp"
    category: str | None = None
    frozen: bool = False
    flagged: bool = False  # зачисление показалось алгоритму подозрительным (этап 1)


class PersonaCard(BaseModel):
    """Публичная карточка героя для экрана выбора: без баланса и операций (C53)."""
    id: str
    name: str
    age: int
    segment: Literal["kids", "start", "pushkin"] = "start"
    description: str = ""


class SessionRequest(BaseModel):
    persona_id: PersonaId


class SessionResponse(BaseModel):
    persona_id: str
    expires_at: datetime


class Persona(BaseModel):
    id: str
    name: str
    age: int
    # kids — «Детский банк» (6–13), start — раздел «Старт» (14–22), pushkin — есть только «Пушкинская карта» ВТБ
    segment: Literal["kids", "start", "pushkin"] = "start"
    pushkin_balance: float | None = None  # остаток по «Пушкинской карте», если она есть
    self_employed: bool = False  # подтверждённый статус НПД — свой порог перехвата (ml/reports/self_employed.md)
    balance: float
    description: str = ""


class TransferRequest(BaseModel):
    persona_id: PersonaId
    to: Name  # контакт («Мама», «Саша (друг)») или номер телефона
    amount: Amount
    confirmed: bool = False  # «Это мои деньги» после перехвата — второе подтверждение

    @field_validator("to")
    @classmethod
    def _phone_must_be_real(cls, v: str) -> str:
        """Если получатель — номер (начинается с «+» или цифры), это мобильный номер России: 11 цифр, +7 или 8, затем 9.
        Иначе «+7 123» уходил как перевод."""
        s = v.strip()
        if s[:1] == "+" or s[:1].isdigit():
            digits = re.sub(r"\D", "", s)
            if not (len(digits) == 11 and digits[0] in "78" and digits[1] == "9"):
                raise ValueError("Проверьте номер: нужен мобильный номер из 11 цифр, например +7 912 345-67-89")
        return v


class TopUpRequest(BaseModel):
    persona_id: PersonaId
    sender: Name  # «Мама», «Папа» или «Неизвестный»
    amount: Amount


class PaymentRequest(BaseModel):
    persona_id: PersonaId
    merchant: Name
    category: Annotated[str, Field(min_length=1, max_length=MAX_NAME)]
    amount: Amount


class Profile(BaseModel):
    """Обычное поведение клиента — с ним алгоритм сравнивает каждую операцию."""
    avg_topup: float
    avg_spend: float
    known_senders: list[str]
    known_recipients: list[str]
    min_transit_minutes: int | None  # самый быстрый «пришло от незнакомца → ушло дальше»


class Risk(BaseModel):
    score: float
    level: RiskLevel
    reasons: list[str]


class Intercept(BaseModel):
    title: str
    text: str
    consequences: list[str]
    actions: list[Literal["cancel", "offered_job", "call_bank", "check_message", "continue"]]


class TransferResponse(BaseModel):
    status: Literal["ok", "intercepted"]
    risk: Risk
    intercept: Intercept | None = None
    balance: float


class OperationResponse(BaseModel):
    status: Literal["ok", "flagged", "rejected"]
    transaction: Transaction | None = None
    risk: Risk
    message: str = ""
    balance: float


class LiveRisk(BaseModel):
    persona_id: str
    score: float
    level: RiskLevel
    signals: list[str]
    profile: Profile | None = None
    # Был ли по клиенту стоп: перевод остановлен или деньги заморожены — панель показывает стоимость кейса (П5)
    case_stopped: bool = False


class HistoryItem(BaseModel):
    role: Literal["bot", "assistant", "user"]
    text: Annotated[str, Field(max_length=MAX_HISTORY_TEXT)]


class AssistantRequest(BaseModel):
    persona_id: PersonaId
    message: Annotated[str, Field(min_length=1, max_length=MAX_ASSISTANT_MESSAGE)]
    history: Annotated[list[HistoryItem], Field(max_length=MAX_ASSISTANT_HISTORY)] = []


class AssistantResponse(BaseModel):
    reply: str
    suggestions: list[str] = []
    action: str | None = None  # подсказка фронту: open_sos, open_shield, open_topup …
    source: Literal["rules", "llm"] = "rules"


# ---------- Демо ----------
class ChatMessage(BaseModel):
    sender: Literal["recruiter", "user", "system"]
    text: str


class BankEvent(BaseModel):
    type: Literal["incoming", "outgoing", "push"]
    amount: float | None = None
    counterparty: str | None = None
    is_new_counterparty: bool = True
    channel: Literal["sbp", "card", "cash", "salary"] = "sbp"
    category: str | None = None
    text: str | None = None


class DemoStep(BaseModel):
    id: str
    title: str
    hint: str = ""
    chat: list[ChatMessage] = []
    bank_events: list[BankEvent] = []
    expect: dict | None = None  # что жюри должно сделать на шаге, напр. {"action": "transfer", ...}
    popup: dict | None = None  # какое окно банка показать на шаге: incoming, request_transfer, threat, lesson, done …


class DemoState(BaseModel):
    scenario_id: str
    persona: Persona
    step_index: int
    steps_count: int
    step: DemoStep
    chat_history: list[ChatMessage]
    risk: LiveRisk
    completed: bool = False  # сценарий дошёл до финала хотя бы раз в этом проходе


class ScenarioInfo(BaseModel):
    id: str
    persona: str
    title: str
    steps_count: int


# ---------- Безопасный выход ----------
class ReturnFundsRequest(BaseModel):
    persona_id: PersonaId
    operation_id: Annotated[str, Field(min_length=1, max_length=32)]


class ReturnFundsResponse(BaseModel):
    claim_id: str
    frozen_amount: float
    status: Literal["frozen", "not_found"]


class EvidenceRequest(BaseModel):
    persona_id: PersonaId
    images_base64: Annotated[list[Annotated[str, Field(max_length=MAX_SHIELD_IMAGE_B64)]], Field(max_length=10)]


class ReportRequest(BaseModel):
    persona_id: PersonaId
    branch: Literal["A", "B", "C", "D"]


class ReportResponse(BaseModel):
    draft_text: str
    attachments: list[str]


class SosActionRequest(BaseModel):
    persona_id: PersonaId
    action: ContentId
    branch: Literal["A", "B", "C", "D"] | None = None  # для черновиков обращений


class PersonaRequest(BaseModel):
    persona_id: PersonaId


# ---------- Щит ----------
class ShieldRequest(BaseModel):
    text: Annotated[str, Field(max_length=MAX_SHIELD_TEXT)] | None = None
    image_base64: Annotated[str, Field(max_length=MAX_SHIELD_IMAGE_B64)] | None = None
    persona_id: PersonaId | None = None  # чей кабинет — только для метрик демо (событие shield_checked)


class ShieldResponse(BaseModel):
    risk: RiskLevel
    score: float
    scheme: Literal["drop_recruitment", "phishing", "relative_in_trouble", "prize", "other_fraud", "safe"]
    red_flags: list[str]
    explanation: str
    consequences: list[str]
    advice: list[str]
    source: Literal["classifier+llm", "classifier+template"]
    recognized_text: str | None = None  # что распознали на скриншоте


# ---------- Уроки / прогресс ----------
class EventRequest(BaseModel):
    persona_id: PersonaId
    type: ContentId
    payload: dict = {}

    @field_validator("payload")
    @classmethod
    def _small_payload(cls, v: dict) -> dict:
        if len(json.dumps(v, ensure_ascii=False, default=str)) > 2000:
            raise ValueError("payload больше 2000 символов")
        return v


class ProgressRequest(BaseModel):
    persona_id: PersonaId
    lesson_id: ContentId | None = None
    quest_id: ContentId | None = None
    action: ContentId | None = None  # правильное действие вне уроков, напр. "safe_exit"
    result: Annotated[str, Field(max_length=32)] = "done"


class AvatarRequest(BaseModel):
    """Выбор предметов аватара: категория → предмет. Только коды из content/avatar.json, без картинок и фото."""
    persona_id: PersonaId
    selected: Annotated[dict[ContentId, ContentId], Field(min_length=1, max_length=20)]


class AvatarState(BaseModel):
    categories: list[dict]  # каталог из content/avatar.json
    selected: dict[str, str]
    unlocked: list[str]


class ProgressResponse(BaseModel):
    xp: int
    level: int
    done: list[str] = []
    gained: int = 0


# ---------- Цели и копилка ----------
class Goal(BaseModel):
    id: str
    title: str
    target: float = Field(gt=0)
    saved: float = 0
    # Вид копилки: flex — снять можно в любой момент, term — вклад на срок (деньги лежат до конца срока).
    # Старые цели без вида считаются свободной копилкой со ставкой по умолчанию.
    kind: Literal["flex", "term"] = "flex"
    rate: float = 8.3  # % годовых — ставит сервер (services/deposits.py)
    term_months: int | None = None
    # Необязательно: снятие только с подтверждения родителя (как «вторая рука» в ВТБ Онлайн). В демо подтверждает кнопка.
    parent_confirm: bool = False
    pending_withdraw: float | None = None  # сумма, которую ждёт подтверждения родителя


class GoalCreate(BaseModel):
    persona_id: PersonaId
    title: str = Field(min_length=1, max_length=40)
    target: Amount
    kind: Literal["flex", "term"] = "flex"
    term_months: int | None = None  # только для вклада на срок: 3, 6 или 12
    parent_confirm: bool = False


class GoalDeposit(BaseModel):
    persona_id: PersonaId
    amount: Amount


class GoalResponse(BaseModel):
    goal: Goal
    balance: float
    message: str


# ---------- Мост «Детский банк» → «Старт» и «Пушкинская карта» ----------
class BridgeRequest(BaseModel):
    persona_id: PersonaId
    parent_consent: bool


class BridgeResponse(BaseModel):
    persona: Persona
    carried_goals: list[Goal]
    carried_xp: int
    carried_stories: int
    message: str


class PushkinActivateResponse(BaseModel):
    persona: Persona
    offers: list[str]
    message: str
