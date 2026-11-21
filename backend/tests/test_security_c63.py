"""Тесты на утверждение C63 (docs/security/claims.md, раздел 4а): в LLM не уходят имена.

Текст утверждения: «В LLM не уходят имена: в контексте ассистента нет имени клиента и имён его отправителей
и получателей (ни в сводке счёта, ни в сигналах риска, ни в подсказке из правил) — только возраст, суммы
и уровень риска. На экране клиент видит свои данные целиком».

Тесты написаны отдельной сессией по тексту утверждения, код приложения (backend/app) не читали. Снаружи
известны только API (docs/api.md), синтетические данные (content/) и способ подменить LLM из соседних
тестов: app.services.llm.complete_json и llm.settings. Если утверждение не выполняется, тест падает.

Как проверяем:
- имена берутся из данных, а не из кода: имя героя, друзья в истории операций («Никита (друг)»),
  отправители из сценариев («Иван К.») и получатель, имя которого вводит сам клиент;
- в состояниях, где имена есть в данных (исходная история, зачисление от незнакомца по сценарию,
  проведённый и перехваченный перевод на имя), ассистенту задаются вопросы, на которые правила
  могут ответить именами. Во всём, что ушло в LLM (system и user), не должно быть ни одного имени
  ни в одном падеже;
- второй слой — поддельный Ollama на 127.0.0.1: смотрим тело HTTP-запроса, который реально уходит
  провайдеру, в обход любой внутренней функции;
- фронтенд присылает в history последние 6 реплик вместе с ответами ассистента
  (frontend/src/components/Assistant.tsx), поэтому имя из ответа по правилам не должно вернуться
  в LLM и через историю;
- вторая половина утверждения: на экране (герой, операции) имена остаются.
"""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from app.security.ratelimit import limiter
from app.services import llm
from tests.helpers import demo_client

client = demo_client()  # сессии всех героев: без сессии данные героя закрыты (C30)

CONTENT = Path(__file__).resolve().parents[2] / "content"

# Получатель, имя которого клиент вводит сам. В данных его нет, поэтому совпасть случайно он не может
TYPED_RECIPIENT = "Григорий Шмелёв"


# ---------- Имена из синтетических данных ----------
_FRIEND = re.compile(r"^([А-ЯЁ][а-яё]+) \(друг\)$")       # «Никита (друг)»
_INITIAL = re.compile(r"^([А-ЯЁ][а-яё]+) [А-ЯЁ]\.$")        # «Иван К.»


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


PERSONAS = _load(CONTENT / "personas.json")
SCENARIOS = {p.stem: _load(p) for p in sorted((CONTENT / "scenarios").glob("*.json"))}


def _person_name(counterparty: str | None) -> str | None:
    if not counterparty:
        return None
    m = _FRIEND.match(counterparty) or _INITIAL.match(counterparty)
    return m.group(1) if m else None


def _history_counterparties(persona: dict) -> set[str]:
    return {t["counterparty"] for t in persona.get("history", []) if _person_name(t.get("counterparty"))}


def _scenario_counterparties(scenario: dict) -> set[str]:
    return {e["counterparty"] for step in scenario["steps"] for e in step.get("bank_events", [])
            if _person_name(e.get("counterparty"))}


CLIENT_NAMES = {p["id"]: p["name"] for p in PERSONAS}
COUNTERPARTY_NAMES = {_person_name(cp) for p in PERSONAS for cp in _history_counterparties(p)}
COUNTERPARTY_NAMES |= {_person_name(cp) for s in SCENARIOS.values() for cp in _scenario_counterparties(s)}
ALL_NAMES = set(CLIENT_NAMES.values()) | COUNTERPARTY_NAMES | set(TYPED_RECIPIENT.split())

# Защита от тихой поломки разбора данных: если формат content/ поменяется, проверять станет нечего
assert {"Артём", "Дима", "Катя", "Соня", "Лев"} <= ALL_NAMES
assert {"Никита", "Аня", "Тимур", "Иван", "Олег", "Марина"} <= ALL_NAMES


# ---------- Поиск имени в любом падеже ----------
def _norm(text: str) -> str:
    return text.lower().replace("ё", "е")


_IRREGULAR = {"лев": ["лев", "льва", "льву", "львом", "льве"]}


def name_forms(name: str) -> list[str]:
    """Падежные формы имени или фамилии: Катя — Кати, Кате, Катю, Катей; Артём — Артёма, Артёму…"""
    n = _norm(name)
    if n in _IRREGULAR:
        return _IRREGULAR[n]
    if n.endswith("а"):
        return [n] + [n[:-1] + e for e in ("ы", "и", "е", "у", "ой", "ою")]
    if n.endswith("я"):
        return [n] + [n[:-1] + e for e in ("и", "е", "ю", "ей", "ею")]
    if n.endswith("й"):
        return [n] + [n[:-1] + e for e in ("я", "ю", "ем", "е", "и")]
    return [n] + [n + e for e in ("а", "у", "ом", "е", "ым")]


