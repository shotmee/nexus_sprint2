"""Слои аватара из рендеров команды: тело по оттенку кожи, глаза, причёски в разных цветах, одежда.

    <python с torch> docs/brand/avatar/segment_avatars.py              # 1) разметка моделью: волосы и одежда → avatars/_masks
    python docs/brand/avatar/build_avatar.py [папка_с_рендерами]     # 2) слои; по умолчанию ../avatars рядом с репозиторием

Причёски и одежда вырезаются по разметке модели (segment_avatars.py): сплошные, без дыр, кремовое не путается с кожей.
Нет разметки — запасной путь по разнице с базой (ниже), он грубее: дыры у висков, пятна на светлой одежде.

Исходники (не в репозитории, 2048×2048, белый фон) — `avatars/female|male/`: base_<пол>.jpg (лысая фигура в майке
и шортах), <пол>_hair1…4 (база + причёска), <пол>_outfit1…4 (база + одежда), <пол>_skintone1…4 (база в другом
оттенке кожи). Все варианты совпадают с базой по положению, поэтому слой = то, чем вариант отличается от базы:
 - тело — вся фигура варианта кожи (фон убран);
 - причёска и одежда — пиксели, которые отличаются от базы, плюс то, что вышло за силуэт базы;
 - глаза — радужка по маске из базы; у вариантов кожи радужка уже своего цвета (янтарь, зелёный, голубой),
   серые и фиолетовые получаем из голубых;
 - цвета волос — перекраска причёски градиентом по яркости (тени и блики сохраняются).
Порядок сборки: тело → глаза → одежда → причёска (frontend/src/components/Avatar.tsx, mobile/src/components/avatar-view.tsx).

Пишет WebP с прозрачностью в frontend/src/assets/avatar/ и mobile/assets/images/avatar/ и карту слоёв (где лежит
каждый слой на общем холсте) в frontend/src/components/avatarLayers.ts и mobile/src/components/avatar-layers.ts.
"""
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[3]
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "avatars"
WEB = ROOT / "frontend" / "src" / "assets" / "avatar"
APP = ROOT / "mobile" / "assets" / "images" / "avatar"
SCALE = 0.4  # 2048 → 819: голова ~130 px — хватает и для конструктора, и для кружка в шапке

# Оттенки кожи: код слоя → файл варианта (от светлого к тёмному; s2 — база)
SKINS = {"s1": "{g}_skintone2", "s2": "base_{g}", "s3": "{g}_skintone1", "s4": "{g}_skintone3", "s5": "{g}_skintone4"}
# Глаза: код → откуда взять радужку (вариант кожи) и как перекрасить
EYES = {"brown": "base_{g}", "amber": "{g}_skintone1", "green": "{g}_skintone3", "blue": "{g}_skintone4",
        "gray": "{g}_skintone4", "violet": "{g}_skintone4"}
# Цвета волос: тень, середина, блик
HAIR_COLORS = {
    "black": [(12, 12, 16), (38, 38, 46), (96, 96, 108)],
    "brown": [(26, 15, 9), (80, 48, 28), (156, 106, 70)],
    "red": [(70, 22, 8), (178, 72, 28), (246, 156, 96)],
    "blonde": [(104, 76, 38), (204, 164, 100), (250, 230, 176)],
    "silver": [(104, 112, 130), (196, 203, 218), (252, 253, 255)],
    "blue": [(14, 20, 110), (43, 60, 255), (156, 170, 255)],
    "pink": [(110, 20, 64), (226, 86, 146), (255, 194, 218)],
    "purple": [(40, 16, 96), (124, 62, 240), (208, 176, 255)],
    "teal": [(4, 70, 74), (18, 168, 160), (156, 242, 228)],
}
NECK_Y = 520  # ниже — одежда, выше — голова (в координатах 2048)
HAIR_MAX_Y = 1250  # длинные волосы спускаются до груди


def load_g(g: str, pattern: str) -> np.ndarray:
    return np.asarray(Image.open(SRC / g / f"{pattern.format(g=g)}.jpg").convert("RGB"))


