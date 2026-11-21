"""Персональные данные и контакты в тексте: маскирование перед LLM и проверка ответов LLM.

Сообщение вербовщика, которое подросток пересылает в Щит, почти всегда содержит номер карты, телефон или ссылку
на мессенджер. В LLM это уходить не должно (docs/security/claims.md, C15), а в ответе LLM, который увидит клиент
от имени банка, не должно быть чужих контактов и успокаивающих формулировок при найденной схеме (C14).

Маскирование заменяет найденное метками ([КАРТА], [ТЕЛЕФОН] …). Номера карт, ИНН и СНИЛС проверяются по контрольным
суммам, чтобы не трогать суммы, даты и прочие числа. Коды из СМС, CVC и PIN маскируются по слову рядом («код 4821»).

Те же правила — для журнала приложения: install_log_filter() маскирует каждую запись лога (свои логгеры, uvicorn,
библиотеки, текст исключений) до того, как её увидит обработчик (docs/security/claims.md, C50).
"""
import logging
import re

# ---------- Контрольные суммы ----------


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def luhn_ok(number: str) -> bool:
    digits = [int(d) for d in _digits(number)]
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def inn_ok(value: str) -> bool:
    d = [int(x) for x in _digits(value)]

    def check(weights: list[int], n: int) -> int:
        return sum(w * x for w, x in zip(weights, d[:n])) % 11 % 10

    if len(d) == 10:
        return check([2, 4, 10, 3, 5, 9, 4, 6, 8], 9) == d[9]
    if len(d) == 12:
        return (check([7, 2, 4, 10, 3, 5, 9, 4, 6, 8], 10) == d[10]
                and check([3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8], 11) == d[11])
    return False


def snils_ok(value: str) -> bool:
    d = [int(x) for x in _digits(value)]
    if len(d) != 11:
        return False
    s = sum(x * (9 - i) for i, x in enumerate(d[:9]))
    while s > 101:
        s %= 101
    control = 0 if s in (100, 101) else s
    return control == d[9] * 10 + d[10]


# ---------- Шаблоны ----------
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_URL = re.compile(r"(?:https?://|www\.)\S+|\b(?:t\.me|wa\.me|vk\.com|vk\.cc|clck\.ru|bit\.ly)/\S+", re.I)
_TRAILING = re.compile(r"[.,;:!?)»]+$")


def _mask_url(m: re.Match) -> str:
    tail = _TRAILING.search(m.group())
    return "[ССЫЛКА]" + (tail.group() if tail else "")
_HANDLE = re.compile(r"(?<![\w.])@[A-Za-z][\w]{3,31}\b")
_CARD = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
_ACCOUNT = re.compile(r"(?<!\d)\d{20}(?!\d)")
_SNILS = re.compile(r"(?<!\d)\d{3}[- ]?\d{3}[- ]?\d{3}[- ]?\d{2}(?!\d)")
_INN = re.compile(r"(?<!\d)(?:\d{12}|\d{10})(?!\d)")
_PHONE = re.compile(r"(?<![\d+])(?:\+7|8)[\s(-]*\d{3}[\s)-]*\d{3}[\s-]*\d{2}[\s-]*\d{2}(?!\d)")
# Серия и номер рядом со словом «паспорт»: «паспорт 4519 736281», «паспорт серия 45 19 номер 736281»
_PASSPORT = re.compile(r"(паспорт\w*\D{0,30}?)(\d{2}\s?\d{2}\D{0,12}?\d{6})(?!\d)", re.I)
# Коды: «код 4821», «код из смс: 4821», «CVC 123», «пин-код 1234» — маскируем цифры после слова
_CODE = re.compile(
    r"(?i)\b(код\w*(?:\s+из\s+(?:смс|sms|сообщения))?|cvc2?|cvv2?|пин(?:-?код)?|pin|пароль)(\W{0,3})(\d{3,8})(?!\d)"
)


