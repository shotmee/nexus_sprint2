"""Скачивает шрифты презентации с Google Fonts и пишет CSS с woff2, встроенными как data: URI.

    python fetch_fonts.py <out.css>
Inter (как в pptx) — в деке Спринта 2 других шрифтов нет. Комикс Спринта 1 брал ещё Balsamiq Sans, Unbounded и Manrope.
Греческие и вьетнамские наборы не берём: в презентации их нет.
"""
import base64
import re
import sys
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
URL = (
    "https://fonts.googleapis.com/css2?family=Inter:wght@300..700&display=block"
)


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60).read()


css = get(URL).decode()
blocks = re.findall(r"/\* ([\w-]+) \*/\s*(@font-face \{.*?\})", css, re.S)
out, total = [], 0
for subset, block in blocks:
    if subset in ("greek", "greek-ext", "vietnamese", "cyrillic-ext"):
        continue
    url = re.search(r"url\((https://[^)]+)\)", block).group(1)
    data = get(url)
    total += len(data)
    out.append(block.replace(url, "data:font/woff2;base64," + base64.b64encode(data).decode()))
open(sys.argv[1], "w", encoding="utf-8").write("\n".join(out))
print(f"{len(out)} faces, {total // 1024} KB")