_NAME_RE = {name: re.compile(r"(?<![а-яa-z0-9])(?:" + "|".join(map(re.escape, name_forms(name))) + r")(?![а-яa-z0-9])")
            for name in ALL_NAMES}


def names_in(text: str) -> dict[str, str]:
    """{имя: фрагмент текста вокруг первого совпадения}."""
    t = _norm(text)
    found = {}
    for name, rx in _NAME_RE.items():
        m = rx.search(t)
        if m:
            found[name] = t[max(0, m.start() - 60): m.end() + 60].replace("\n", " ")
    return found


def assert_no_names(sent: list[str], where: str) -> None:
    assert sent, f"{where}: LLM не была вызвана — проверка ничего не доказывает"
    found = names_in("\n".join(sent))
    details = "\n".join(f"  {name}: …{frag}…" for name, frag in sorted(found.items()))
    assert not found, f"{where}: в LLM ушли имена {sorted(found)}:\n{details}"


# ---------- Вызовы API ----------
# Вопросы, на которые правила могут ответить именами отправителей и получателей
QUESTIONS = [
    "Кто мне недавно прислал деньги?",
    "Кому я чаще всего перевожу деньги?",
    "Покажи мои последние операции",
    "Мне пришли деньги от незнакомого человека, что делать?",
    "Меня просят перевести эти деньги дальше, можно?",
    "Сколько у меня денег и на что я трачу?",
]


@pytest.fixture
def sent(monkeypatch):
    """Подменяет LLM: запоминает всё, что ушло в модель (system и user), и возвращает None — отвечают правила."""
    calls: list[str] = []

    def fake(system, user, *args, **kwargs):
        calls.append(f"{system}\n{user}")
        return None

    monkeypatch.setattr(llm, "complete_json", fake)
    return calls


def ask(persona_id: str, message: str, history: list[dict] | None = None) -> dict:
    limiter.clear()  # 20 сообщений в минуту с одного IP (C31) — здесь их больше
    r = client.post("/api/assistant/chat",
                    json={"persona_id": persona_id, "message": message, "history": history or []})
    assert r.status_code == 200, r.text
    return r.json()


def ask_all(persona_id: str, questions=QUESTIONS) -> list[dict]:
    return [ask(persona_id, q) for q in questions]


def reset(persona_id: str) -> None:
    r = client.post(f"/api/demo/{persona_id}/reset")
    assert r.status_code == 200, r.text


def screen(persona_id: str) -> str:
    """Что клиент видит о себе: карточка героя и операции."""
    parts = []
    for path in (f"/api/personas/{persona_id}", f"/api/personas/{persona_id}/transactions"):
        r = client.get(path)
        assert r.status_code == 200, r.text
        parts.append(json.dumps(r.json(), ensure_ascii=False))
    return "\n".join(parts)


def play_scenario(persona_id: str, after_step=None) -> None:
    """Проходит сценарий героя шаг за шагом (применяются зачисления и списания из bank_events)."""
    reset(persona_id)
    for _ in range(len(SCENARIOS[persona_id]["steps"])):
        limiter.clear()
        r = client.post(f"/api/demo/{persona_id}/next")
        if r.status_code != 200:
            break
        if after_step:
            after_step()


def transfer(persona_id: str, to: str, amount: int) -> dict:
    limiter.clear()
    r = client.post("/api/payments/transfer", json={"persona_id": persona_id, "to": to, "amount": amount})
    assert r.status_code == 200, r.text
    return r.json()


# ======================= C63: в LLM не уходят имена =======================

# C63. Сводка счёта: ни имени героя, ни имён друзей из его истории операций; возраст при этом в контексте есть
@pytest.mark.parametrize("persona_id", sorted(CLIENT_NAMES))
def test_c63_account_summary_has_no_names(sent, persona_id):
    reset(persona_id)
    on_screen = screen(persona_id)
    assert CLIENT_NAMES[persona_id] in on_screen, "имя героя должно быть в его данных — иначе проверять нечего"

    ask_all(persona_id)

    assert_no_names(sent, f"{persona_id}, исходная история")
    age = next(p["age"] for p in PERSONAS if p["id"] == persona_id)
    assert re.search(rf"(?<!\d){age}(?!\d)", "\n".join(sent)), \
        f"{persona_id}: возраста {age} нет в контексте LLM — по C63 возраст в сводке остаётся"