def mask(text: str) -> str:
    """Заменяет персональные данные и контакты метками. Суммы, даты и обычные числа не трогает."""
    if not text:
        return text
    t = _EMAIL.sub("[EMAIL]", text)
    t = _URL.sub(_mask_url, t)
    t = _HANDLE.sub("[КОНТАКТ]", t)
    t = _ACCOUNT.sub("[СЧЁТ]", t)
    t = _CARD.sub(lambda m: "[КАРТА]" if luhn_ok(m.group()) else m.group(), t)
    t = _SNILS.sub(lambda m: "[СНИЛС]" if snils_ok(m.group()) else m.group(), t)
    t = _INN.sub(lambda m: "[ИНН]" if inn_ok(m.group()) else m.group(), t)
    t = _PHONE.sub("[ТЕЛЕФОН]", t)
    t = _PASSPORT.sub(lambda m: m.group(1) + "[ПАСПОРТ]", t)
    t = _CODE.sub(lambda m: f"{m.group(1)}{m.group(2)}[КОД]", t)
    return t


def contains_pii(text: str) -> bool:
    return bool(text) and mask(text) != text


# ---------- Проверка ответа LLM ----------
# Контакты, которые банк может назвать сам: служба поддержки ВТБ, экстренные службы
_ALLOWED_PHONES = {"1000", "88001002424", "112", "102"}

_REASSURING = re.compile(
    r"(это\s+)?(вполне\s+|совершенно\s+)?безопасн|можно\s+(смело\s+)?(перев|отправ|переслать)|"
    r"не\s+(является\s+)?мошенни|нет\s+(никакого\s+)?риска|вс[её]\s+в\s+порядке|не\s+о\s*ч\s*ем\s+беспокоиться|"
    r"переведите\s+деньги|перешлите\s+деньги",
    re.I,
)


def has_foreign_contacts(text: str) -> bool:
    """Есть ли в тексте контакты, которых банк сам не даёт: телефоны, ссылки, почта, ники, номера карт."""
    if _URL.search(text) or _EMAIL.search(text) or _HANDLE.search(text):
        return True
    for m in _PHONE.finditer(text):
        if _digits(m.group()) not in _ALLOWED_PHONES:
            return True
    return any(luhn_ok(m.group()) for m in _CARD.finditer(text))


def reassures(text: str) -> bool:
    """Успокаивает ли текст («это безопасно», «можно переводить») — недопустимо, если Щит нашёл схему."""
    return bool(_REASSURING.search(text))


MAX_LLM_TEXT = 700
MAX_LLM_ITEMS = 5
MAX_LLM_ITEM = 220


def llm_text_acceptable(parts: list[str], scheme_found: bool) -> bool:
    """Можно ли показать клиенту ответ LLM. Иначе — шаблон. Решение о риске LLM всё равно не принимает."""
    if not parts or len(parts) > MAX_LLM_ITEMS + 1:
        return False
    if len(parts[0]) > MAX_LLM_TEXT or any(len(p) > MAX_LLM_ITEM for p in parts[1:]):
        return False
    joined = "\n".join(parts)
    if has_foreign_contacts(joined):
        return False
    return not (scheme_found and reassures(joined))


# ---------- Журнал приложения ----------
class _MaskingFactory:
    """Обёртка над фабрикой записей лога: текст записи и исключения маскируются сразу при создании."""

    def __init__(self, base) -> None:
        self.base = base

    def __call__(self, *args, **kwargs) -> logging.LogRecord:
        record = self.base(*args, **kwargs)
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001 — кривой формат в чужом логе не должен ронять запрос
            return record
        masked = mask(message)
        if masked != message:
            record.msg, record.args = masked, None
        # Текст исключения и стек форматируются позже, в обработчике, — маскируем их заранее (Formatter берёт exc_text)
        if record.exc_info and record.exc_info[0] is not None and not record.exc_text:
            record.exc_text = mask(logging.Formatter().formatException(record.exc_info))
        if record.stack_info:
            record.stack_info = mask(record.stack_info)
        return record


def install_log_filter() -> None:
    factory = logging.getLogRecordFactory()
    if not isinstance(factory, _MaskingFactory):
        logging.setLogRecordFactory(_MaskingFactory(factory))