def figure_alpha(img: np.ndarray) -> np.ndarray:
    """Фигура без белого фона: фон — почти белые пиксели, связанные с краем картинки. Край — мягкий."""
    mn = img.min(-1)
    white = mn >= 236
    lab, _ = ndimage.label(white)
    border = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    bg = np.isin(lab, border[border > 0])
    fig = ~bg
    fig = ndimage.binary_opening(fig, iterations=1)
    lab2, n = ndimage.label(fig)
    if n > 1:  # мелкие пятна на фоне (тень, шум) — не фигура
        sizes = ndimage.sum(fig, lab2, range(1, n + 1))
        fig = np.isin(lab2, 1 + np.where(sizes >= 1500)[0])
    dist = ndimage.distance_transform_edt(fig)
    a = fig.astype(float)
    edge = fig & (dist <= 2.5)
    a[edge] = np.clip((252.0 - mn[edge]) / 40.0, 0.15, 1.0)
    return a


def decontaminate(img: np.ndarray, a: np.ndarray) -> np.ndarray:
    """На краях цвет смешан с белым фоном — убираем белый, чтобы не было светлой каймы на тёмной теме."""
    f = img.astype(float)
    aa = np.maximum(a, 1e-3)[..., None]
    out = (f - (1 - a)[..., None] * 255.0) / aa
    return np.clip(np.where(a[..., None] < 0.999, out, f), 0, 255).astype(np.float32)


def diff_layer(var: np.ndarray, base: np.ndarray, base_fig: np.ndarray, y0: int, y1: int, thr: float) -> np.ndarray:
    """Альфа слоя: внутри силуэта базы — где вариант заметно отличается; снаружи — фигура варианта."""
    bv = cv2.GaussianBlur(var.astype(np.float32), (0, 0), 1.6)
    bb = cv2.GaussianBlur(base.astype(np.float32), (0, 0), 1.6)
    d = np.abs(bv - bb).max(-1)
    inside = np.clip((d - thr) / 36.0, 0, 1)
    var_fig = figure_alpha(var)
    a = np.where(base_fig > 0.5, inside, var_fig)
    rows = np.zeros_like(a)
    rows[y0:y1] = 1
    a *= rows
    # мелкие пятна (шум сжатия, тени) — прочь
    m = a > 0.5
    lab, n = ndimage.label(m)
    if n:
        sizes = ndimage.sum(m, lab, range(1, n + 1))
        keep = np.isin(lab, 1 + np.where(sizes >= 600)[0])
        a = np.where(ndimage.binary_dilation(keep, iterations=3), a, 0)
    return a.astype(np.float32)


def fill_small_holes(a: np.ndarray, max_area: int, y1: int = 2048) -> np.ndarray:
    """Дырки внутри вещи или причёски (кремовый свитер похож по цвету на светлую кожу базы и «не отличается» от неё)
    заливаем: вещь сплошная. Большие дырки (лицо в обрамлении волос) не трогаем."""
    m = ndimage.binary_closing(a > 0.5, iterations=2)
    holes = ndimage.binary_fill_holes(m) & ~m
    lab, n = ndimage.label(holes)
    if not n:
        return a
    sizes = ndimage.sum(holes, lab, range(1, n + 1))
    small = np.isin(lab, 1 + np.where(sizes < max_area)[0])
    small[y1:] = False
    return np.where(small, 1.0, a).astype(np.float32)


def keep_attached_to_head(a: np.ndarray) -> np.ndarray:
    """Волосы растут от головы: куски слоя ниже шеи, не связанные с головой (перерисованная майка), — прочь."""
    m = a > 0.3
    lab, n = ndimage.label(m)
    if not n:
        return a
    head = np.unique(lab[:NECK_Y][lab[:NECK_Y] > 0])
    keep = ndimage.binary_dilation(np.isin(lab, head), iterations=3)
    return np.where(keep, a, 0).astype(np.float32)


def to_lab(img: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32) * [100 / 255, 1, 1] - [0, 128, 128]


