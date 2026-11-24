"""Аватар героя (внутренний план команды, 1.8; C66): только коды предметов у своего героя, закрытое не надеть.
Каталог 24.11: сначала пол, кожа и глаза — открыты сразу; причёски и одежда свои у каждого пола и открываются за уроки,
квест, «Безопасный выход» и уровни; цвет волос — отдельная категория."""
import json

from app import content
from app.api.learning import ACTION_XP
from app.services import store
from app.services.bank import bank
from tests.helpers import demo_client

client = demo_client()  # сессии всех героев (Б5)
CATS = {c["id"]: c for c in content.avatar()["categories"]}


def _reset(persona_id="katya"):
    assert client.post(f"/api/personas/{persona_id}/reset").status_code == 200


def _defaults(gender: str) -> dict[str, str]:
    """По умолчанию — первый предмет без условий, подходящий полу."""
    out = {}
    for cat in content.avatar()["categories"]:
        g = gender if cat["id"] != "gender" else None
        out[cat["id"]] = next(i["id"] for i in cat["items"] if not i.get("unlock") and i.get("gender") in (None, g))
    out["gender"] = gender
    return out


def test_gender_goes_first_and_default_avatar_is_first_open_item_for_that_gender():
    assert content.avatar()["categories"][0]["id"] == "gender"
    _reset()
    body = client.get("/api/avatar/katya").json()
    assert body["selected"] == _defaults("female")
    free = {i["id"] for c in CATS.values() for i in c["items"] if not i.get("unlock")}
    assert set(body["unlocked"]) == free


def test_gender_skin_and_eyes_are_never_locked():
    # внешность — не награда (решение 24.11): пол, кожа и глаза доступны сразу
    for cat_id in ("gender", "skin", "eyes"):
        assert all(not i.get("unlock") for i in CATS[cat_id]["items"]), cat_id


def test_each_gender_starts_with_exactly_one_hairstyle_and_one_outfit():
    for cat_id in ("hair", "outfit"):
        for gender in ("female", "male"):
            items = [i for i in CATS[cat_id]["items"] if i.get("gender") == gender]
            assert len(items) == 4, (cat_id, gender)
            assert sum(not i.get("unlock") for i in items) == 1, (cat_id, gender)


def test_every_unlock_points_to_real_lesson_quest_action_or_level():
    lesson_ids = {l["id"] for l in content.lessons()}
    for cat in CATS.values():
        for item in cat["items"]:
            for cond in item.get("unlock", []):
                kind, _, key = cond.partition(":")
                if kind == "xp":
                    assert int(key) > 0, cond
                elif kind == "lesson":
                    assert key in lesson_ids, cond
                elif kind == "quest":
                    assert content.quest(key)["id"] == key, cond
                else:
                    assert kind == "action" and key in ACTION_XP, cond


def test_free_items_save_and_survive_snapshot():
    _reset()
    r = client.put("/api/avatar", json={"persona_id": "katya", "selected": {"gender": "male", "skin": "skin_s4", "eyes": "eyes_green"}})
    assert r.status_code == 200, r.text
    sel = r.json()["selected"]
    assert sel == {**_defaults("male"), "skin": "skin_s4", "eyes": "eyes_green"}
    assert client.get("/api/avatar/katya").json()["selected"] == sel
    # в снимок для PostgreSQL попадают только коды предметов
    state = store.to_state(bank.get("katya"))
    assert state["avatar"] == {"gender": "male", "skin": "skin_s4", "eyes": "eyes_green"}
    restored = store.from_state(json.loads(json.dumps(state)))
    assert restored.avatar == state["avatar"]


def test_locked_item_is_refused_until_lesson_done():
    _reset()
    body = {"persona_id": "katya", "selected": {"hair": "hair_f1"}}
    assert client.put("/api/avatar", json=body).status_code == 403
    assert client.get("/api/avatar/katya").json()["selected"]["hair"] == _defaults("female")["hair"]

    client.post("/api/progress", json={"persona_id": "katya", "lesson_id": "spot_fraud"})
    assert "hair_f1" in client.get("/api/avatar/katya").json()["unlocked"]
    assert client.put("/api/avatar", json=body).status_code == 200
    assert client.get("/api/avatar/katya").json()["selected"]["hair"] == "hair_f1"


def test_quest_action_and_level_unlock():
    _reset()
    unlocked = lambda: set(client.get("/api/avatar/katya").json()["unlocked"])
    assert not {"hair_f4", "outfit_f1", "hc_purple"} & unlocked()
    client.post("/api/progress", json={"persona_id": "katya", "quest_id": "drop_job"})
    assert "hair_f4" in unlocked()
    client.post("/api/progress", json={"persona_id": "katya", "action": "safe_exit"})
    assert "outfit_f1" in unlocked() and "hc_purple" not in unlocked()  # 100 XP < 300 (уровень 4)
    for lesson in ("dont_share_card", "spot_fraud", "ndfl", "compound_interest", "subscriptions", "budget_503020",
                   "inflation", "invest_basics", "safe_exit"):
        client.post("/api/progress", json={"persona_id": "katya", "lesson_id": lesson})
    assert bank.get("katya").xp >= 300
    assert "hc_purple" in unlocked()


def test_hair_and_outfit_must_match_gender():
    _reset()
    for selected in ({"hair": "hair_m1"}, {"gender": "female", "outfit": "outfit_m1"}, {"gender": "male", "hair": "hair_f2"}):
        r = client.put("/api/avatar", json={"persona_id": "katya", "selected": selected})
        assert r.status_code == 400, (selected, r.status_code)
    assert bank.get("katya").avatar == {}
    r = client.put("/api/avatar", json={"persona_id": "katya", "selected": {"gender": "male", "hair": "hair_m1", "outfit": "outfit_m1"}})
    assert r.status_code == 200, r.text


def test_switching_gender_falls_back_to_that_gender_defaults():
    _reset()
    client.post("/api/progress", json={"persona_id": "katya", "lesson_id": "spot_fraud"})
    assert client.put("/api/avatar", json={"persona_id": "katya", "selected": {"hair": "hair_f1", "hair_color": "hc_natural"}}).status_code == 200
    sel = client.put("/api/avatar", json={"persona_id": "katya", "selected": {"gender": "male"}}).json()["selected"]
    assert sel["hair"] == _defaults("male")["hair"] and sel["outfit"] == _defaults("male")["outfit"]
    sel = client.put("/api/avatar", json={"persona_id": "katya", "selected": {"gender": "female"}}).json()["selected"]
    assert sel["hair"] == "hair_f1"  # прежняя причёска этого пола вернулась


def test_unknown_item_or_category_is_refused_without_change():
    _reset()
    for selected in ({"hair": "outfit_f3"}, {"hair": "hair_none"}, {"wings": "hair_f2"}):
        r = client.put("/api/avatar", json={"persona_id": "katya", "selected": selected})
        assert r.status_code == 400, (selected, r.status_code)
    for selected in ({}, {"hair": "../etc"}, {"Hair": "hair_f2"}, {"hair": "x" * 65}):
        r = client.put("/api/avatar", json={"persona_id": "katya", "selected": selected})
        assert r.status_code == 422, (selected, r.status_code)
    assert bank.get("katya").avatar == {}


def test_reset_clears_avatar():
    _reset()
    client.put("/api/avatar", json={"persona_id": "katya", "selected": {"gender": "male"}})
    _reset()
    assert client.get("/api/avatar/katya").json()["selected"] == _defaults("female")
