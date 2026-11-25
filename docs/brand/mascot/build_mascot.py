"""Снежа для сайта и приложения: клипы команды на зелёном фоне → анимированные WebP с прозрачностью и статичные PNG.

    python docs/brand/mascot/build_mascot.py [папка_с_клипами] [--qa папка]
    python docs/brand/mascot/build_mascot.py --maps     # только карты файлов из уже нарезанных WebP/PNG (без клипов)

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
    bust — по пояс (верх холста body до доли bust_cut его высоты): там, где мало места, Снежа крупнее, а нижний
    срез прячется за краем окна или карточки; кнопка помощницы и чат — статичная иконка, не отсюда;
 4. WebP: lossy с отдельным качеством прозрачности, до ~600 КБ на петлю — 24 к/с, если не влезает, то 20 или 16 к/с
    (размер почти целиком определяется числом кадров: ~8–10 КБ на кадр); PNG — первый кадр петли.

Пишет frontend/src/assets/mascot/, mobile/assets/images/mascot/ и карты файлов frontend/src/components/snezhaAssets.ts,
mobile/src/components/snezha-assets.ts (эмоции, события, тайминги — из content/mascot.json).
--qa: контакт-листы на светлом и тёмном фоне для проверки глазами перед коммитом.
У «по пояс» в картах есть cx — где по ширине кадра голова Снежи (0…1, по статичному кадру): у «радости» и «праздника»
холст широкий (шарф и руки улетают вбок), и в круглом медальоне центрировать надо по голове, а не по холсту.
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
MAPS_ONLY = "--maps" in args
if MAPS_ONLY:
    args.remove("--maps")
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
BUST_H = 320            # высота холста «по пояс», px (на экране до ~160 px при плотности 2×)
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


def head_cx(img: Image.Image) -> float:
    """Центр головы по ширине кадра, 0…1: средняя по непрозрачности колонка верхней трети фигуры."""
    a = np.asarray(img.getchannel("A"), dtype=np.float64) / 255
    rows = np.nonzero((a > 0.3).any(1))[0]
    top = rows[0]
    band = a[top:top + max(1, int((rows[-1] - top) * 0.35))]
    w = band.sum(0)
    return round(float((w * np.arange(a.shape[1])).sum() / w.sum() / a.shape[1]), 4)


def webp_ms(path: Path) -> int:
    """Длительность петли WebP, мс (её могли сохранить с 20 или 16 к/с)."""
    im = Image.open(path)
    total = 0
    for k in range(im.n_frames):
        im.seek(k)
        im.load()  # длительность кадра Pillow знает только после загрузки кадра
        total += im.info.get("duration", 0)
    return total


def maps_from_files() -> None:
    """Карты по уже нарезанным файлам (frontend/src/assets/mascot) — когда меняется только код карт, клипы не нужны."""
    meta = {}
    for name, em in CONFIG["emotions"].items():
        for file, crop in [(name, em["crop"])] + ([(f"{name}_bust", "bust")] if em.get("bust") else []):
            still = Image.open(WEB / f"{file}.png").convert("RGBA")
            frames = 1 if em.get("static") else round(webp_ms(WEB / f"{file}.webp") * FPS / 1000)  # в кадрах 24 к/с, как в main
            meta[file] = {"w": still.width, "h": still.height, "frames": frames, "crop": crop, "cx": head_cx(still)}
    write_maps(meta)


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

    # По пояс: верх холста body до доли bust_cut его высоты — масштаб у всех эмоций один, а ширина своя у каждой
    # (только то, что есть выше среза в её петле: шарф и руки у разных эмоций уходят в стороны по-разному)
    bx0, by0, bx1, by1 = canvases["body"][0]
    cut = int(by0 + CONFIG["bust_cut"] * (by1 - by0))
    m = int((cut - by0) * 0.04)
    for n, f in keyed.items():
        if emotions[n].get("bust"):
            band = f[:, max(by0, 0):cut, :, 3].max(0) > 0.3
            xs = np.nonzero(band.any(0))[0]
            box = (int(xs.min() - m), by0, int(xs.max() + 1 + m), cut)
            size = (round(BUST_H * (box[2] - box[0]) / (box[3] - box[1]) / 2) * 2, BUST_H)
            canvases[f"bust:{n}"] = (box, size)
            print(f"Холст {n}_bust: {box} -> {size}")

    WEB.mkdir(parents=True, exist_ok=True)
    APP.mkdir(parents=True, exist_ok=True)
    # Старые файлы эмоций убираем: эмоцию могли переименовать или удалить из content/mascot.json
    for folder in (WEB, APP):
        for old in folder.iterdir():
            if old.suffix in (".webp", ".png"):
                old.unlink()

    meta = {}
    sheets = {}
    for name, em in emotions.items():
        variants = [(name, em["crop"])] + ([(f"{name}_bust", "bust")] if em.get("bust") else [])
        for file, crop in variants:
            box, size = canvases[f"bust:{name}" if crop == "bust" else crop]
            imgs = to_images(keyed[name], box, size)
            still = save_png(imgs[0], WEB / f"{file}.png")
            anim = None
            if not em.get("static"):
                anim, fps, q = save_webp(imgs, WEB / f"{file}.webp")
            # Длина петли — по сохранённому WebP (при 20 или 16 к/с она чуть другая), как и в maps_from_files
            frames = round(webp_ms(WEB / f"{file}.webp") * FPS / 1000) if anim else len(imgs)
            meta[file] = {"w": size[0], "h": size[1], "frames": frames, "crop": crop, "cx": head_cx(imgs[0])}
            sheets[file] = imgs
            how = f"{fps} к/с, q{q}" if anim else "статично"
            print(f"  {file:15s} {crop:4s} {len(imgs):3d} кадров  webp {anim or 0:>7,} Б ({how})  png {still:>7,} Б")
            if anim and anim > LIMIT:
                print(f"  ! {file}: петля больше {LIMIT:,} Б")
    for p in WEB.iterdir():
        shutil.copy2(p, APP / p.name)
    # Статичные страницы, где React ещё не загрузился: вход на стенд (frontend/public/login.html, открыт без входа —
    # nginx отдаёт эти файлы без входа, frontend/gen_nginx.py) и заставки загрузки сайта и веб-версии приложения
    # (index.html). Файлы Снежи по пояс лежат рядом под своими именами
    public = {
        "login-snezha": ("login", [ROOT / "frontend" / "public"]),
        "loader-snezha": ("loading", [ROOT / "frontend" / "public", ROOT / "mobile" / "public"]),
    }
    for name, (event, folders) in public.items():
        for folder in folders:
            for ext in ("webp", "png"):
                shutil.copy2(WEB / f"{CONFIG['events'][event]}_bust.{ext}", folder / f"{name}.{ext}")
    write_maps(meta)
    if QA:
        qa_sheets(sheets)


def write_maps(meta: dict) -> None:
    emotions, events, timing = CONFIG["emotions"], CONFIG["events"], CONFIG["timing"]
    aspect = {}
    for m in meta.values():
        if m["crop"] != "bust":
            aspect.setdefault(m["crop"], round(m["w"] / m["h"], 4))
    note = "// Сгенерировано docs/brand/mascot/build_mascot.py из content/mascot.json — руками не править.\n"
    web = [note]
    app = [note]
    for file in meta:
        var = file.replace("_bust", "Bust")
        web.append(f"import {var}Still from '../assets/mascot/{file}.png'\n")
        if not emotions[file.replace("_bust", "")].get("static"):
            web.append(f"import {var}Anim from '../assets/mascot/{file}.webp'\n")
    common = (
        f"\nexport const SNEZHA_NAME = {json.dumps(CONFIG['name'], ensure_ascii=False)}\n"
        f"export const SNEZHA_TIMING = {json.dumps(timing)} as const\n"
        "// Пропорции холстов (ширина / высота): body — стоя, общий для этих эмоций; sit — сидя. У «по пояс» — своя у каждой эмоции\n"
        f"export const SNEZHA_ASPECT = {json.dumps(aspect)} as const\n"
    )
    web.append(common)
    app.append(common)
    web.append("\nexport const SNEZHA_EMOTIONS = {\n")
    app.append("\nexport const SNEZHA_EMOTIONS = {\n")
    req = lambda f: f"require('../../assets/images/mascot/{f}')"  # noqa: E731
    for n, em in emotions.items():
        title = json.dumps(em["title"], ensure_ascii=False)
        ms = 0 if em.get("static") else round(meta[n]["frames"] / FPS * 1000)  # длительность петли
        static = em.get("static")
        w_anim = "null" if static else f"{n}Anim"
        a_anim = "null" if static else req(f"{n}.webp")
        if em.get("bust"):
            b = meta[f"{n}_bust"]
            ba = round(b["w"] / b["h"], 4)
            w_bust = f"{{ anim: {n}BustAnim as string, still: {n}BustStill as string, aspect: {ba}, cx: {b['cx']} }}"
            a_bust = f"{{ anim: {req(n + '_bust.webp')} as number, still: {req(n + '_bust.png')} as number, aspect: {ba}, cx: {b['cx']} }}"
        else:
            w_bust = a_bust = "null"
        web.append(f"  {n}: {{ title: {title}, crop: '{em['crop']}', ms: {ms}, anim: {w_anim} as string | null, still: {n}Still as string, bust: {w_bust} as {{ anim: string; still: string; aspect: number; cx: number }} | null }},\n")
        app.append(f"  {n}: {{ title: {title}, crop: '{em['crop']}', ms: {ms}, anim: {a_anim} as number | null, still: {req(n + '.png')} as number, bust: {a_bust} as {{ anim: number; still: number; aspect: number; cx: number }} | null }},\n")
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
    maps_from_files() if MAPS_ONLY else main()
