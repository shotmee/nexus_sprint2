"""Персональные данные и контакты в тексте: маскирование перед LLM и проверка ответов LLM.

Сообщение вербовщика, которое подросток пересылает в Щит, почти всегда содержит номер карты, телефон или ссылку
на мессенджер. В LLM это уходить не должно (docs/security/claims.md, C15), а в ответе LLM, который увидит клиент
от имени банка, не должно быть чужих контактов и успокаивающих формулировок при найденной схеме (C14).

Маскирование заменяет найденное метками ([КАРТА], [ТЕЛЕФОН] …). Номера карт, ИНН и СНИЛС проверяются по контрольным
суммам, чтобы не трогать суммы, даты и прочие числа.
"""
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
    return t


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