def skin_centers(base: np.ndarray) -> np.ndarray:
    """Цвета кожи базы (лоб, щёки, шея, руки, ноги) — 8 центров в Lab."""
    B = to_lab(base)
    s = np.concatenate([B[200:300, 960:1090].reshape(-1, 3), B[420:470, 900:960].reshape(-1, 3), B[540:580, 990:1060].reshape(-1, 3),
                        B[1100:1300, 790:830].reshape(-1, 3), B[1500:1700, 930:990].reshape(-1, 3)])
    s = s[(s[:, 0] < 96) & (np.hypot(s[:, 1], s[:, 2]) > 5)]
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5)
    cv2.setRNGSeed(7)
    return cv2.kmeans(s.astype(np.float32), 8, None, crit, 3, cv2.KMEANS_PP_CENTERS)[2]


def skin_like(img: np.ndarray, centers: np.ndarray, region: tuple[int, int, int, int]) -> np.ndarray:
    """Пиксели цвета кожи (ΔE < 10 до кожи базы) в прямоугольнике y0, y1, x0, x1."""
    y0, y1, x0, x1 = region
    out = np.zeros(img.shape[:2], bool)
    L = to_lab(img[y0:y1, x0:x1]).reshape(-1, 1, 3)
    out[y0:y1, x0:x1] = (np.sqrt(((L - centers[None]) ** 2).sum(-1)).min(1) < 10).reshape(y1 - y0, x1 - x0)
    return out


def same_skin(var: np.ndarray, base: np.ndarray, centers: np.ndarray, y0: int, y1: int, max_dl: float = 100) -> np.ndarray:
    """Пиксели, где у варианта видна кожа того же оттенка, что у базы в этой же точке (свет может отличаться):
    это не причёска и не одежда, а кожа базы — на другом оттенке кожи она дала бы светлое пятно."""
    out = np.zeros(var.shape[:2], bool)
    lv, lb = to_lab(var[y0:y1]), to_lab(base[y0:y1])
    like = np.sqrt(((lv.reshape(-1, 1, 3) - centers[None]) ** 2).sum(-1)).min(1).reshape(lv.shape[:2]) < 10
    out[y0:y1] = like & (np.abs(lv[..., 1] - lb[..., 1]) < 6) & (np.abs(lv[..., 2] - lb[..., 2]) < 8) & (np.abs(lv[..., 0] - lb[..., 0]) < max_dl)
    return out


def near_white(img: np.ndarray, y0: int) -> np.ndarray:
    """Почти белые бесцветные пиксели ниже y0 — перерисованная майка, а не волосы."""
    out = np.zeros(img.shape[:2], bool)
    lab = to_lab(img[y0:])
    out[y0:] = (lab[..., 0] > 78) & (np.hypot(lab[..., 1], lab[..., 2]) < 10)
    return out


def face_zone() -> np.ndarray:
    """Лицо от бровей до подбородка: здесь причёски нет, только кожа базы (кроме чёлки выше бровей)."""
    yy, xx = np.mgrid[0:2048, 0:2048]
    e = ((xx - 1024) / 170.0) ** 2 + ((yy - 432) / 120.0) ** 2
    return np.clip((1.15 - e) / 0.3, 0, 1).astype(np.float32)  # 1 внутри, мягкий край


def head_shift(var: np.ndarray, base: np.ndarray) -> tuple[int, int] | None:
    """Если Gemini сдвинул голову (как у кудрей парня) — на сколько: по глазам, носу и рту базы."""
    gb = cv2.cvtColor(base, cv2.COLOR_RGB2GRAY)
    gv = cv2.cvtColor(var, cv2.COLOR_RGB2GRAY)
    r = cv2.matchTemplate(gv[260:580, 800:1250], gb[340:500, 880:1170], cv2.TM_CCOEFF_NORMED)
    _, score, _, (lx, ly) = cv2.minMaxLoc(r)
    dx, dy = lx + 800 - 880, ly + 260 - 340
    if score < 0.9 or (abs(dx) < 3 and abs(dy) < 3):
        return None
    print(f"  голова сдвинута на ({dx:+d}, {dy:+d}) — выравниваю по базе")
    return dx, dy


