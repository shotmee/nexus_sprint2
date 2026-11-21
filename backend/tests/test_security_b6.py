"""Тесты задачи Б6: журнал действий с защитой от подделки (docs/security/claims.md, C32).

C32: «Журнал действий с защитой от подделки (цепочка HMAC), без содержимого сообщений».
S18 — любая правка, удаление, вставка или перестановка строки обнаруживается, чужим ключом не подделать.
S19 — в журнале нет текста сообщений, имён, сумм и получателей.
S20 — после перезапуска цепочка продолжается и проверяется целиком.
Тесты написаны по тексту утверждения, а не по коду.
"""
import json

import pytest

from app.services import audit
from tests.helpers import demo_client

KEY = "test-audit-key-" + "x" * 40
MARKER = "ЖУРНАЛ-МАРКЕР-b6e1"


@pytest.fixture
def journal(tmp_path, monkeypatch):
    """Журнал в отдельном файле на время теста; приложение пишет в него через audit.record."""
    j = audit.AuditLog(tmp_path / "audit.jsonl", KEY)
    monkeypatch.setattr(audit, "_journal", j)
    return j


def _read(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def _write(path, records):
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")


def _fill(j, n=5):
    for i in range(n):
        j.record("intercept_shown", persona="artem", level="high")
        j.record("safe_exit_action", persona="artem", action="return_funds")


# ---------- S18: подделку видно ----------

def test_s18_intact_chain_verifies(journal):
    _fill(journal)
    ok, n, err = audit.verify(_read(journal.path), KEY)
    assert ok and n == 10, err


@pytest.mark.parametrize("tamper", ["edit", "delete", "insert_copy", "swap", "truncate_middle"])
def test_s18_any_tampering_is_detected(journal, tamper):
    _fill(journal)
    recs = _read(journal.path)
    if tamper == "edit":  # «перевод не останавливали»: понизили уровень
        recs[3]["level"] = "low"
    elif tamper == "delete":
        del recs[4]
    elif tamper == "insert_copy":
        recs.insert(5, dict(recs[2]))
    elif tamper == "swap":
        recs[2], recs[3] = recs[3], recs[2]
    elif tamper == "truncate_middle":
        recs = recs[:2] + recs[6:]
    _write(journal.path, recs)
    ok, _, err = audit.verify(_read(journal.path), KEY)
    assert not ok, f"подделка «{tamper}» не обнаружена"
    assert err


def test_s18_forged_record_with_other_key_is_detected(journal):
    """Злоумышленник переписал строку и пересчитал подпись своим ключом — без нашего ключа это видно."""
    _fill(journal)
    recs = _read(journal.path)
    recs[3]["level"] = "low"
    recs[3]["mac"] = audit._mac(b"attacker-key", recs[3])
    _write(journal.path, recs)
    assert not audit.verify(_read(journal.path), KEY)[0]


def test_s18_wrong_key_does_not_verify(journal):
    _fill(journal)
    assert not audit.verify(_read(journal.path), "other-key")[0]


# ---------- S19: без содержимого ----------

def test_s19_journal_has_no_message_text_names_or_amounts(journal):
    client = demo_client()
    client.post("/api/demo/artem/reset")
    client.post("/api/demo/artem/next")  # деньги от незнакомца пришли
    r = client.post("/api/payments/transfer", json={"persona_id": "artem", "to": "Получатель-" + MARKER, "amount": 27123})
    assert r.json()["status"] == "intercepted"
    assert client.post("/api/metrics/events",
                       json={"persona_id": "artem", "name": "intercept_cancelled", "action": "cancel"}).status_code == 200
    client.post("/api/shield/check", json={"persona_id": "artem",
                                          "text": f"Прими перевод и переведи дальше, 10% оставь себе. {MARKER}"})
    client.post("/api/sos/action", json={"persona_id": "artem", "action": "report_bank"})

    raw = journal.path.read_text(encoding="utf-8")
    events = [r["event"] for r in _read(journal.path)]
    assert {"demo_reset", "intercept_shown", "intercept_cancelled", "shield_checked", "safe_exit_action"} <= set(events), events
    assert MARKER not in raw
    assert "27123" not in raw and "27 123" not in raw
    assert "Артём" not in raw and "Артем" not in raw
    for rec in _read(journal.path):
        assert set(rec) == {"seq", "ts", "event", "persona", "level", "action", "prev", "mac"}
    assert audit.verify(_read(journal.path), KEY)[0]


def test_s19_unknown_fields_and_values_are_not_written(journal):
    """Поля и значения не из закрытого списка в журнал не попадают, даже если их передать."""
    journal.record("safe_exit_action", persona="artem", level="высокий " + MARKER, action="свой текст " + MARKER)
    journal.record("lesson_completed", persona="artem")  # не событие журнала
    journal.record("intercept_shown", persona="Артём Иванов " + MARKER, level="high")
    raw = journal.path.read_text(encoding="utf-8")
    assert MARKER not in raw and "Артём" not in raw
    recs = _read(journal.path)
    assert [r["event"] for r in recs] == ["safe_exit_action", "intercept_shown"]
    assert recs[0]["level"] is None and recs[0]["action"] is None and recs[1]["persona"] is None


# ---------- S20: переживает перезапуск ----------

def test_s20_chain_continues_after_restart(tmp_path):
    path = tmp_path / "audit.jsonl"
    first = audit.AuditLog(path, KEY)
    _fill(first, 3)
    last_mac = _read(path)[-1]["mac"]

    restarted = audit.AuditLog(path, KEY)  # «перезапуск сервера»: новый объект на том же файле
    rec = restarted.record("demo_reset", persona="artem")
    assert rec["seq"] == 7 and rec["prev"] == last_mac
    ok, n, err = audit.verify(_read(path), KEY)
    assert ok and n == 7, err


def test_s20_verify_command_exit_codes(tmp_path, monkeypatch, capsys):
    path = tmp_path / "audit.jsonl"
    _fill(audit.AuditLog(path, KEY), 2)
    monkeypatch.setenv("AUDIT_KEY", KEY)
    assert audit.main(["verify", str(path)]) == 0
    assert "OK: 4" in capsys.readouterr().out

    recs = _read(path)
    recs[1]["action"] = "block_card"
    _write(path, recs)
    assert audit.main(["verify", str(path)]) == 1
    assert "строка 2" in capsys.readouterr().out
