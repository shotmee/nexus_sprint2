"""Прогресс героев сохраняется: свои копии у каждого логина стенда, сценарий оставляет след, «Пройти заново»
не стирает уровни, проход переживает перезапуск бэкенда."""
from app.services import store
from app.services.bank import bank, set_owner
from app.services.demo import done_key, engine
from tests.helpers import demo_client
from tests.test_auth import TEAM_PASSWORD, auth_on, hashes, login, new_client  # noqa: F401 — фикстуры


def _finish(client, scenario_id: str) -> dict:
    state = client.post(f"/api/demo/{scenario_id}/reset").json()
    while state["step_index"] < state["steps_count"] - 1:
        state = client.post(f"/api/demo/{scenario_id}/next").json()
    return state


def test_scenario_leaves_its_effects_and_is_marked_done():
    client = demo_client()
    client.post("/api/personas/artem/reset")
    before = client.get("/api/personas/artem").json()["balance"]
    state = _finish(client, "artem")
    assert state["completed"] is True
    # деньги сценария остались на счёте, а сценарий отмечен пройденным
    assert client.get("/api/personas/artem").json()["balance"] != before
    assert done_key("artem") in client.get("/api/progress/artem").json()["done"]
    # повторное открытие показывает пройденный сценарий, а не начинает его с нуля
    again = client.get("/api/demo/artem").json()
    assert again["completed"] is True and again["step_index"] == again["steps_count"] - 1


def test_replay_rewinds_money_but_keeps_xp_and_levels():
    client = demo_client()
    client.post("/api/personas/artem/reset")
    first_step = client.post("/api/demo/artem/reset").json()["persona"]["balance"]  # первый проход, шаг 0
    _finish(client, "artem")
    xp = client.post("/api/progress", json={"persona_id": "artem", "action": "safe_exit"}).json()["xp"]

    state = client.post("/api/demo/artem/reset").json()  # «Пройти заново»
    assert state["step_index"] == 0 and state["completed"] is False
    # деньги откатились к началу прошлого прохода — без дублей операций сценария
    assert state["persona"]["balance"] == first_step
    progress = client.get("/api/progress/artem").json()
    assert progress["xp"] == xp
    assert "action:safe_exit" in progress["done"] and done_key("artem") in progress["done"]


def test_account_reset_button_still_starts_from_scratch():
    client = demo_client()
    _finish(client, "artem")
    client.post("/api/personas/artem/reset")
    assert done_key("artem") not in client.get("/api/progress/artem").json()["done"]


def test_scenario_run_survives_backend_restart(monkeypatch):
    client = demo_client()
    client.post("/api/personas/artem/reset")
    client.post("/api/demo/artem/reset")
    state = client.post("/api/demo/artem/next").json()
    saved = store.to_state(bank.get("artem"))

    # «перезапуск»: в памяти пусто, счёт читается из базы
    bank._accounts.clear()
    monkeypatch.setattr(store, "load", lambda owner, pid: store.from_state(saved) if pid == "artem" else None)
    after = client.get("/api/demo/artem").json()
    assert after["step_index"] == state["step_index"]
    assert after["persona"]["balance"] == state["persona"]["balance"]


def test_each_stand_login_has_its_own_heroes(auth_on):
    jury, team = new_client(), new_client()
    assert login(jury).status_code == 200
    assert login(team, "team", TEAM_PASSWORD).status_code == 200
    for c in (jury, team):
        assert c.post("/api/session", json={"persona_id": "artem"}).status_code == 200
        c.post("/api/personas/artem/reset")

    jury_start = jury.get("/api/personas/artem").json()["balance"]
    _finish(team, "artem")
    team.post("/api/progress", json={"persona_id": "artem", "action": "safe_exit"})

    # у жюри Артём нетронутый: ни денег сценария, ни опыта команды
    assert jury.get("/api/personas/artem").json()["balance"] == jury_start
    jury_done = jury.get("/api/progress/artem").json()["done"]
    assert done_key("artem") not in jury_done and "action:safe_exit" not in jury_done
    # а сброс у жюри не трогает прогресс команды
    jury.post("/api/personas/artem/reset")
    assert done_key("artem") in team.get("/api/progress/artem").json()["done"]


def test_owner_keys_accounts_in_memory():
    set_owner("alice")
    try:
        bank.reset("artem").xp = 999
    finally:
        set_owner(None)
    assert bank.get("artem").xp != 999
    set_owner("alice")
    try:
        assert bank.get("artem").xp == 999
    finally:
        set_owner(None)


def test_publish_without_subscribers_does_not_start_a_scenario():
    set_owner("nobody-watching")
    try:
        bank.reset("dima")
        engine.publish_for_persona("dima")
        engine.publish("dima")
        assert "dima" not in bank.get("dima").scenarios
    finally:
        set_owner(None)