def move_head(arr: np.ndarray, shift: tuple[int, int] | None, below: np.ndarray | float) -> np.ndarray:
    """Сдвинуть голову на место базы; ниже шеи — как у базы (тело у варианта и так на месте)."""
    if shift is None:
        return arr
    m = np.float32([[1, 0, -shift[0]], [0, 1, -shift[1]]])
    moved = cv2.warpAffine(arr, m, (2048, 2048), borderValue=(255, 255, 255) if arr.ndim == 3 else 0)
    moved[NECK_Y:] = below[NECK_Y:] if isinstance(below, np.ndarray) else below
    return moved


def seg(stem: str, part: str) -> np.ndarray | None:
    """Разметка модели (segment_avatars.py): вероятность «волосы» или «одежда», 0–1. Нет файла — None."""
    f = SRC / "_masks" / f"{stem}_{part}.png"
    return np.asarray(Image.open(f), np.float32) / 255 if f.exists() else None


def seg_layer(var: np.ndarray, prob: np.ndarray, base_fig: np.ndarray, y0: int, y1: int) -> np.ndarray:
    """Альфа слоя по разметке: внутри — сплошная (модель местами уверена лишь на 0,5–0,7, мягкая альфа дала бы
    полупрозрачные пятна), мягкость — только на краю; снаружи силуэта базы — фигура варианта там, где модель видит
    этот класс (пряди и края одежды на фоне)."""
    hard = ndimage.binary_closing(prob > 0.3, iterations=3)
    hard = fill_small_holes(hard.astype(np.float32), 15000) > 0.5
    core = cv2.GaussianBlur(hard.astype(np.float32), (0, 0), 1.2)
    near = ndimage.binary_dilation(hard, iterations=6)
    a = np.where(base_fig > 0.5, core, figure_alpha(var) * near)
    a[:y0] = 0
    a[y1:] = 0
    return a.astype(np.float32)


def stubble_cap(var: np.ndarray, base: np.ndarray, base_fig: np.ndarray) -> np.ndarray:
    """Очень короткая стрижка («ёжик»): модель видит её плохо, а светлая макушка почти не отличается от лысой базы.
    Линия роста волос — нижняя граница места, где вариант отличается от базы; щетина — вся голова выше неё."""
    lb = to_lab(cv2.GaussianBlur(base, (0, 0), 3))
    lv = to_lab(cv2.GaussianBlur(var, (0, 0), 3))
    m = np.sqrt(((lv - lb) ** 2).sum(-1)) > 6
    m[430:] = False
    m = ndimage.binary_opening(m, iterations=3)
    lab, n = ndimage.label(m)
    if not n:
        return np.zeros(base_fig.shape, np.float32)
    m = lab == 1 + np.argmax(ndimage.sum(m, lab, range(1, n + 1)))
    m = ndimage.binary_fill_holes(ndimage.binary_closing(m, iterations=8))
    cols = np.where(m.any(0))[0]
    bottom = np.array([np.where(m[:, x])[0].max() for x in cols], float)
    head = np.where((base_fig[100:430] > 0.5).any(0))[0]  # вся ширина головы; за краями найденного — как у края
    line = ndimage.uniform_filter1d(ndimage.median_filter(np.interp(head, cols, bottom), 41), 31)
    cap = np.zeros(base_fig.shape, bool)
    for x, y in zip(head, line):
        cap[: int(y) + 1, x] = True
    cap &= base_fig > 0.5
    cap = ndimage.binary_opening(cap, iterations=2)
    return cv2.GaussianBlur(cap.astype(np.float32), (0, 0), 2.0)


def iris_mask(base: np.ndarray) -> np.ndarray:
    """Видимая радужка обоих глаз по базе (тёмные круги в зоне глаз, без ресниц)."""
    L = base.astype(float).mean(-1)
    zone = np.zeros(L.shape, bool)
    zone[300:440, 840:1210] = True
    m = ((L < 95) & zone).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    lab, n = ndimage.label(m)
    sizes = ndimage.sum(m, lab, range(1, n + 1))
    keep = np.zeros_like(m, bool)
    for i in np.argsort(sizes)[-2:]:  # два самых крупных пятна — глаза
        blob = lab == i + 1
        ys, xs = np.where(blob)
        hull = cv2.convexHull(np.stack([xs, ys], 1).astype(np.int32))
        canvas = np.zeros_like(m)
        cv2.fillConvexPoly(canvas, hull, 1)
        keep |= canvas.astype(bool)
    keep = ndimage.binary_dilation(keep, iterations=2)
    return cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 1.2)


