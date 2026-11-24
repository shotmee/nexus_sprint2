"""Снежа для сайта и приложения: клипы команды на зелёном фоне → анимированные WebP с прозрачностью и статичные PNG.

    python docs/brand/mascot/build_mascot.py [папка_с_клипами] [--qa папка]

По умолчанию клипы берутся из ../mascot/animations/on_green_background рядом с репозиторием (в git их нет:
1280×720, 24 к/с, 10 с, статичная камера). Что резать, решает content/mascot.json: у каждой эмоции source —
клип и отрезок петли (from…to, секунды; концы отрезка почти совпадают, чтобы петля шла без рывка).

Шаги для каждой эмоции:
 1. кадры отрезка; хвост петли (последние 4 кадра) плавно сводится к кадрам перед началом — шов не виден;
 2. ключ по зелёному: прозрачность — по доле фона в пикселе (см. key: два признака, второй ловит бирюзовую смесь
    синего с зелёным); цвет края очищается от фона (из смеси C = a·F + (1 − a)·B вычитается доля фона), остаток
    отсвета срезается — персонаж белый с синим, своего зелёного у него нет;
 3. crop body — общий холст для всех эмоций стоя (рамка, в которую влезают все эти клипы), чтобы при смене эмоции
    Снежа не прыгала и не меняла размер; sit — свой холст для сидячей позы (она снята крупнее и шире);
    head — квадрат вокруг головы (по верхушке силуэта);
 4. WebP: lossy с отдельным качеством прозрачности, до ~600 КБ на петлю — 24 к/с, если не влезает, то 20 или 16 к/с
    (размер почти целиком определяется числом кадров: ~8–10 КБ на кадр); PNG — первый кадр петли.

Пишет frontend/src/assets/mascot/, mobile/assets/images/mascot/ и карты файлов frontend/src/components/snezhaAssets.ts,
mobile/src/components/snezha-assets.ts (эмоции, события, тайминги — из content/mascot.json).
--qa: контакт-листы на светлом и тёмном фоне для проверки глазами перед коммитом.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
args = [a for a in sys.argv[1:]]
QA = None
if "--qa" in args:
    k = args.index("--qa")
    QA = Path(args[k + 1])
    del args[k:k + 2]
SRC = Path(args[0]) if args else ROOT.parent / "mascot" / "animations" / "on_green_background"
CONFIG = json.loads((ROOT / "content" / "mascot.json").read_text(encoding="utf-8"))
WEB = ROOT / "frontend" / "src" / "assets" / "mascot"
APP = ROOT / "mobile" / "assets" / "images" / "mascot"
FPS = 24
SEAM = 4                # кадров в сведении шва
CANVAS_H = {"body": 360, "sit": 280}  # высота холстов, px (на экране до ~180 и ~140 px при плотности 2×)
HEAD = 112              # сторона квадрата головы, px (кнопка 52 px при 2× → 104)
LIMIT = 600_000         # бюджет на одну петлю, байт
KEY_LO, KEY_HI = 0.12, 0.75  # доля фона в пикселе: ниже — непрозрачно, выше — совсем прозрачно
GR_OWN = 0.08               # «зелёный минус красный» у самой Снежи (ультрамарин чуть зеленее красного)


def read_frames(clip: Path, t0: float, t1: float) -> np.ndarray:
    """Кадры [t0 − SEAM кадров, t1) в RGB uint8 — запас слева нужен для сведения шва."""
    start = max(0.0, t0 - SEAM / FPS)
    n = max(1, round((t1 - start) * FPS))
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{start:.4f}", "-i", str(clip), "-frames:v", str(n),
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True).stdout
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                            "-of", "csv=p=0", str(clip)], capture_output=True, text=True, check=True).stdout
    w, h = map(int, probe.strip().split(","))
    f = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
    lead = round((t0 - start) * FPS)
    return f, lead


def background(rgb: np.ndarray) -> np.ndarray:
    """Цвет фона клипа: медиана явно зелёных пикселей первого кадра."""
    f = rgb.reshape(-1, 3).astype(np.float32) / 255
    green = f[:, 1] - np.maximum(f[:, 0], f[:, 2]) > 0.15
    return np.median(f[green], axis=0)


def key(rgb: np.ndarray, bg: np.ndarray) -> np.ndarray:
    """RGB uint8 → RGBA float 0..1: прозрачность по доле зелёного фона в пикселе, цвет края очищен от фона.

    Доля фона — по двум признакам: «зелёный минус max(красный, синий)» (чистый фон) и «зелёный минус красный»
    (смесь синего с зелёным: синий у неё высокий, и первый признак её не видит — отсюда бирюзовая кайма у шарфа
    и искр). У самой Снежи (белый и ультрамарин) оба признака около нуля. Пиксель края — смесь C = a·F + (1 − a)·B;
    зная долю фона и цвет фона B, восстанавливаем F = (C − (1 − a)·B) / a."""
    f = rgb.astype(np.float32) / 255
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    s1 = g - np.maximum(r, b)
    s2 = g - r - GR_OWN
    bg1 = bg[1] - max(bg[0], bg[2])
    bg2 = bg[1] - bg[0] - GR_OWN
    share = np.maximum(np.clip(s1 / bg1, 0, 1), np.clip(s2 / bg2, 0, 1))
    a = 1 - np.clip((share - KEY_LO) / (KEY_HI - KEY_LO), 0, 1)
    a[a < 0.04] = 0
    a[a > 0.97] = 1
    fg = (f - share[..., None] * bg) / np.maximum(1 - share[..., None], 0.2)
    fg = np.clip(fg, 0, 1)
    # остаток отсвета: зелёный не выше max(красный, синий)
    fg[..., 1] = np.minimum(fg[..., 1], np.maximum(fg[..., 0], fg[..., 2]) + 0.02)
    return np.dstack([fg, a])


def loop_frames(name: str, em: dict) -> np.ndarray:
    s = em["source"]
    frames, lead = read_frames(SRC / s["clip"], s["from"], s["to"] if s["to"] > s["from"] else s["from"] + 1 / FPS)
    bg = background(frames[0])
    body = frames[lead:]
    if em.get("static"):
        return np.stack([key(body[0], bg)])
    body = body.astype(np.float32)
    if lead >= SEAM and len(body) > SEAM * 3:
        pre = frames[lead - SEAM:lead].astype(np.float32)
        for k in range(SEAM):
            w = (k + 1) / (SEAM + 1)
            body[-SEAM + k] = body[-SEAM + k] * (1 - w) + pre[k] * w
    return np.stack([key(np.clip(fr, 0, 255).astype(np.uint8), bg) for fr in body])


def bbox(alpha: np.ndarray, thr: float = 0.3) -> tuple[int, int, int, int]:
    ys, xs = np.nonzero(alpha > thr)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def head_box(frames: np.ndarray) -> tuple[int, int, int, int]:
    """Квадрат вокруг головы: от верхушки ушей вниз на ширину головы; общий для всех кадров петли."""
    boxes = []
    for fr in frames:
        a = fr[..., 3] > 0.5
        ys, xs = np.nonzero(a)
        top = ys.min()
        # ширина головы — по строкам чуть ниже ушей (уши уже головы)
        band = a[top + 40:top + 110]
        cols = np.nonzero(band.any(0))[0]
        x0, x1 = cols.min(), cols.max() + 1
        boxes.append((x0, top, x1))
    x0 = min(b[0] for b in boxes)
    x1 = max(b[2] for b in boxes)
    top = min(b[1] for b in boxes)
    side = int((x1 - x0) * 1.12)
    cx = (x0 + x1) // 2
    return cx - side // 2, top - 6, cx - side // 2 + side, top - 6 + side


def to_images(frames: np.ndarray, box, size) -> list[Image.Image]:
    x0, y0, x1, y1 = box
    out = []
    for fr in frames:
        h, w = fr.shape[:2]
        pad = np.zeros((y1 - y0, x1 - x0, 4), np.float32)
        sx0, sy0, sx1, sy1 = max(x0, 0), max(y0, 0), min(x1, w), min(y1, h)
        pad[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] = fr[sy0:sy1, sx0:sx1]
        # premultiplied → уменьшение без тёмной каймы → обратно
        pm = pad.copy()
        pm[..., :3] *= pm[..., 3:4]
        img = Image.fromarray((pm * 255 + 0.5).astype(np.uint8), "RGBA").resize(size, Image.LANCZOS)
        a = np.asarray(img).astype(np.float32)
        al = a[..., 3:4] / 255
        rgb = np.where(al > 0, a[..., :3] / np.maximum(al, 1e-6), 0)
        out.append(Image.fromarray(np.dstack([np.clip(rgb, 0, 255), a[..., 3:4]]).astype(np.uint8), "RGBA"))
    return out


def save_webp(images: list[Image.Image], path: Path) -> tuple[int, int, int]:
    """Лучшее, что влезает в бюджет: сначала 24 к/с со снижением качества, потом 20 и 16 к/с (кадры прореживаются
    равномерно, длительность петли та же). Возвращает (байты, к/с, качество)."""
    for fps in (FPS, 20, 16):
        idx = np.round(np.arange(0, len(images), FPS / fps)).astype(int)
        frames = [images[i] for i in idx[idx < len(images)]]
        for q, aq in ((78, 80), (66, 60), (56, 45)):
            frames[0].save(path, "WEBP", save_all=True, append_images=frames[1:], duration=round(1000 / fps), loop=0,
                           quality=q, alpha_quality=aq, method=6, minimize_size=True)
            size = path.stat().st_size
            if size <= LIMIT:
                return size, fps, q
    return size, fps, q


def save_png(img: Image.Image, path: Path) -> int:
    img.save(path, "PNG", optimize=True)
    return path.stat().st_size


def main() -> None:
    emotions = CONFIG["emotions"]
    print("Кадры и ключ…")
    keyed = {name: loop_frames(name, em) for name, em in emotions.items()}

    # Общий холст на группу: body (стоя) и sit (сидя, снята крупнее) — рамка, в которую помещаются все её эмоции
    canvases = {}
    for group, height in CANVAS_H.items():
        boxes = [bbox(f[..., 3].max(0)) for n, f in keyed.items() if emotions[n]["crop"] == group]
        if not boxes:
            continue
        x0 = min(b[0] for b in boxes); y0 = min(b[1] for b in boxes)
        x1 = max(b[2] for b in boxes); y1 = max(b[3] for b in boxes)
        m = int((y1 - y0) * 0.03)
        box = (int(x0 - m), int(y0 - m), int(x1 + m), int(y1 + m))
        size = (round(height * (box[2] - box[0]) / (box[3] - box[1]) / 2) * 2, height)
        canvases[group] = (box, size)
        print(f"Холст {group}: {box} -> {size}")

    WEB.mkdir(parents=True, exist_ok=True)
    APP.mkdir(parents=True, exist_ok=True)
    # Старые файлы эмоций убираем (эмоцию могли переименовать); snezha.webp — портрет из icon_snezha, его не трогаем
    for folder in (WEB, APP):
        for old in folder.iterdir():
            if old.suffix in (".webp", ".png") and old.stem != "snezha":
                old.unlink()

    meta = {}
    sheets = {}
    for name, em in emotions.items():
        frames = keyed[name]
        if em["crop"] == "head":
            box = head_box(frames)
            size = (HEAD, HEAD)
        else:
            box, size = canvases[em["crop"]]
        imgs = to_images(frames, box, size)
        still = save_png(imgs[0], WEB / f"{name}.png")
        anim = None
        if not em.get("static"):
            anim, fps, q = save_webp(imgs, WEB / f"{name}.webp")
        meta[name] = {"w": size[0], "h": size[1], "frames": len(imgs)}
        sheets[name] = imgs
        how = f"{fps} к/с, q{q}" if anim else "статично"
        print(f"  {name:10s} {em['crop']:4s} {len(imgs):3d} кадров  webp {anim or 0:>7,} Б ({how})  png {still:>7,} Б")
        if anim and anim > LIMIT:
            print(f"  ! {name}: петля больше {LIMIT:,} Б")
    for p in WEB.iterdir():
        if p.stem != "snezha":
            shutil.copy2(p, APP / p.name)
    write_maps(meta)
    if QA:
        qa_sheets(sheets)


def write_maps(meta: dict) -> None:
    emotions, events, timing = CONFIG["emotions"], CONFIG["events"], CONFIG["timing"]
    aspect = {}
    for n, m in meta.items():
        aspect.setdefault(emotions[n]["crop"], round(m["w"] / m["h"], 4))
    note = "// Сгенерировано docs/brand/mascot/build_mascot.py из content/mascot.json — руками не править.\n"
    web = [note]
    app = [note]
    for n, em in emotions.items():
        web.append(f"import {n}Still from '../assets/mascot/{n}.png'\n")
        if not em.get("static"):
            web.append(f"import {n}Anim from '../assets/mascot/{n}.webp'\n")
    common = (
        f"\nexport const SNEZHA_NAME = {json.dumps(CONFIG['name'], ensure_ascii=False)}\n"
        f"export const SNEZHA_TIMING = {json.dumps(timing)} as const\n"
        f"export const SNEZHA_STILL_BELOW = {CONFIG['still_below_px']}\n"
        "// Пропорции холстов (ширина / высота): body — стоя, общий для этих эмоций; sit — сидя; head — голова\n"
        f"export const SNEZHA_ASPECT = {json.dumps(aspect)} as const\n"
    )
    web.append(common)
    app.append(common)
    web.append("\nexport const SNEZHA_EMOTIONS = {\n")
    app.append("\nexport const SNEZHA_EMOTIONS = {\n")
    for n, em in emotions.items():
        anim_w = f"{n}Anim" if not em.get("static") else "null"
        anim_a = f"require('../../assets/images/mascot/{n}.webp')" if not em.get("static") else "null"
        title = json.dumps(em["title"], ensure_ascii=False)
        ms = 0 if em.get("static") else round(meta[n]["frames"] / FPS * 1000)  # длительность петли
        web.append(f"  {n}: {{ title: {title}, crop: '{em['crop']}', ms: {ms}, anim: {anim_w} as string | null, still: {n}Still as string }},\n")
        app.append(f"  {n}: {{ title: {title}, crop: '{em['crop']}', ms: {ms}, anim: {anim_a} as number | null, still: require('../../assets/images/mascot/{n}.png') as number }},\n")
    tail = "} as const\n\nexport type SnezhaEmotion = keyof typeof SNEZHA_EMOTIONS\n\n// Событие продукта → эмоция\nexport const SNEZHA_EVENTS = {\n"
    tail += "".join(f"  {e}: '{v}',\n" for e, v in events.items())
    tail += "} as const satisfies Record<string, SnezhaEmotion>\n\nexport type SnezhaEvent = keyof typeof SNEZHA_EVENTS\n"
    web.append(tail)
    app.append(tail)
    (ROOT / "frontend" / "src" / "components" / "snezhaAssets.ts").write_text("".join(web), encoding="utf-8", newline="\n")
    (ROOT / "mobile" / "src" / "components" / "snezha-assets.ts").write_text("".join(app), encoding="utf-8", newline="\n")
    print("Карты: frontend/src/components/snezhaAssets.ts, mobile/src/components/snezha-assets.ts")


def qa_sheets(sheets: dict) -> None:
    QA.mkdir(parents=True, exist_ok=True)
    for bg_name, bg in (("light", (245, 246, 250)), ("dark", (22, 23, 29))):
        rows = []
        for name, imgs in sheets.items():
            pick = imgs[:: max(1, len(imgs) // 8)][:8]
            w, h = pick[0].size
            row = Image.new("RGB", (w * 8, h), bg)
            for k, im in enumerate(pick):
                row.paste(im, (k * w, 0), im)
            rows.append(row)
        W = max(r.width for r in rows)
        sheet = Image.new("RGB", (W, sum(r.height for r in rows)), bg)
        y = 0
        for r in rows:
            sheet.paste(r, (0, y))
            y += r.height
        sheet.save(QA / f"qa_{bg_name}.png")
    print(f"QA: {QA}")


if __name__ == "__main__":
    main()
