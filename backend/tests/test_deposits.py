"""Виды копилки: ставку выставляет сервер, вклад на срок нельзя снять до конца срока, свободную копилку — можно."""
from tests.helpers import demo_client

client = demo_client()


def _create(**extra):
    r = client.post("/api/goals", json={"persona_id": "katya", "title": "Ноутбук", "target": 50000, **extra})
    return r


def test_flex_goal_default_rate():
    r = _create()
    assert r.status_code == 200
    g = r.json()
    assert g["kind"] == "flex" and g["rate"] == 8.3 and g["term_months"] is None


def test_term_goal_rate_set_by_server_not_client():
    r = _create(kind="term", term_months=6, rate=99)
    assert r.status_code == 200
    g = r.json()
    assert g["kind"] == "term" and g["term_months"] == 6 and g["rate"] == 12.9


def test_term_goal_needs_valid_term():
    assert _create(kind="term").status_code == 422
    assert _create(kind="term", term_months=7).status_code == 422


def test_term_pays_more_than_flex():
    products = client.get("/api/goals-products").json()
    assert all(t["rate"] > products["flex"]["rate"] for t in products["term"])


def test_flex_withdraw_returns_money_to_card():
    g = _create().json()
    before = client.get("/api/personas/katya").json()["balance"]
    assert client.post(f"/api/goals/{g['id']}/deposit", json={"persona_id": "katya", "amount": 500}).status_code == 200
    r = client.post(f"/api/goals/{g['id']}/withdraw", json={"persona_id": "katya", "amount": 200})
    assert r.status_code == 200 and r.json()["goal"]["saved"] == 300
    assert client.get("/api/personas/katya").json()["balance"] == before - 300


def test_cannot_withdraw_more_than_saved():
    g = _create().json()
    client.post(f"/api/goals/{g['id']}/deposit", json={"persona_id": "katya", "amount": 100})
    assert client.post(f"/api/goals/{g['id']}/withdraw", json={"persona_id": "katya", "amount": 5000}).status_code == 422


def test_term_goal_cannot_be_withdrawn_early():
    g = _create(kind="term", term_months=3).json()
    client.post(f"/api/goals/{g['id']}/deposit", json={"persona_id": "katya", "amount": 100})
    r = client.post(f"/api/goals/{g['id']}/withdraw", json={"persona_id": "katya", "amount": 50})
    assert r.status_code == 409


def test_withdraw_waits_for_parent_confirmation():
    g = _create(parent_confirm=True).json()
    assert g["parent_confirm"] is True
    client.post(f"/api/goals/{g['id']}/deposit", json={"persona_id": "katya", "amount": 400})
    before = client.get("/api/personas/katya").json()["balance"]
    r = client.post(f"/api/goals/{g['id']}/withdraw", json={"persona_id": "katya", "amount": 300})
    assert r.status_code == 200 and r.json()["goal"]["pending_withdraw"] == 300 and r.json()["goal"]["saved"] == 400
    assert client.get("/api/personas/katya").json()["balance"] == before  # деньги пока на месте
    ok = client.post(f"/api/goals/{g['id']}/confirm-withdraw", json={"persona_id": "katya", "amount": 1})
    assert ok.status_code == 200 and ok.json()["goal"]["saved"] == 100 and ok.json()["goal"]["pending_withdraw"] is None
    assert client.get("/api/personas/katya").json()["balance"] == before + 300


def test_confirm_without_request_is_rejected():
    g = _create(parent_confirm=True).json()
    assert client.post(f"/api/goals/{g['id']}/confirm-withdraw", json={"persona_id": "katya", "amount": 1}).status_code == 409