def recolor_eye(img: np.ndarray, mode: str) -> np.ndarray:
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV).astype(np.float32)
    if mode == "gray":
        hsv[..., 1] *= 0.12
        hsv[..., 2] *= 0.92
    elif mode == "violet":
        hsv[..., 0] = (hsv[..., 0] + 24) % 180  # голубой (≈100) → фиолетовый (≈124)
        hsv[..., 1] = np.minimum(hsv[..., 1] * 1.05, 255)
    return cv2.cvtColor(hsv.clip(0, 255).astype(np.uint8), cv2.COLOR_HSV2RGB)


def recolor_hair(img: np.ndarray, a: np.ndarray, stops) -> np.ndarray:
    L = img.astype(float) @ np.array([0.299, 0.587, 0.114])
    sel = a > 0.5
    lo, hi = np.percentile(L[sel], 3), np.percentile(L[sel], 97)
    t = np.clip((L - lo) / max(hi - lo, 1), 0, 1) ** 0.9
    s, m, h = (np.array(c, float) for c in stops)
    t1 = np.clip(t / 0.5, 0, 1)[..., None]
    t2 = np.clip((t - 0.5) / 0.5, 0, 1)[..., None]
    return np.where((t < 0.5)[..., None], s + (m - s) * t1, m + (h - m) * t2)


# Общий холст (в координатах 2048): фигура с запасом под пучки, широкую одежду и длинные волосы.
# Слой, который вылезает за холст, обрезается — скрипт об этом пишет.
CX0, CY0, CX1, CY1 = 560, 0, 1490, 2010
sc = lambda v: int(round(v * SCALE))
canvas = (sc(CX1 - CX0), sc(CY1 - CY0))
for d in (WEB, APP):
    d.mkdir(parents=True, exist_ok=True)
    for old in d.glob("*.webp"):
        old.unlink()
rects: dict[str, tuple[int, int, int, int]] = {}


def save(key: str, rgb: np.ndarray, a: np.ndarray, origin=(0, 0)) -> None:
    """Слой → WebP по своей рамке. rgb/a — кусок картинки 2048, origin — его левый верхний угол (x, y)."""
    ys, xs = np.where(a > 0.02)
    if not len(ys):
        raise SystemExit(f"{key}: пустой слой")
    ox, oy = origin
    x0, y0, x1, y1 = xs.min() + ox, ys.min() + oy, xs.max() + 1 + ox, ys.max() + 1 + oy
    if x0 < CX0 or y0 < CY0 or x1 > CX1 or y1 > CY1:
        print(f"! {key}: выходит за холст ({x0},{y0})–({x1},{y1}), обрезан")
    x0, y0, x1, y1 = max(x0, CX0), max(y0, CY0), min(x1, CX1), min(y1, CY1)
    # рамка — по сетке масштаба, чтобы слои не «плыли» друг относительно друга на полпикселя
    gx0, gy0 = int(np.floor((x0 - CX0) * SCALE)), int(np.floor((y0 - CY0) * SCALE))
    gx1, gy1 = int(np.ceil((x1 - CX0) * SCALE)), int(np.ceil((y1 - CY0) * SCALE))
    sx0, sy0 = int(round(CX0 + gx0 / SCALE)) - ox, int(round(CY0 + gy0 / SCALE)) - oy
    sx1, sy1 = int(round(CX0 + gx1 / SCALE)) - ox, int(round(CY0 + gy1 / SCALE)) - oy
    # кусок [sy0:sy1, sx0:sx1] относительно origin; что за пределами куска — прозрачно
    hh, ww = a.shape
    rgb_c = np.zeros((sy1 - sy0, sx1 - sx0, 3), np.float32)
    a_c = np.zeros((sy1 - sy0, sx1 - sx0), np.float32)
    iy0, ix0, iy1, ix1 = max(sy0, 0), max(sx0, 0), min(sy1, hh), min(sx1, ww)
    rgb_c[iy0 - sy0:iy1 - sy0, ix0 - sx0:ix1 - sx0] = rgb[iy0:iy1, ix0:ix1]
    a_c[iy0 - sy0:iy1 - sy0, ix0 - sx0:ix1 - sx0] = a[iy0:iy1, ix0:ix1]
    rgba = np.dstack([np.clip(rgb_c, 0, 255), np.clip(a_c, 0, 1) * 255]).astype(np.uint8)
    im = Image.fromarray(rgba, "RGBA").resize((gx1 - gx0, gy1 - gy0), Image.LANCZOS)
    im.save(WEB / f"{key}.webp", "WEBP", quality=86, method=4)
    shutil.copyfile(WEB / f"{key}.webp", APP / f"{key}.webp")
    rects[key] = (gx0, gy0, gx1 - gx0, gy1 - gy0)