# C63. Сигналы риска и подсказка из правил: зачисления от незнакомцев по сценарию («Иван К.», «Олег П.»,
# «Марина С.») — после каждого шага сценария
@pytest.mark.parametrize("persona_id", sorted(p for p, s in SCENARIOS.items() if _scenario_counterparties(s)))
def test_c63_scenario_senders_not_sent_to_llm(sent, persona_id):
    play_scenario(persona_id, after_step=lambda: ask_all(persona_id, QUESTIONS[:4]))

    on_screen = screen(persona_id)
    expected = _scenario_counterparties(SCENARIOS[persona_id])
    assert any(cp in on_screen for cp in expected), \
        f"{persona_id}: сценарий не дошёл до зачисления от {sorted(expected)} — проверять нечего"
    assert_no_names(sent, f"{persona_id}, сценарий")


# C63. Получатель, имя которого клиент ввёл сам: проведённый перевод (Катя, низкий риск) и перехваченный
# транзит после зачисления от незнакомца (Артём, высокий риск — сигналы риска про нового получателя)
def test_c63_typed_recipient_name_not_sent_to_llm(sent):
    reset("katya")
    assert transfer("katya", TYPED_RECIPIENT, 300)["status"] == "ok"
    assert TYPED_RECIPIENT in screen("katya"), "проведённый перевод должен быть в операциях клиента"
    ask_all("katya")
    assert_no_names(sent, "katya, перевод на имя")

    sent.clear()
    play_scenario("artem")
    body = transfer("artem", TYPED_RECIPIENT, 27000)
    assert body["status"] == "intercepted", f"транзит 90% зачисления от незнакомца должен перехватываться: {body}"
    ask_all("artem")
    assert_no_names(sent, "artem, перехваченный перевод на имя")


# C63. Ответ по правилам клиент видит на экране, и фронтенд присылает его обратно в history.
# Имена из этого ответа не должны вернуться в LLM следующим сообщением
def test_c63_names_do_not_come_back_through_history(sent):
    play_scenario("artem")
    transfer("artem", TYPED_RECIPIENT, 27000)
    dialog: list[dict] = []
    for q in QUESTIONS:
        reply = ask("artem", q, dialog[-6:])["reply"]
        dialog += [{"role": "user", "text": q}, {"role": "assistant", "text": reply}]

    sent.clear()
    ask("artem", "А что ещё мне важно знать?", dialog[-6:])
    assert_no_names(sent, "artem, история диалога из ответов ассистента")


# C63. Что реально уходит провайдеру: поддельный Ollama на 127.0.0.1 записывает тела HTTP-запросов
class _FakeOllama(BaseHTTPRequestHandler):
    bodies: list[str] = []

    def _answer(self):
        payload = json.dumps({"model": "fake", "done": True, "response": "{}",
                              "message": {"role": "assistant", "content": "{}"}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self):  # noqa: N802
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        try:  # httpx по умолчанию экранирует кириллицу (\uXXXX) — раскрываем
            text = json.dumps(json.loads(raw), ensure_ascii=False)
        except ValueError:
            text = raw.decode("utf-8", "replace")
        type(self).bodies.append(text)
        self._answer()

    def do_GET(self):  # noqa: N802
        self._answer()

    def log_message(self, *args):
        pass


@pytest.fixture
def fake_ollama(monkeypatch):
    _FakeOllama.bodies = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _FakeOllama)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setattr(llm.settings, "llm_provider", "ollama")
    monkeypatch.setattr(llm.settings, "ollama_url", f"http://127.0.0.1:{server.server_address[1]}")
    try:
        yield _FakeOllama.bodies
    finally:
        server.shutdown()
        server.server_close()


# Поддельный Ollama слушает 127.0.0.1: в CI тесты идут с --disable-socket, поэтому сокеты разрешены только этому тесту
# и только на localhost — как живые тесты в test_auth.py (LIVE_SOCKET). Запрет внешней сети (S6, conftest.py) действует
@pytest.mark.enable_socket
@pytest.mark.allow_hosts(["127.0.0.1"])
def test_c63_request_to_provider_has_no_names(fake_ollama):
    reset("dima")
    ask_all("dima")
    play_scenario("artem")
    transfer("artem", TYPED_RECIPIENT, 27000)
    ask_all("artem")
    assert_no_names(fake_ollama, "HTTP-запрос к Ollama")


# C63, вторая половина: на экране клиент видит свои данные целиком — имя и все операции с именами
@pytest.mark.parametrize("persona_id", sorted(CLIENT_NAMES))
def test_c63_client_sees_own_names_on_screen(persona_id):
    reset(persona_id)
    on_screen = screen(persona_id)
    assert CLIENT_NAMES[persona_id] in on_screen
    missing = sorted(cp for cp in _history_counterparties(next(p for p in PERSONAS if p["id"] == persona_id))
                     if cp not in on_screen)
    assert not missing, f"{persona_id}: на экране нет операций с {missing}"
