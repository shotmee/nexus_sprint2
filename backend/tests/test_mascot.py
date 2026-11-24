"""Маскот Снежа: content/mascot.json и файлы, которые по нему нарезаны (docs/brand/mascot/build_mascot.py).
Каждое событие ведёт на существующую эмоцию, у каждой эмоции есть картинки на сайте и в приложении, петли не больше
бюджета (~600 КБ), а карты файлов сайта и приложения совпадают с JSON — иначе после новых артов что-то потеряется."""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "content" / "mascot.json"
WEB = ROOT / "frontend" / "src" / "assets" / "mascot"
APP = ROOT / "mobile" / "assets" / "images" / "mascot"
MAPS = [ROOT / "frontend" / "src" / "components" / "snezhaAssets.ts", ROOT / "mobile" / "src" / "components" / "snezha-assets.ts"]
LIMIT = 620_000  # бюджет 600 КБ и небольшой запас на пересборку

pytestmark = pytest.mark.skipif(not WEB.exists(), reason="тесты маскота — в полном клоне репозитория, не в образе бэкенда")
CONFIG = json.loads(CONFIG_PATH.read_text(encoding="utf-8")) if CONFIG_PATH.exists() else {"emotions": {}, "events": {}}


def test_events_point_to_emotions():
    emotions = set(CONFIG["emotions"])
    assert CONFIG["events"], "нет событий"
    for event, emotion in CONFIG["events"].items():
        assert emotion in emotions, f"событие {event} ведёт на неизвестную эмоцию {emotion}"


def test_files_exist_and_fit_budget():
    for name, em in CONFIG["emotions"].items():
        assert em["crop"] in ("body", "sit", "head"), name
        for folder in (WEB, APP):
            assert (folder / f"{name}.png").is_file(), f"нет {folder.name}/{name}.png"
            anim = folder / f"{name}.webp"
            if em.get("static"):
                assert not anim.exists(), f"{name} статичная, анимации быть не должно"
            else:
                assert anim.is_file(), f"нет {folder.name}/{name}.webp"
                assert anim.stat().st_size <= LIMIT, f"{name}.webp больше бюджета: {anim.stat().st_size} Б"
        assert (WEB / f"{name}.png").read_bytes() == (APP / f"{name}.png").read_bytes(), f"{name}.png на сайте и в приложении разные"


def test_maps_match_config():
    for path in MAPS:
        text = path.read_text(encoding="utf-8")
        listed = set(re.findall(r"^  (\w+): \{ title:", text, re.M))
        assert listed == set(CONFIG["emotions"]), f"{path.name}: эмоции не совпадают с content/mascot.json — запустите build_mascot.py"
        events = dict(re.findall(r"^  (\w+): '(\w+)',$", text, re.M))
        assert events == CONFIG["events"], f"{path.name}: события не совпадают с content/mascot.json — запустите build_mascot.py"