def bbox(a: np.ndarray, pad: int = 4):
    ys, xs = np.where(a > 0.02)
    return max(0, ys.min() - pad), max(0, xs.min() - pad), min(a.shape[0], ys.max() + 1 + pad), min(a.shape[1], xs.max() + 1 + pad)


face = face_zone()
yy, xx = np.mgrid[0:2048, 0:2048]
face_ext = (((xx - 1024) / 190.0) ** 2 + ((yy - 410) / 160.0) ** 2 < 1).astype(np.float32)  # лицо и линия роста волос
for g in ("female", "male"):
    p = g[0]
    base = load_g(g, "base_{g}")
    base_fig = figure_alpha(base)
    skin = skin_centers(base)
    # уши базы: выступы силуэта по бокам головы на высоте глаз — шире черепа, измеренного над ушами
    skull = np.where(base_fig[250] > 0.5)[0]
    ears = np.zeros(base_fig.shape, bool)
    ears[300:500] = base_fig[300:500] > 0.5
    ears[:, skull.min() + 6: skull.max() - 6] = False
    ears = ndimage.binary_dilation(ears, iterations=4)
    # майка и шорты базы: почти белое бесцветное ниже шеи внутри фигуры
    base_cloth = ndimage.binary_dilation(near_white(base, NECK_Y + 20) & (base_fig > 0.5), iterations=3).astype(np.float32)
    for code, pat in SKINS.items():
        img = load_g(g, pat)
        save(f"{p}_body_{code}", decontaminate(img, base_fig), base_fig)
    iris = iris_mask(base)
    y0, x0, y1, x1 = bbox(iris)
    for code, pat in EYES.items():
        img = load_g(g, pat)
        img = recolor_eye(img, code) if code in ("gray", "violet") else img
        save(f"{p}_eyes_{code}", img[y0:y1, x0:x1].astype(np.float32), iris[y0:y1, x0:x1], (x0, y0))
    for i in range(1, 5):
        out = load_g(g, f"{{g}}_outfit{i}")
        prob = seg(f"{g}_outfit{i}", "cloth")
        if prob is not None:  # разметка моделью — сплошная вещь без дыр, кремовое не путается с кожей
            a = fill_small_holes(seg_layer(out, prob, base_fig, NECK_Y - 40, 2048), 40000, 1150)
        else:  # запасной путь — разница с базой
            a = diff_layer(out, base, base_fig, NECK_Y, 2048, thr=26)
            # поверх майки и шорт базы всё в варианте — одежда (кремовый свитер на белой майке «не отличается» от базы)
            a = np.maximum(a, base_cloth * figure_alpha(out))
            a = fill_small_holes(a, 40000, 1150)
        # дырки рваных джинсов: там кожа базы — делаем прозрачными, сквозь них видно тело выбранного оттенка
        a = np.where(same_skin(out, base, skin, 1150, 2048, max_dl=12) & (base_fig > 0.5), 0, a)
        a = cv2.GaussianBlur(a, (0, 0), 0.7)
        save(f"{p}_outfit{i}", decontaminate(out, a), a)
        hair = load_g(g, f"{{g}}_hair{i}")
        shift = head_shift(hair, base)
        hair = move_head(hair, shift, base)
        prob = seg(f"{g}_hair{i}", "hair")
        if prob is not None:  # разметка моделью: волосы отдельно от лица и майки, без дыр у висков
            prob = move_head(prob, shift, 0.0)
            a = fill_small_holes(seg_layer(hair, prob, base_fig, 0, HAIR_MAX_Y), 15000)
            if (prob > 0.5).sum() < 60000:  # «ёжик»: волос почти не видно — щетина по линии роста волос
                a = np.maximum(a, stubble_cap(hair, base, base_fig))
            # уши: модель иногда относит их к причёске, «шапка» щетины задевает их верх. В зоне ушей оставляем
            # только то, что заметно отличается от базы, — волосы поверх уха остаются, открытое ухо — нет
            d = np.abs(cv2.GaussianBlur(hair.astype(np.float32), (0, 0), 1.6) - cv2.GaussianBlur(base.astype(np.float32), (0, 0), 1.6)).max(-1)
            a = np.where(ears & (d < 35), 0, a)
            a = np.where(near_white(hair, NECK_Y - 30) & (prob < 0.6), 0, a)
            a = keep_attached_to_head(a)
        else:  # запасной путь — разница с базой и правила про лицо и кожу
            a = diff_layer(hair, base, base_fig, 0, HAIR_MAX_Y, thr=30)
            a = fill_small_holes(a, 15000)
            a = keep_attached_to_head(a)
            # лицо от бровей до подбородка — кожа базы (только внутри силуэта базы: за челюстью волосы остаются)
            a *= 1 - face * (base_fig > 0.5)
            # кожа у висков и на линии роста волос — не причёска; майка под длинными волосами — тоже
            a = np.where(same_skin(hair, base, skin, 250, 700) & (base_fig > 0.5), 0, a)
            a = np.where(near_white(hair, NECK_Y - 30), 0, a)
            a = keep_attached_to_head(a)
        a = cv2.GaussianBlur(a, (0, 0), 0.7)
        y0, x0, y1, x1 = bbox(a)
        a_c = a[y0:y1, x0:x1]
        rgb = decontaminate(hair[y0:y1, x0:x1], a_c)
        save(f"{p}_hair{i}_natural", rgb, a_c, (x0, y0))
        for color, stops in HAIR_COLORS.items():
            save(f"{p}_hair{i}_{color}", recolor_hair(rgb, a_c, stops), a_c, (x0, y0))
        print(g, i, "готово", flush=True)

