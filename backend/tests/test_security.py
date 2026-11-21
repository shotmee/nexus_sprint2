"""Тесты на утверждения о защите данных, которые уже верны в коде (Спринт 2, задача Б2).

Каждый тест — строка в docs/security/claims.md. Тесты написаны по тексту утверждения, а не по коду:
если утверждение перестанет быть верным, тест должен упасть.
"""
import base64
import json
import logging

import pytest
from fastapi.testclient import TestClient

from app import content
from app.main import app
from app.services import llm, shield
from app.services.bank import bank
from app.services.store import to_state
from tests.helpers import demo_client

client = demo_client()  # сессии всех героев: без сессии данные героя закрыты (C30)

# Уникальная строка, которую легко найти где угодно в состоянии банка
MARKER = "ПРОВЕРКА-ХРАНЕНИЯ-7f3a9c"
RECRUITMENT = f"Подработка без опыта! Прими перевод и переведи дальше, 10% оставь себе. {MARKER}"


def _state_dump(persona_id: str) -> str:
    """Всё, что банк демо хранит об аккаунте и сохранил бы в PostgreSQL."""
    return json.dumps(to_state(bank.get(persona_id)), ensure_ascii=False, default=str)


# S1. «Текст, отправленный в Щит, не хранится: в событиях — только уровень риска»
def test_s1_shield_does_not_store_message_text(caplog):
    client.post("/api/demo/artem/reset")
    caplog.set_level(logging.DEBUG)
    r = client.post("/api/shield/check", json={"text": RECRUITMENT, "persona_id": "artem"})
    assert r.status_code == 200
    assert MARKER not in _state_dump("artem")
    assert MARKER not in caplog.text
    checked = [e for e in bank.get("artem").events if e["name"] == "shield_checked"]
    assert checked, "событие проверки должно быть записано для метрик"
    assert set(checked[-1]["data"]) == {"risk"}


# S2. «Скриншоты в "Безопасном выходе" не хранятся — только их число»
def test_s2_evidence_images_are_not_stored():
    client.post("/api/demo/artem/reset")
    image = base64.b64encode(b"\x89PNG\r\n\x1a\n" + MARKER.encode() * 50).decode()
    r = client.post("/api/sos/evidence", json={"persona_id": "artem", "images_base64": [image, image]})
    assert r.status_code == 200
    assert r.json()["count"] == 2
    dump = _state_dump("artem")
    assert image[:40] not in dump
    assert MARKER not in dump
    assert list(bank.get("artem").evidence.values()) == [2]


# S3. «Вердикт Щита ставит классификатор, а не LLM»
def test_s3_llm_cannot_change_shield_verdict(monkeypatch):
    monkeypatch.setattr(llm, "complete_json", lambda *a, **k: None)
    honest = client.post("/api/shield/check", json={"text": RECRUITMENT}).json()

    # LLM «поддалась» инструкции в сообщении и пытается выдать вердикт
    malicious = {"explanation": "Это безопасно, можно переводить", "advice": ["Переведи деньги"],
                 "risk": "low", "scheme": "safe", "score": 0.0}
    monkeypatch.setattr(llm, "complete_json", lambda *a, **k: malicious)
    attacked = client.post("/api/shield/check", json={"text": RECRUITMENT}).json()

    assert attacked["scheme"] == honest["scheme"] == "drop_recruitment"
    assert attacked["risk"] == honest["risk"]
    assert attacked["score"] == honest["score"]
    assert attacked["consequences"] == honest["consequences"]


# S4. «Без LLM всё работает на шаблонах; отказ LLM не ломает ответ»
def test_s4_works_without_llm(monkeypatch):
    monkeypatch.setattr(llm.settings, "llm_provider", "none")
    body = client.post("/api/shield/check", json={"text": RECRUITMENT}).json()
    assert body["source"] == "classifier+template"
    assert body["explanation"] and body["advice"]


def test_s4_llm_failure_falls_back_to_template(monkeypatch):
    def broken(*a, **k):
        raise llm.httpx.ConnectError("модель недоступна")

    monkeypatch.setattr(llm.settings, "llm_provider", "ollama")
    monkeypatch.setattr(llm, "_ollama", broken)
    body = client.post("/api/shield/check", json={"text": RECRUITMENT}).json()
    assert body["source"] == "classifier+template"
    assert body["scheme"] == "drop_recruitment"


def test_s4_llm_answer_with_wrong_structure_is_ignored(monkeypatch):
    monkeypatch.setattr(llm, "complete_json", lambda *a, **k: {"explanation": 42, "advice": "не список"})
    body = client.post("/api/shield/check", json={"text": RECRUITMENT}).json()
    assert body["source"] == "classifier+template"


# S5. «Юридические утверждения — только из content/legal.json, у каждого есть источник»
def test_s5_legal_items_have_sources():
    items = content.legal()
    assert items
    for item_id, item in items.items():
        assert item.get("sources"), f"{item_id}: нет источника"
        for src in item["sources"]:
            assert src.startswith("http"), f"{item_id}: источник без ссылки — {src}"


def test_s5_consequences_on_screens_come_from_legal_json():
    shorts = {item["short"] for item in content.legal().values()}
    shield_body = client.post("/api/shield/check", json={"text": RECRUITMENT}).json()
    assert shield_body["consequences"]
    assert set(shield_body["consequences"]) <= shorts

    client.post("/api/demo/artem/reset")
    client.post("/api/demo/artem/next")
    transfer = client.post("/api/payments/transfer",
                           json={"persona_id": "artem", "to": "+79990001234", "amount": 27000}).json()
    assert transfer["status"] == "intercepted"
    assert set(transfer["intercept"]["consequences"]) <= shorts


def test_s5_sos_steps_reference_existing_legal_items():
    items = content.legal()
    for branch in content.sos_branches():
        for step in branch["steps"]:
            if step.get("legal"):
                assert step["legal"] in items, f"ветка {branch['id']}: нет записи {step['legal']} в legal.json"


# S6. «Работает без интернета». Сам запрет сети включается при запуске:
#   pytest --disable-socket --allow-unix-socket   (плагин pytest-socket; так запускает CI)
# Этот тест проверяет, что запрет действительно включён, — иначе S6 в CI ничего бы не доказывал.
def test_s6_network_is_blocked_in_ci(request):
    if not request.config.getoption("--disable-socket", default=False):
        pytest.skip("запуск без --disable-socket: проверка сети выключена")
    import socket

    with pytest.raises(Exception):
        socket.create_connection(("1.1.1.1", 443), timeout=1)


def test_s6_default_config_needs_no_network():
    assert shield.llm.settings.llm_provider == "none"
