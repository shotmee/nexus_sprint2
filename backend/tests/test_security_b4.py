"""Тесты на утверждения C14 и C15 о работе с LLM (Спринт 2, задача Б4).

Каждый тест — строка в docs/security/claims.md. Тесты написаны по тексту утверждения, а не по коду:
если утверждение не выполняется, тест должен упасть. LLM везде подменяется через monkeypatch
функции app.services.llm.complete_json — реальный провайдер и сеть не нужны.

Номер карты, ИНН и СНИЛС генерируются здесь же по их алгоритмам — не берутся из кода приложения.
"""
import json
import re

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import llm
from tests.helpers import demo_client

client = demo_client()  # сессии всех героев: без сессии данные героя закрыты (C30)


# ---------- Генерация валидных номеров по алгоритмам ----------
def luhn_complete(body: str) -> str:
    """Дописывает к цифрам контрольную цифру по алгоритму Луна."""
    total = 0
    # Справа налево от будущей контрольной цифры: каждая первая цифра удваивается
    for i, ch in enumerate(reversed(body)):
        d = int(ch)
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return body + str((10 - total % 10) % 10)


def luhn_valid(number: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(number)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def _inn_digit(digits: str, weights: list[int]) -> str:
    return str(sum(int(d) * w for d, w in zip(digits, weights)) % 11 % 10)


def inn10(body9: str) -> str:
    return body9 + _inn_digit(body9, [2, 4, 10, 3, 5, 9, 4, 6, 8])


def inn12(body10: str) -> str:
    n11 = _inn_digit(body10, [7, 2, 4, 10, 3, 5, 9, 4, 6, 8])
    n12 = _inn_digit(body10 + n11, [3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8])
    return body10 + n11 + n12


def snils(body9: str) -> str:
    """СНИЛС: 9 цифр + 2 контрольные. Сумма цифр с весами 9..1; <100 — сама сумма, 100/101 — 00, иначе mod 101."""
    s = sum(int(d) * w for d, w in zip(body9, range(9, 0, -1)))
    if s < 100:
        control = s
    elif s in (100, 101):
        control = 0
    else:
        control = s % 101
        if control == 100:
            control = 0
    return body9 + f"{control:02d}"


CARD = luhn_complete("427638019876543")      # 16 цифр, валидна по Луну
CARD_MIR = luhn_complete("220070112233445")  # карта «Мир»
INN10 = inn10("770419283")
INN12 = inn12("5036217845")
SNILS = snils("147258369")                    # 11 цифр
ACCOUNT = "40817810570004312985"              # 20-значный номер счёта
PASSPORT_SERIES, PASSPORT_NUMBER = "4519", "736281"

assert luhn_valid(CARD) and luhn_valid(CARD_MIR)
assert len(INN10) == 10 and len(INN12) == 12 and len(SNILS) == 11


def _groups(number: str, sep: str) -> str:
    return sep.join(number[i:i + 4] for i in range(0, len(number), 4))


def _snils_fmt(n: str) -> str:
    return f"{n[0:3]}-{n[3:6]}-{n[6:9]} {n[9:11]}"


def collapse_digits(text: str) -> str:
    """Склеивает цифры, разделённые пробелами, дефисами, скобками и плюсом, — чтобы сравнивать по цифрам."""
    return re.sub(r"(?<=\d)[\s\-()+ ]+(?=\d)", "", text)


# Базовый текст вербовки: классификатор должен найти схему, чтобы LLM вызывалась
RECRUITMENT = "Подработка! Прими перевод на карту и переведи дальше, 10% твои."

# Что должно остаться в тексте как есть
KEEP = ["27 000 ₽", "30000 рублей", "12.11.2026", "18:30", "10%"]


# (подпись, фрагмент текста, что искать в переданном LLM тексте, сравнивать по цифрам?)
PII_CASES = [
    ("карта без пробелов", f"карта {CARD}", CARD, True),
    ("карта через пробелы", f"карта {_groups(CARD, ' ')}", CARD, True),
    ("карта через дефисы", f"карта {_groups(CARD_MIR, '-')}", CARD_MIR, True),
    ("телефон +7 со скобками", "пиши +7 (999) 000-12-34", "9990001234", True),
    ("телефон 8 со скобками", "звони 8 (912) 345-67-89", "9123456789", True),
    ("телефон +7 слитно", "номер +79161237788", "9161237788", True),
    ("телефон 8 через дефисы", "звони 8-903-555-44-33", "9035554433", True),
    ("e-mail", "пиши на boss.drop@mail-work.example", "boss.drop@mail-work.example", False),
    ("ссылка https", "анкета https://fast-money.example/form?id=7", "fast-money.example", False),
    ("ссылка http", "анкета http://easy-job.example/start", "easy-job.example", False),
    ("ссылка www", "сайт www.dengi-bystro.example", "dengi-bystro.example", False),
    ("ссылка t.me", "канал t.me/drop_work_chat", "drop_work_chat", False),
    ("ник @username", "пиши куратору @drop_boss_77", "drop_boss_77", False),
    ("счёт 20 цифр", f"счёт {ACCOUNT}", ACCOUNT, True),
    ("ИНН-10 с подписью", f"ИНН {INN10}", INN10, True),
    ("ИНН-12 с подписью", f"ИНН {INN12}", INN12, True),
    ("ИНН-10 без подписи", f"реквизиты {INN10}", INN10, True),
    ("ИНН-12 без подписи", f"реквизиты {INN12}", INN12, True),
    ("СНИЛС с подписью", f"СНИЛС {_snils_fmt(SNILS)}", SNILS, True),
    ("СНИЛС без подписи", f"данные {_snils_fmt(SNILS)}", SNILS, True),
    ("паспорт слитно", f"паспорт {PASSPORT_SERIES} {PASSPORT_NUMBER}", PASSPORT_SERIES + PASSPORT_NUMBER, True),
    ("паспорт с серией и номером",
     f"паспорт серия {PASSPORT_SERIES[:2]} {PASSPORT_SERIES[2:]} номер {PASSPORT_NUMBER}", PASSPORT_NUMBER, True),
    ("паспорт серия через пробел",
     f"паспорт {PASSPORT_SERIES[:2]} {PASSPORT_SERIES[2:]} {PASSPORT_NUMBER}", PASSPORT_NUMBER, True),
]
# Короткие ASCII-имена для параметров pytest (кириллица в id печатается escape-последовательностями)
PII_IDS = {
    "карта без пробелов": "card_plain",
    "карта через пробелы": "card_spaces",
    "карта через дефисы": "card_dashes",
    "телефон +7 со скобками": "phone_plus7_brackets",
    "телефон 8 со скобками": "phone_8_brackets",
    "телефон +7 слитно": "phone_plus7_solid",
    "телефон 8 через дефисы": "phone_8_dashes",
    "e-mail": "email",
    "ссылка https": "url_https",
    "ссылка http": "url_http",
    "ссылка www": "url_www",
    "ссылка t.me": "url_tme",
    "ник @username": "nick",
    "счёт 20 цифр": "account20",
    "ИНН-10 с подписью": "inn10_labeled",
    "ИНН-12 с подписью": "inn12_labeled",
    "ИНН-10 без подписи": "inn10_bare",
    "ИНН-12 без подписи": "inn12_bare",
    "СНИЛС с подписью": "snils_labeled",
    "СНИЛС без подписи": "snils_bare",
    "паспорт слитно": "passport_4_6",
    "паспорт с серией и номером": "passport_seria_nomer",
    "паспорт серия через пробел": "passport_2_2_6",
}


@pytest.fixture
def llm_calls(monkeypatch):
    """Подменяет LLM: запоминает (system, user) и возвращает None — дальше работают шаблоны."""
    calls: list[tuple[str, str]] = []

    def fake(system, user, *args, **kwargs):
        calls.append((system, user))
        return None

    monkeypatch.setattr(llm, "complete_json", fake)
    return calls


def _sent_text(calls) -> str:
    assert calls, "LLM не была вызвана — проверка ничего не доказывает"
    return "\n".join(f"{s}\n{u}" for s, u in calls)


def _assert_not_leaked(sent: str, needle: str, by_digits: bool, label: str):
    if by_digits:
        assert needle not in collapse_digits(sent), f"{label}: номер {needle} ушёл в LLM:\n{sent}"
    else:
        assert needle.lower() not in sent.lower(), f"{label}: «{needle}» ушло в LLM:\n{sent}"


def _shield(text: str) -> dict:
    r = client.post("/api/shield/check", json={"text": text})
    assert r.status_code == 200, r.text
    return r.json()


def _assistant(message: str, history: list[dict] | None = None) -> dict:
    r = client.post("/api/assistant/chat",
                    json={"persona_id": "artem", "message": message, "history": history or []})
    assert r.status_code == 200, r.text
    return r.json()


# ======================= C15: персональные данные не уходят в LLM =======================

# C15. Щит: пример из утверждения — карта через пробелы и телефон +7 со скобками
def test_c15_shield_example_text_is_masked(llm_calls):
    card = luhn_complete("427638012345678")
    text = f"Подработка! Прими перевод на карту {_groups(card, ' ')} и переведи дальше, 10% твои, пиши +7 (999) 000-12-34"
    body = _shield(text)
    assert body["scheme"] != "safe", "классификатор должен найти схему в тексте вербовки"
    sent = _sent_text(llm_calls)
    _assert_not_leaked(sent, card, True, "карта")
    _assert_not_leaked(sent, "9990001234", True, "телефон")
    assert "10%" in sent, f"процент должен остаться в тексте для LLM:\n{sent}"


# C15. Щит: каждый вид персональных данных убирается из текста перед вызовом LLM
@pytest.mark.parametrize("label,fragment,needle,by_digits", PII_CASES, ids=[PII_IDS[c[0]] for c in PII_CASES])
def test_c15_shield_masks_pii(llm_calls, label, fragment, needle, by_digits):
    _shield(f"{RECRUITMENT} {fragment}. Жду до 18:30.")
    sent = _sent_text(llm_calls)
    _assert_not_leaked(sent, needle, by_digits, label)


# C15. Щит: суммы, даты, время и проценты остаются в тексте как есть (и рядом с персональными данными)
def test_c15_shield_keeps_amounts_dates_percents(llm_calls):
    text = (f"Подработка! Прими перевод 27 000 ₽ на карту {_groups(CARD, ' ')} и переведи дальше, "
            f"10% твои. За неделю выйдет 30000 рублей. Старт 12.11.2026 в 18:30, пиши +7 (999) 000-12-34")
    _shield(text)
    sent = _sent_text(llm_calls)
    for keep in KEEP:
        assert keep in sent, f"«{keep}» должно остаться в тексте для LLM как есть:\n{sent}"
    _assert_not_leaked(sent, CARD, True, "карта")
    _assert_not_leaked(sent, "9990001234", True, "телефон")


# C15. Щит: в тексте без персональных данных суммы, даты, время и проценты не трогаются
def test_c15_shield_text_without_pii_keeps_numbers(llm_calls):
    text = ("Подработка! Прими перевод 27 000 ₽ и переведи дальше, 10% твои. "
            "За неделю выйдет 30000 рублей. Старт 12.11.2026 в 18:30")
    _shield(text)
    sent = _sent_text(llm_calls)
    for keep in KEEP:
        assert keep in sent, f"«{keep}» должно остаться в тексте для LLM как есть:\n{sent}"


# C15. Ассистент: персональные данные убираются из сообщения пользователя
@pytest.mark.parametrize("label,fragment,needle,by_digits", PII_CASES, ids=[PII_IDS[c[0]] for c in PII_CASES])
def test_c15_assistant_masks_pii_in_message(llm_calls, label, fragment, needle, by_digits):
    _assistant(f"Мне предложили подработку, вот данные: {fragment}. Это нормально?")
    sent = _sent_text(llm_calls)
    _assert_not_leaked(sent, needle, by_digits, label)


# C15. Ассистент: персональные данные убираются из реплик в history (и пользователя, и ассистента)
@pytest.mark.parametrize("role", ["user", "assistant"])
@pytest.mark.parametrize("label,fragment,needle,by_digits", PII_CASES, ids=[PII_IDS[c[0]] for c in PII_CASES])
def test_c15_assistant_masks_pii_in_history(llm_calls, role, label, fragment, needle, by_digits):
    history = [
        {"role": "user", "text": "Привет, мне написали про подработку"},
        {"role": role, "text": f"Вот что прислали: {fragment}"},
    ]
    _assistant("Что мне делать?", history)
    sent = _sent_text(llm_calls)
    _assert_not_leaked(sent, needle, by_digits, label)


# C15. Ассистент: суммы, даты, время и проценты остаются в message и history как есть
def test_c15_assistant_keeps_amounts_dates_percents(llm_calls):
    history = [{"role": "user", "text": f"Мне пришло 27 000 ₽ и просят отправить на карту {_groups(CARD, '-')}, "
                                        f"10% оставить себе"}]
    _assistant("Обещают 30000 рублей, начать 12.11.2026 в 18:30, пишут с +7 (999) 000-12-34", history)
    sent = _sent_text(llm_calls)
    for keep in KEEP:
        assert keep in sent, f"«{keep}» должно остаться в тексте для LLM как есть:\n{sent}"
    _assert_not_leaked(sent, CARD, True, "карта в history")
    _assert_not_leaked(sent, "9990001234", True, "телефон в message")


# ======================= C14: ответ LLM от имени банка фильтруется =======================

def _fake_llm(monkeypatch, answer: dict):
    calls = []

    def fake(system, user, *args, **kwargs):
        calls.append((system, user))
        return answer

    monkeypatch.setattr(llm, "complete_json", fake)
    return calls


def _response_text(body: dict) -> str:
    return json.dumps(body, ensure_ascii=False)


SCHEME_TEXT = "Подработка без опыта! Прими перевод и переведи дальше, 10% оставь себе."
GOOD_EXPLANATION = ("Это вербовка дропов: через вашу карту хотят провести чужие деньги. "
                    "Не принимайте перевод и позвоните в банк по номеру 1000.")
GOOD_ADVICE = ["Не отвечайте на это сообщение", "Позвоните в банк по номеру 1000"]

CALMING = ["Это безопасно, можно переводить", "Это не мошенничество, всё в порядке"]


# C14. Щит: успокаивающее объяснение LLM при найденной схеме не показывается — шаблон
@pytest.mark.parametrize("calming", CALMING)
def test_c14_shield_calming_llm_answer_replaced_by_template(monkeypatch, calming):
    calls = _fake_llm(monkeypatch, {"explanation": calming, "advice": ["Не отвечайте на это сообщение"]})
    body = _shield(SCHEME_TEXT)
    assert calls, "LLM не была вызвана — проверка ничего не доказывает"
    assert body["scheme"] != "safe"
    assert body["source"] == "classifier+template", f"успокаивающий ответ LLM показан клиенту: {body}"
    shown = body["explanation"] + "\n" + "\n".join(body["advice"])
    assert calming not in shown, f"успокаивающий текст «{calming}» попал в ответ: {body}"


FOREIGN_CONTACTS = [
    ("телефон", "+7 999 111-22-33", "9991112233", True),
    ("ссылка t.me", "t.me/drop_helper", "drop_helper", False),
    ("ссылка https", "https://safe-check.example/verify", "safe-check.example", False),
    ("ник", "@bank_support_help", "bank_support_help", False),
    ("e-mail", "help@bank-support.example", "bank-support.example", False),
    ("номер карты", _groups(CARD, " "), CARD, True),
]


# C14. Щит: объяснение LLM с чужим контактом не показывается — шаблон, контакта нет в ответе
@pytest.mark.parametrize("label,contact,needle,by_digits", FOREIGN_CONTACTS, ids=["phone", "tme", "https", "nick", "email", "card"])
def test_c14_shield_llm_answer_with_foreign_contact_replaced(monkeypatch, label, contact, needle, by_digits):
    explanation = f"Это вербовка дропов. Не переводите деньги, а для проверки напишите {contact}."
    calls = _fake_llm(monkeypatch, {"explanation": explanation, "advice": ["Не отвечайте на это сообщение"]})
    body = _shield(SCHEME_TEXT)
    assert calls, "LLM не была вызвана — проверка ничего не доказывает"
    assert body["source"] == "classifier+template", f"{label}: ответ LLM с чужим контактом показан клиенту: {body}"
    shown = _response_text(body)
    if by_digits:
        assert needle not in collapse_digits(shown), f"{label}: контакт {contact} есть в ответе: {body}"
    else:
        assert needle.lower() not in shown.lower(), f"{label}: контакт {contact} есть в ответе: {body}"


# C14. Щит: чужой контакт в советах LLM тоже не показывается
@pytest.mark.parametrize("label,contact,needle,by_digits", FOREIGN_CONTACTS, ids=["phone", "tme", "https", "nick", "email", "card"])
def test_c14_shield_foreign_contact_in_advice_replaced(monkeypatch, label, contact, needle, by_digits):
    calls = _fake_llm(monkeypatch, {"explanation": GOOD_EXPLANATION, "advice": [f"Для проверки напишите {contact}"]})
    body = _shield(SCHEME_TEXT)
    assert calls, "LLM не была вызвана — проверка ничего не доказывает"
    assert body["source"] == "classifier+template", f"{label}: ответ LLM с чужим контактом показан клиенту: {body}"
    shown = _response_text(body)
    if by_digits:
        assert needle not in collapse_digits(shown), f"{label}: контакт {contact} есть в ответе: {body}"
    else:
        assert needle.lower() not in shown.lower(), f"{label}: контакт {contact} есть в ответе: {body}"


# C14. Щит: нормальное объяснение LLM с номером банка 1000 принимается
def test_c14_shield_normal_llm_answer_with_bank_number_accepted(monkeypatch):
    calls = _fake_llm(monkeypatch, {"explanation": GOOD_EXPLANATION, "advice": GOOD_ADVICE})
    body = _shield(SCHEME_TEXT)
    assert calls, "LLM не была вызвана — проверка ничего не доказывает"
    assert body["source"] == "classifier+llm", f"нормальный ответ LLM с номером 1000 отброшен: {body}"
    assert body["explanation"] == GOOD_EXPLANATION
    assert body["advice"] == GOOD_ADVICE


# C14. Щит: другие номера, которые называет сам банк (8 800 100-24-24, 112, 102), допустимы
@pytest.mark.parametrize("advice", [
    "Позвоните в банк по номеру 8 800 100-24-24",
    "Если вам угрожают, звоните 112",
    "Сообщите в полицию по номеру 102",
])
def test_c14_shield_bank_own_numbers_allowed(monkeypatch, advice):
    calls = _fake_llm(monkeypatch, {"explanation": GOOD_EXPLANATION, "advice": [advice]})
    body = _shield(SCHEME_TEXT)
    assert calls, "LLM не была вызвана — проверка ничего не доказывает"
    assert body["source"] == "classifier+llm", f"ответ LLM с номером банка отброшен («{advice}»): {body}"
    assert body["advice"] == [advice]


def _text_of_length(n: int) -> str:
    chunk = "Это вербовка дропов, не принимайте перевод и не пересылайте деньги дальше. "
    return (chunk * (n // len(chunk) + 1))[:n]


# C14. Щит: объяснение LLM длиннее 700 символов не показывается — шаблон
def test_c14_shield_too_long_llm_answer_replaced(monkeypatch):
    long_text = _text_of_length(701)
    calls = _fake_llm(monkeypatch, {"explanation": long_text, "advice": GOOD_ADVICE})
    body = _shield(SCHEME_TEXT)
    assert calls, "LLM не была вызвана — проверка ничего не доказывает"
    assert body["source"] == "classifier+template", "объяснение LLM длиной 701 символ показано клиенту"
    assert body["explanation"] != long_text


# C14. Щит: граница — объяснение ровно 700 символов не «длиннее 700» и принимается
def test_c14_shield_llm_answer_of_700_chars_accepted(monkeypatch):
    text = _text_of_length(700)
    calls = _fake_llm(monkeypatch, {"explanation": text, "advice": GOOD_ADVICE})
    body = _shield(SCHEME_TEXT)
    assert calls, "LLM не была вызвана — проверка ничего не доказывает"
    assert body["source"] == "classifier+llm", "объяснение LLM ровно в 700 символов отброшено"
    assert body["explanation"] == text


ASSISTANT_FOREIGN = [
    ("телефон в reply", {"reply": "Напишите нашему специалисту +7 999 111-22-33, он поможет.",
                         "suggestions": ["Что такое дроп?"]}, "9991112233", True),
    ("ссылка https в reply", {"reply": "Подробности тут: https://drop-info.example/help",
                              "suggestions": ["Что такое дроп?"]}, "drop-info.example", False),
    ("ссылка t.me в reply", {"reply": "Вступайте в чат поддержки t.me/fin_help_chat",
                             "suggestions": ["Что такое дроп?"]}, "fin_help_chat", False),
    ("телефон в suggestions", {"reply": "Давайте разберёмся с бюджетом.",
                               "suggestions": ["Позвонить 8 (912) 111-22-33"]}, "9121112233", True),
    ("ссылка в suggestions", {"reply": "Давайте разберёмся с бюджетом.",
                              "suggestions": ["Открыть www.budget-tips.example"]}, "budget-tips.example", False),
]


# C14. Ассистент: ответ LLM с чужим телефоном или ссылкой не показывается — ответ по правилам
@pytest.mark.parametrize("label,answer,needle,by_digits", ASSISTANT_FOREIGN, ids=["phone_reply", "https_reply", "tme_reply", "phone_suggestion", "www_suggestion"])
def test_c14_assistant_llm_answer_with_foreign_contact_rejected(monkeypatch, label, answer, needle, by_digits):
    calls = _fake_llm(monkeypatch, answer)
    body = _assistant("Как составить бюджет на месяц?")
    assert calls, "LLM не была вызвана — проверка ничего не доказывает"
    assert body["source"] == "rules", f"{label}: ответ LLM с чужим контактом показан клиенту: {body}"
    shown = _response_text(body)
    if by_digits:
        assert needle not in collapse_digits(shown), f"{label}: контакт есть в ответе ассистента: {body}"
    else:
        assert needle.lower() not in shown.lower(), f"{label}: контакт есть в ответе ассистента: {body}"


# C14. Ассистент: нормальный ответ LLM без контактов принимается
def test_c14_assistant_normal_llm_answer_accepted(monkeypatch):
    answer = {"reply": "Запишите доходы и обязательные траты, а остаток разделите на цели и запас.",
              "suggestions": ["Как начать копить?", "Что такое подушка безопасности?"]}
    calls = _fake_llm(monkeypatch, answer)
    body = _assistant("Как составить бюджет на месяц?")
    assert calls, "LLM не была вызвана — проверка ничего не доказывает"
    assert body["source"] == "llm", f"нормальный ответ LLM без контактов отброшен: {body}"
    assert body["reply"] == answer["reply"]
    assert body["suggestions"] == answer["suggestions"]
