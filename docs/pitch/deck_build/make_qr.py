"""QR-код на стенд с иконкой nexus в центре — для слайда «Попробуйте сами» и отдельным файлом.

    pip install "qrcode[pil]" opencv-python-headless
    python docs/pitch/deck_build/make_qr.py                                   # → docs/pitch/qr_nexus-start.png
    python docs/pitch/deck_build/make_qr.py <адрес> <выход.png>

Коррекция ошибок H (до 30% модулей): иконка с белой рамкой закрывает ~7%, код читается. Модули — тёмно-синий
из гайда логотипа (версия «Ультрамарин» для ВТБ), фон белый, поле 4 модуля — так код сканируют и с экрана, и с печати.
Иконка — та же, что у приложения и сайта (mobile/assets/images/icon.png), углы скруглены на 23%, как в гайде.
После сборки скрипт сам читает получившийся код (OpenCV) в полном размере и уменьшенным — если не прочитал, падает.
"""
import sys
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFilter
from qrcode.constants import ERROR_CORRECT_H

ROOT = Path(__file__).resolve().parents[3]
URL = sys.argv[1] if len(sys.argv) > 1 else "https://nexus-start.ru"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "docs" / "pitch" / "qr_nexus-start.png"
ICON = ROOT / "mobile" / "assets" / "images" / "icon.png"
DARK = (11, 31, 92)  # #0B1F5C — «Тёмно-синий фон (ВТБ)» из гайда nexus
SIZE = 1200  # px, примерно
BORDER = 4  # модулей белого поля вокруг кода — минимум по стандарту
LOGO = 0.22  # сторона иконки — доля стороны кода (без поля)
RADIUS = 0.23  # скругление иконки — как у иконки приложения в гайде


def rounded(im: Image.Image, radius: float) -> Image.Image:
    im = im.convert("RGBA")
    k = 4  # сглаживание края: маска в 4 раза крупнее
    mask = Image.new("L", (im.width * k, im.height * k), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, mask.width - 1, mask.height - 1), radius=radius * mask.width, fill=255)
    im.putalpha(mask.resize(im.size, Image.LANCZOS))
    return im


qr = qrcode.QRCode(error_correction=ERROR_CORRECT_H, border=BORDER, box_size=1)
qr.add_data(URL)
qr.make(fit=True)
n = qr.modules_count
qr.box_size = max(1, SIZE // (n + 2 * BORDER))
box = qr.box_size
img = qr.make_image(fill_color=DARK, back_color="white").get_image().convert("RGBA")

side = n * box  # сам код без поля
logo = round(side * LOGO)
pad = box  # белая рамка вокруг иконки — один модуль
cx = cy = img.width // 2
frame = logo + 2 * pad
ImageDraw.Draw(img).rounded_rectangle(
    (cx - frame // 2, cy - frame // 2, cx - frame // 2 + frame, cy - frame // 2 + frame), radius=RADIUS * frame, fill="white")
icon = rounded(Image.open(ICON).resize((logo, logo), Image.LANCZOS), RADIUS)
img.alpha_composite(icon, (cx - logo // 2, cy - logo // 2))
img = img.convert("RGB")


def decode(im: Image.Image) -> str:
    import cv2
    import numpy as np
    data, _, _ = cv2.QRCodeDetector().detectAndDecode(cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR))
    return data


checks = {
    "полный размер": img,
    "250 px": img.resize((250, 250), Image.LANCZOS),
    "250 px с размытием": img.resize((250, 250), Image.LANCZOS).filter(ImageFilter.GaussianBlur(1)),
}
for name, im in checks.items():
    got = decode(im)
    if got != URL:
        raise SystemExit(f"QR не читается ({name}): прочитано {got!r}, ждали {URL!r}")
OUT.parent.mkdir(parents=True, exist_ok=True)
img.save(OUT, optimize=True)
print(f"{OUT}: {img.width}×{img.height}, версия QR {qr.version}, {n}×{n} модулей; читается: {', '.join(checks)}")
