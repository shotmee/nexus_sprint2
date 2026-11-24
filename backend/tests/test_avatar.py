"""Аватар героя (внутренний план команды, 1.8; C66): только коды предметов у своего героя, закрытое не надеть."""
import json

from app import content
from app.services import store
from app.services.bank import bank
from tests.helpers import demo_client

client = demo_client()  # сессии всех героев (Б5)


def _reset(persona_id="katya"):
    assert client.post(f"/api/personas/{persona_id}/reset").status_code == 200


def test_default_avatar_is_first_item_of_each_category():
    _reset()
    body = client.get("/api/avatar/katya").json()
    cats = content.avatar()["categories"]
    assert body["selected"] == {c["id"]: c["items"][0]["id"] for c in cats}
    assert len(body["categories"]) == len(cats) and all(len(c["items"]) == 2 for c in cats)
    # всё без unlock открыто сразу, закрытые — нет
    free = {i["id"] for c in cats for i in c["items"] if not i.get("unlock")}
    assert set(body["unlocked"]) == free


def test_skin_and_hair_are_never_locked():
    # внешность — не награда (внутренний план команды, 1.8)
    for cat in content.avatar()["categories"]:
        if cat["id"] in ("skin", "hair"):
            assert all(not i.get("unlock") for i in cat["items"]), cat["id"]


def test_every_unlock_points_to_real_lesson_or_xp():
    lesson_ids = {l["id"] for l in content.lessons()}
    for cat in content.avatar()["categories"]:
        for item in cat["items"]:
            for cond in item.get("unlock", []):
                if cond.startswith("xp:"):
                    assert int(cond[3:]) > 0
                else:
                    kind, _, key = cond.partition(":")
                    assert kind == "lesson" and key in lesson_ids, cond


def test_free_item_saves_and_survives_snapshot():
    _reset()
    r = client.put("/api/avatar", json={"persona_id": "katya", "selected": {"hair": "hair_long", "skin": "skin_dark"}})
    assert r.status_code == 200, r.text
    assert r.json()["selected"]["hair"] == "hair_long" and r.json()["selected"]["skin"] == "skin_dark"
    assert client.get("/api/avatar/katya").json()["selected"]["hair"] == "hair_long"
    # в снимок для PostgreSQL попадают только коды предметов
    state = store.to_state(bank.get("katya"))
    assert state["avatar"] == {"hair": "hair_long", "skin": "skin_dark"}
    restored = store.from_state(json.loads(json.dumps(state)))
    assert restored.avatar == state["avatar"]


def test_locked_item_is_refused_until_lesson_done():
    _reset()
    body = {"persona_id": "katya", "selected": {"outfit": "outfit_leopard"}}
    r = client.put("/api/avatar", json=body)
    assert r.status_code == 403
    assert client.get("/api/avatar/katya").json()["selected"]["outfit"] == "outfit_hoodie"

    client.post("/api/progress", json={"persona_id": "katya", "lesson_id": "goal_piggybank"})
    assert "outfit_leopard" in client.get("/api/avatar/katya").json()["unlocked"]
    assert client.put("/api/avatar", json=body).status_code == 200
    assert client.get("/api/avatar/katya").json()["selected"]["outfit"] == "outfit_leopard"


def test_badge_needs_both_lessons_and_background_needs_xp():
    _reset()
    client.post("/api/progress", json={"persona_id": "katya", "lesson_id": "invest_scam"})
    assert "accessory_badge" not in client.get("/api/avatar/katya").json()["unlocked"]
    client.post("/api/progress", json={"persona_id": "katya", "lesson_id": "safe_exit"})
    unlocked = client.get("/api/avatar/katya").json()["unlocked"]
    assert "accessory_badge" in unlocked and "bg_mountains" not in unlocked  # 60 XP < 150
    for lesson in ("dont_share_card", "spot_fraud", "ndfl", "compound_interest"):
        client.post("/api/progress", json={"persona_id": "katya", "lesson_id": lesson})
    assert "bg_mountains" in client.get("/api/avatar/katya").json()["unlocked"]


def test_unknown_item_or_category_is_refused_without_change():
    _reset()
    for selected in ({"hair": "outfit_hoodie"}, {"hair": "hair_none"}, {"wings": "hair_long"}):
        r = client.put("/api/avatar", json={"persona_id": "katya", "selected": selected})
        assert r.status_code == 400, (selected, r.status_code)
    for selected in ({}, {"hair": "../etc"}, {"Hair": "hair_long"}, {"hair": "x" * 65}):
        r = client.put("/api/avatar", json={"persona_id": "katya", "selected": selected})
        assert r.status_code == 422, (selected, r.status_code)
    assert bank.get("katya").avatar == {}


def test_reset_clears_avatar():
    _reset()
    client.put("/api/avatar", json={"persona_id": "katya", "selected": {"hair": "hair_long"}})
    _reset()
    assert client.get("/api/avatar/katya").json()["selected"]["hair"] == "hair_short"
