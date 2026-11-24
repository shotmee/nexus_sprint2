"""Разметка рендеров аватара моделью: где волосы, где одежда — для аккуратных слоёв (build_avatar.py).

    <python с torch и transformers> docs/brand/avatar/segment_avatars.py [папка_с_рендерами]

Модель — SegFormer, обученная размечать людей на фото по классам одежды (Hugging Face: mattmdjaga/segformer_b2_clothes):
волосы, лицо, руки, ноги, верх, низ, юбка, платье, обувь, шарф… Работает локально, картинки никуда не уходят.
Пишет в <папка>/_masks/<рендер>_hair.png и _cloth.png — вероятность класса 0–255 в полном размере 2048×2048.
Отдельное окружение, чтобы не тащить torch в бэкенд: python -m venv .venvs/avatar_seg; pip install torch transformers pillow numpy.
"""
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from transformers import AutoImageProcessor, SegformerForSemanticSegmentation

ROOT = Path(__file__).resolve().parents[3]
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "avatars"
OUT = SRC / "_masks"
MODEL = "mattmdjaga/segformer_b2_clothes"
HAIR = [2]
CLOTH = [1, 4, 5, 6, 7, 8, 9, 10, 16, 17]  # шапка, верх, юбка, брюки, платье, ремень, обувь, сумка, шарф

processor = AutoImageProcessor.from_pretrained(MODEL)
model = SegformerForSemanticSegmentation.from_pretrained(MODEL).eval()
OUT.mkdir(exist_ok=True)
names = [f"{g}/{n}" for g in ("female", "male")
         for n in [f"base_{g}"] + [f"{g}_{k}{i}" for k in ("hair", "outfit", "skintone") for i in range(1, 5)]]
for name in names:
    img = Image.open(SRC / f"{name}.jpg").convert("RGB")
    with torch.no_grad():
        logits = model(**processor(images=img, return_tensors="pt")).logits  # 1×18×h/4×w/4
        logits = torch.nn.functional.interpolate(logits, size=img.size[::-1], mode="bilinear", align_corners=False)
        prob = logits.softmax(1)[0].numpy()
    stem = Path(name).name
    for part, classes in (("hair", HAIR), ("cloth", CLOTH)):
        p = prob[classes].sum(0)
        Image.fromarray((p * 255).clip(0, 255).astype(np.uint8)).save(OUT / f"{stem}_{part}.png")
    print(name, "волосы %.1f%%, одежда %.1f%%" % ((prob[HAIR].sum(0) > 0.5).mean() * 100, (prob[CLOTH].sum(0) > 0.5).mean() * 100), flush=True)
