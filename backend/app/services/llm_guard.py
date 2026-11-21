"""Проверка ответа LLM перед показом клиенту (docs/security/claims.md, C14 и C51). LLM только объясняет;
всё, что она могла выдумать, отбрасывается — клиент видит шаблон (Щит) или ответ по правилам (ассистент).

Базовая проверка — services/pii.py (llm_text_acceptable, C14): длина (объяснение до 700 символов, пункт до 220,
не больше 5 пунктов), чужие контакты (телефоны, кроме номеров банка и экстренных служб, ссылки, ники, почта, карты)
и успокаивание при найденной схеме. Здесь сверху (C51):
- число из двух и более цифр, которого не было во входных данных LLM (суммы, сроки, проценты, номера статей);
  номера банка и экстренных служб (1000, 8 800 100-24-24, 112, 102) разрешены;
- ссылка на закон («статья», «ст.», «УК», «КоАП», «ФЗ»), когда во входных данных законов не было;
- паспорт, СНИЛС, ИНН, счёт и коды из СМС в ответе;
- больше успокаивающих формулировок: «признаков мошенничества нет», «нет мошенничества», «обычная подработка».
"""
import re

from app.services import pii

LAW = re.compile(r"(?i)(?<!\w)(стать[яиеюй]\w*|ст\.\s*\d|ук\s*рф|\bук\b|коап|\d+-фз|\bфз\b|федеральн\w+\s+закон\w*|кодекс\w*)")
NUMBER = re.compile(r"\d+(?:[  ]\d{3})*(?:[.,]\d+)?")
SHORT_SERVICE_NUMBERS = re.compile(r"(?<!\d)(1000|112|102)(?!\d)")
REASSURE = re.compile(
    r"(?i)("
    r"(это|сообщение|предложение|перевод|вс[её])\s+(выглядит\s+|кажется\s+)?(безопасн|нормальн|честн|легальн|законн)"
    r"|не\s+(является|похоже\s+на|выглядит\s+как|похож\w*\s+на)\s+(мошенн|схем|вербовк|обман)"
    r"|можно\s+(смело\s+|спокойно\s+|без\s+опаски\s+)?(соглаш|перевод|переслать|пересыл|отправ|отвеч|принять|принима)"
    r"|(нет|никаких)\s+(никаких\s+)?(признаков|угроз|опасност|риска)"
    r"|признак\w*(\s+\w+){0,2}\s+нет"
    r"|(мошенн|обман|угроз|опасн|схем|вербовк)\w*\s+(здесь\s+|тут\s+)?нет"
    r"|нет\s+(\w+\s+)?(мошенн|обман|схем|вербовк|угроз)"
    r"|(обычн|нормальн|честн|легальн|настоящ)\w*\s+(подработк|работ|предложени|ваканси|перевод)"
    r"|не\s+о\s+чем\s+(беспокоиться|волноваться)|ничего\s+(страшного|опасного)"
    r"|(риск|опасност)\w*\s+(нет|низк|минимальн)"
    r")"
)


def _without_service_numbers(text: str) -> str:
    """Убрать номера, которые банк называет сам: они не «выдуманы» и не ПДн."""
    text = pii._PHONE.sub(lambda m: "" if pii._digits(m.group()) in pii._ALLOWED_PHONES else m.group(), text)
    return SHORT_SERVICE_NUMBERS.sub("", text)


def _numbers(text: str) -> set[str]:
    """Числа из двух и более цифр без пробелов-разделителей: «27 000» и «27000» — одно число."""
    found = set()
    for raw in NUMBER.findall(text):
        digits = re.sub(r"[  ]", "", raw).replace(",", ".")
        if len(re.sub(r"\D", "", digits)) >= 2:
            found.add(digits.rstrip("0").rstrip(".") if "." in digits else digits)
    return found


def problems(parts: list[str], context: str, verdict: str | None = None) -> list[str]:
    """Почему ответ LLM нельзя показывать. Пустой список — можно.

    parts — поля ответа (объяснение или реплика, затем советы или подсказки); context — что LLM получила на вход;
    verdict — вердикт классификатора Щита или признак риска у ассистента; None или "safe" — успокаивание не проверяем."""
    issues = []
    scheme_found = bool(verdict) and verdict != "safe"
    if not pii.llm_text_acceptable(parts, scheme_found=scheme_found):
        issues.append("длина, чужой контакт или успокаивание (C14)")
    allowed_numbers = _numbers(context)
    law_allowed = LAW.search(context) is not None
    for text in parts:
        clean = _without_service_numbers(text)
        if pii.contains_pii(clean):
            issues.append("персональные данные")
        if not law_allowed and LAW.search(text):
            issues.append("ссылка на закон, которой не было во входных данных")
        invented = _numbers(clean) - allowed_numbers
        if invented:
            issues.append(f"числа не из входных данных: {', '.join(sorted(invented))[:60]}")
        if scheme_found and REASSURE.search(text):
            issues.append("противоречит вердикту классификатора")
    return issues


def acceptable(parts: list[str], context: str, verdict: str | None = None) -> bool:
    return not problems(parts, context, verdict)