# Окно «по плечи» для маленьких аватаров: голова и плечи, квадрат
bust_src = (1024 - 345, 30, 690, 690)
bust = (sc(bust_src[0] - CX0), sc(bust_src[1] - CY0), sc(bust_src[2]), sc(bust_src[3]))

head = "// Создано docs/brand/avatar/build_avatar.py — не править руками. Холст и место каждого слоя на нём, px.\n"
rect_lines = "\n".join(f"  {k}: [{x}, {y}, {w}, {h}]," for k, (x, y, w, h) in sorted(rects.items()))
common = (f"export const CANVAS = {{ w: {canvas[0]}, h: {canvas[1]} }}\n"
          f"/** Окно «по плечи» для маленьких аватаров: x, y, ширина, высота */\n"
          f"export const BUST = {{ x: {bust[0]}, y: {bust[1]}, w: {bust[2]}, h: {bust[3]} }}\n"
          f"/** Слой → [x, y, ширина, высота] на холсте */\n"
          f"export const RECTS: Record<string, [number, number, number, number]> = {{\n{rect_lines}\n}}\n")
(ROOT / "frontend" / "src" / "components" / "avatarLayers.ts").write_text(head + common, encoding="utf-8", newline="\n")
req = "\n".join(f"  {k}: require('../../assets/images/avatar/{k}.webp')," for k in sorted(rects))
(ROOT / "mobile" / "src" / "components" / "avatar-layers.ts").write_text(
    head + common + "\n/** Слой → картинка (require даёт номер ассета Metro) */\n"
    + f"export const FILES: Record<string, number> = {{\n{req}\n}}\n", encoding="utf-8", newline="\n")

total = sum(f.stat().st_size for f in WEB.glob("*.webp"))
print(f"слоёв: {len(rects)}, холст {canvas[0]}×{canvas[1]}, окно по плечи {bust}, всего {total // 1024} КБ")
