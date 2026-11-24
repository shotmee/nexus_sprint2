"""Перевод по номеру: номер — только настоящий мобильный России (11 цифр, +7 или 8, затем 9). Контакты по имени — как раньше."""
import pytest

from tests.helpers import demo_client

client = demo_client()


def _reset():
    assert client.post("/api/personas/katya/reset").status_code == 200


def _transfer(to: str):
    return client.post("/api/payments/transfer", json={"persona_id": "katya", "to": to, "amount": 100})


@pytest.mark.parametrize("to", ["+7 123", "+71234567890", "123", "+7 912 345-67", "+7 912 345-67-890", "+1 912 345-67-89"])
def test_bad_phone_is_refused_without_transfer(to):
    _reset()
    before = client.get("/api/personas/katya").json()["balance"]
    r = _transfer(to)
    assert r.status_code == 422, (to, r.status_code)
    assert client.get("/api/personas/katya").json()["balance"] == before


@pytest.mark.parametrize("to", ["+7 912 345-67-89", "+79990001234", "89123456789", "Мама", "Саша (друг)"])
def test_real_mobile_number_or_contact_goes_through(to):
    _reset()
    r = _transfer(to)
    assert r.status_code == 200, (to, r.status_code, r.text[:200])
