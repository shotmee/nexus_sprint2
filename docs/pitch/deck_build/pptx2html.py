"""Презентация pptx -> один HTML-файл: те же слайды 1:1 плюс анимации, прогресс по слайдам и таймер с котиком.

    python pptx2html.py <deck.pptx> <out.html> <fonts.css> [artem_slide.html]

Слайды переносятся из pptx как есть: фон макета, фигуры (заливка, рамка, скругление), тексты (шрифт Inter нужного
начертания, размер, цвет, отступы, маркеры), таблицы и картинки. Координаты: 1 дюйм = 192 px, слайд 1920x1080.
Слайд с Артёмом на весь экран (дека Спринта 1) собирается из слоёв исходника artem_slide.html, если его передали:
персонаж, подпись и пуш появляются по очереди. В деке Спринта 2 такого слайда нет — четвёртый аргумент не нужен.
Шрифты и картинки встроены в файл, интернет не нужен.

Управление: стрелки, пробел, PageUp/PageDown, Home/End, клик по слайду; F — полный экран; T — старт/пауза таймера;
R — сбросить таймер; H — спрятать нижнюю панель. Параметры адреса: #5 — открыть 5-й слайд; ?min=7 — таймер на 7 минут;
?static — без анимаций (для проверки).
"""
import base64
import hashlib
import html
import json
import re
import sys

from lxml import etree
from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT

SRC, OUT, FONTS = sys.argv[1:4]
ART = sys.argv[4] if len(sys.argv) > 4 else None
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
EMU, DPI = 914400, 192


def px(emu):
    return round(int(emu) * DPI / EMU, 2)


def pt(hundredths):  # размер шрифта / отступ в сотых пункта -> px
    return round(int(hundredths) / 100 * DPI / 72, 2)


prs = Presentation(SRC)
N = len(prs.slides)

# ---------- цвета темы ----------
theme = etree.fromstring(prs.slide_master.part.part_related_by(RT.THEME).blob)
SCHEME = {}
for c in next(theme.iter(A + "clrScheme")):
    v, s = c.find(A + "srgbClr"), c.find(A + "sysClr")
    SCHEME[c.tag[len(A):]] = v.get("val") if v is not None else (s.get("lastClr") if s is not None else "000000")
ALIAS = {"tx1": "dk1", "bg1": "lt1", "tx2": "dk2", "bg2": "lt2"}


def clr(holder):
    if holder is None:
        return None
    for c in holder:
        tag = c.tag[len(A):] if c.tag.startswith(A) else ""
        if tag == "srgbClr":
            hexv = c.get("val")
        elif tag == "schemeClr":
            hexv = SCHEME.get(ALIAS.get(c.get("val"), c.get("val")), "000000")
        else:
            continue
        alpha = c.find(A + "alpha")
        if alpha is not None:
            r, g, b = (int(hexv[i:i + 2], 16) for i in (0, 2, 4))
            return f"rgba({r},{g},{b},{int(alpha.get('val')) / 100000:.3f})"
        return "#" + hexv
    return None


def solid(parent):
    if parent is None:
        return None
    return clr(parent.find(A + "solidFill"))


# ---------- картинки: каждая встраивается один раз, дальше ссылка на CSS-класс ----------
IMGS = {}


def img_class(part):
    h = hashlib.sha1(part.blob).hexdigest()
    if h not in IMGS:
        IMGS[h] = (f"im{len(IMGS)}", f"data:{part.content_type};base64," + base64.b64encode(part.blob).decode())
    return IMGS[h][0]


def background(slide):
    for owner in (slide, slide.slide_layout, slide.slide_layout.slide_master):
        bg = owner._element.find(P + "cSld").find(P + "bg")
        bgPr = bg.find(P + "bgPr") if bg is not None else None
        if bgPr is None:
            continue
        blip = bgPr.find(f"{A}blipFill/{A}blip")
        if blip is not None:
            return f'class="slide bgimg {img_class(owner.part.related_part(blip.get(R + "embed")))}"'
        c = solid(bgPr)
        if c:
            return f'class="slide" style="background:{c}"'
    return 'class="slide" style="background:#fff"'


# ---------- текст ----------
WEIGHT = {"Inter": 400, "Inter Light": 300, "Inter Medium": 500, "Inter SemiBold": 600}
NUM = re.compile(
    r"^(?P<pre>[≤≥~+×−-]?\s?)(?P<int>\d{1,3}(?:[  ]\d{3})+|\d+)(?:(?P<sep>[,.])(?P<dec>\d+))?(?P<suf>\s?[^\d\s][^\d]{0,8})?$"
)
LINK = re.compile(r"(github\.com/[\w./-]+)")


def esc(t):
    return html.escape(t, quote=False)


def counter(text, size_px):
    """Крупное число («37%», «2,9 млн», «×4») — оборачиваем для анимации набегания."""
    if size_px < pt(2000):
        return None
    m = NUM.match(text.strip())
    if not m or (not m.group("suf") and not m.group("dec") and re.fullmatch(r"(19|20)\d\d", m.group("int"))):
        return None
    whole = m.group("int").replace(" ", "").replace(" ", "")
    value = float(whole + ("." + m.group("dec") if m.group("dec") else ""))
    if value == 0:
        return None
    return {"v": value, "dec": len(m.group("dec") or ""), "sep": m.group("sep") or ",",
            "grp": " " if " " in m.group("int") else (" " if " " in m.group("int") else ""),
            "pre": m.group("pre") or "", "suf": m.group("suf") or ""}


class Ctx:
    def __init__(self, color="#000000", size=pt(1800), words=False):
        self.color, self.size, self.words = color, size, words


def run_html(r, ctx):
    rPr = r.find(A + "rPr")
    t = (r.find(A + "t").text or "") if r.find(A + "t") is not None else ""
    st, size = [], ctx.size
    if rPr is not None:
        if rPr.get("sz"):
            size = pt(rPr.get("sz"))
        lat = rPr.find(A + "latin")
        w = WEIGHT.get(lat.get("typeface") if lat is not None else "Inter", 400)
        if rPr.get("b") == "1":
            w = 700
        if w != 400:
            st.append(f"font-weight:{w}")
        if rPr.get("i") == "1":
            st.append("font-style:italic")
        if rPr.get("u") not in (None, "none"):
            st.append("text-decoration:underline")
        c = solid(rPr)
        st.append(f"color:{c or ctx.color}")
    else:
        st.append(f"color:{ctx.color}")
    st.append(f"font-size:{size}px")
    style = ";".join(st)
    cnt = counter(t, size)
    if cnt:
        data = html.escape(json.dumps(cnt, ensure_ascii=False))
        return f'<span class="cnt" data-c="{data}" style="{style}">{esc(t)}</span>', size
    if ctx.words and t.strip():
        parts = re.split(r"(\s+)", t)
        inner = "".join(esc(p) if p.isspace() or not p else f'<span class="w">{esc(p)}</span>' for p in parts)
        return f'<span style="{style}">{inner}</span>', size
    body = LINK.sub(lambda m: f'<a href="https://{m.group(1)}" target="_blank" rel="noopener">{m.group(1)}</a>', esc(t))
    return f'<span style="{style}">{body}</span>', size


def spacing(pPr, tag, size):
    el = pPr.find(A + tag) if pPr is not None else None
    if el is None:
        return 0
    if el.find(A + "spcPts") is not None:
        return pt(el.find(A + "spcPts").get("val"))
    if el.find(A + "spcPct") is not None:
        return round(int(el.find(A + "spcPct").get("val")) / 100000 * size * 1.21, 2)
    return 0


def para_html(p, ctx, extra_cls=""):
    pPr = p.find(A + "pPr")
    algn = {"l": "left", "ctr": "center", "r": "right", "just": "justify"}.get(
        pPr.get("algn") if pPr is not None else None, "left")
    parts, sizes = [], []
    for ch in p:
        if ch.tag in (A + "r", A + "fld"):
            h, s = run_html(ch, ctx)
            parts.append(h)
            sizes.append(s)
        elif ch.tag == A + "br":
            parts.append("<br>")
    if not sizes:  # пустая строка: высота по endParaRPr
        end = p.find(A + "endParaRPr")
        size = pt(end.get("sz")) if end is not None and end.get("sz") else ctx.size
        return f'<div class="p{extra_cls}" style="font-size:{size}px">&#8203;</div>', False
    size = max(sizes)
    st = [f"text-align:{algn}", f"font-size:{size}px"]
    bef, aft = spacing(pPr, "spcBef", size), spacing(pPr, "spcAft", size)
    if bef:
        st.append(f"margin-top:{bef}px")
    if aft:
        st.append(f"margin-bottom:{aft}px")
    bullet = ""
    if pPr is not None and pPr.find(A + "buChar") is not None and pPr.find(A + "buNone") is None:
        marL, indent = px(pPr.get("marL", 0)), px(pPr.get("indent", 0))
        st.append(f"padding-left:{marL}px")
        bc = clr(pPr.find(A + "buClr")) or ctx.color
        bullet = (f'<span class="bu" style="color:{bc};width:{-indent}px;margin-left:{indent}px">'
                  f'{esc(pPr.find(A + "buChar").get("char"))}</span>')
    return f'<div class="p{extra_cls}" style="{";".join(st)}">{bullet}{"".join(parts)}</div>', True


def body_props(sh):
    """Отступы и привязка текста: у заполнителя наследуются от макета и мастера."""
    props = {}
    chain = []
    if sh.is_placeholder:
        idx = sh.placeholder_format.idx
        for owner in (sh.part.slide.slide_layout.slide_master, sh.part.slide.slide_layout):
            for ph in owner.placeholders:
                if ph.placeholder_format.idx == idx or ph.placeholder_format.type == sh.placeholder_format.type:
                    chain.append(ph._element)
                    break
    chain.append(sh._element)
    for el in chain:
        bp = el.find(f"{P}txBody/{A}bodyPr")
        if bp is not None:
            props.update({k: v for k, v in bp.attrib.items()})
    return props


def text_html(txBody, props, ctx, stagger=None):
    l, r = px(props.get("lIns", 91440)), px(props.get("rIns", 91440))
    t, b = px(props.get("tIns", 45720)), px(props.get("bIns", 45720))
    jc = {"t": "flex-start", "ctr": "center", "b": "flex-end"}.get(props.get("anchor", "t"), "flex-start")
    nowrap = ";white-space:nowrap" if props.get("wrap") == "none" else ""
    paras, k = [], 0
    for p in txBody.findall(A + "p"):
        cls = ""
        if stagger is not None:
            cls = " pp"
        h, real = para_html(p, ctx, cls)
        if stagger is not None:
            h = h.replace('style="', f'style="--d:{stagger + k * 60}ms;', 1)
            k += 1 if real else 0
        paras.append(h)
    return f'<div class="tx" style="padding:{t}px {r}px {b}px {l}px;justify-content:{jc}{nowrap}">{"".join(paras)}</div>'


# ---------- фигуры ----------
def box(sh):
    return px(sh.left), px(sh.top), px(sh.width), px(sh.height)


def shape_html(sh, slide_no, anim):
    x, y, w, h = box(sh)
    el = sh._element
    cls, st = ["sh"], [f"left:{x}px;top:{y}px;width:{w}px;height:{h}px"]
    if sh.shape_type == 13:  # картинка
        blip = el.find(f"{P}blipFill/{A}blip")
        cls += ["pic", img_class(sh.part.related_part(blip.get(R + "embed")))]
        return cls, st, ""
    spPr = el.find(P + "spPr")
    fill = None if spPr.find(A + "noFill") is not None else solid(spPr)
    if fill:
        st.append(f"background:{fill}")
    ln = spPr.find(A + "ln")
    if ln is not None and ln.find(A + "noFill") is None and solid(ln):
        st.append(f"border:{max(px(ln.get('w', 12700)), 1)}px solid {solid(ln)}")
    geom = spPr.find(A + "prstGeom")
    prst = geom.get("prst") if geom is not None else "rect"
    if prst == "roundRect":
        gd = geom.find(f"{A}avLst/{A}gd")
        adj = int(gd.get("fmla").split()[1]) if gd is not None else 16667
        st.append(f"border-radius:{round(min(w, h) * adj / 100000, 2)}px")
    elif prst == "ellipse":
        st.append("border-radius:50%")
    txBody = el.find(P + "txBody")
    inner = ""
    if txBody is not None and "".join(txBody.itertext()).strip():
        style = el.find(P + "style")
        fref = style.find(A + "fontRef") if style is not None else None
        ctx = Ctx(color=clr(fref) or "#000000", words=anim.get("words", False))
        inner = text_html(txBody, body_props(sh), ctx, anim.get("stagger"))
    return cls, st, inner


def table_html(sh, delay):
    x, y, w, h = box(sh)
    tbl = sh._element.find(f".//{A}tbl")
    cols = [px(c.get("w")) for c in tbl.find(A + "tblGrid")]
    out = [f'<table class="sh tb" style="left:{x}px;top:{y}px;width:{round(sum(cols), 2)}px"><colgroup>']
    out += [f'<col style="width:{c}px">' for c in cols]
    out.append("</colgroup>")
    for ri, tr in enumerate(tbl.findall(A + "tr")):
        out.append(f'<tr class="tr" style="height:{px(tr.get("h"))}px;--d:{delay + ri * 90}ms">')
        for tc in tr.findall(A + "tc"):
            if tc.get("hMerge") == "1" or tc.get("vMerge") == "1":
                continue
            span = ""
            if tc.get("gridSpan"):
                span += f' colspan="{tc.get("gridSpan")}"'
            if tc.get("rowSpan"):
                span += f' rowspan="{tc.get("rowSpan")}"'
            tcPr = tc.find(A + "tcPr")
            g = (lambda k, d: tcPr.get(k, d)) if tcPr is not None else (lambda k, d: d)
            st = [f"padding:{px(g('marT', 45720))}px {px(g('marR', 91440))}px {px(g('marB', 45720))}px {px(g('marL', 91440))}px",
                  "vertical-align:" + {"ctr": "middle", "b": "bottom"}.get(g("anchor", "t"), "top")]
            if tcPr is not None:
                if solid(tcPr):
                    st.append(f"background:{solid(tcPr)}")
                for side, tag in (("left", "lnL"), ("right", "lnR"), ("top", "lnT"), ("bottom", "lnB")):
                    ln = tcPr.find(A + tag)
                    if ln is not None and ln.find(A + "noFill") is None and solid(ln):
                        st.append(f"border-{side}:{max(px(ln.get('w', 12700)), 1)}px solid {solid(ln)}")
            paras = "".join(para_html(p, Ctx())[0] for p in tc.find(A + "txBody").findall(A + "p"))
            out.append(f'<td{span} style="{";".join(st)}">{paras}</td>')
        out.append("</tr>")
    out.append("</table>")
    return "".join(out)


# ---------- слайд 2: комикс из исходника artem_slide.html ----------
def comic_layer():
    src = open(ART, encoding="utf-8").read()
    svg = re.search(r"<svg.*?</svg>", src, re.S).group(0)
    rays = []
    cx, cy, r, n = 960, 600, 1500, 24
    import math
    for i in range(n):
        a1, a2 = i / n * 2 * math.pi, (i + 0.5) / n * 2 * math.pi
        rays.append(f'<path d="M{cx} {cy}L{cx + math.cos(a1) * r:.1f} {cy + math.sin(a1) * r:.1f}'
                    f'L{cx + math.cos(a2) * r:.1f} {cy + math.sin(a2) * r:.1f}Z" fill="rgb(255 228 92 / 0.35)"/>')
    svg = svg.replace('<g id="burst"></g>', '<g class="cm-burst">' + "".join(rays) + "</g>")
    svg = svg.replace('<g transform="translate(960 ', '<g class="cm-teen"><g transform="translate(960 ', 1)
    svg = svg.replace("</svg>", "</g></svg>")
    svg = svg.replace('<rect x="-21" y="-156"', '<rect class="cm-screen" x="-21" y="-156"')
    svg = re.sub(r'\swidth="1920" height="1080"', ' class="cm-art"', svg, count=1)
    from lxml import html as lhtml
    doc = lhtml.fromstring(src)
    layer = "".join(lhtml.tostring(doc.xpath(f'//div[@class="{name}"]')[0], encoding="unicode", with_tail=False)
                    for name in ("caption", "sfx", "push"))
    layer = re.sub(r'class="(caption|push-dot|push-body|push-head|push|sfx)"', r'class="cm-\1"', layer)
    style = re.search(r"<style>(.*?)</style>", src, re.S).group(1)
    style = re.sub(r"^\s*(:root|html, body|\.slide)[^{]*\{[^}]*\}", "", style, flags=re.M)
    style = re.sub(r"/\*.*?\*/", "", style, flags=re.S)
    style = re.sub(r"\.(caption|push-dot|push-body|push-head|push|sfx)\b", r".comic .cm-\1", style)
    style = style.replace("var(--ink)", "#16171d")
    return f'<div class="comic">{svg}{layer}</div>', style


# ---------- сборка ----------
def is_logo(sh):
    x, y, w, h = box(sh)
    return sh.shape_type == 13 and y < 0.8 * DPI and x > 6.5 * DPI and h < 0.6 * DPI


def is_static(sh):
    return sh.name == "Slide Number" or is_logo(sh)


COMIC_CSS = ""
slides_html, titles = [], []
# ---------- Снежа (только в HTML) ----------
# 2D-Снежа из продукта: иконка помощницы и рисованные картинки историй (frontend/src/assets). Слайды ищутся по началу
# заголовка, номер 1 — титул. После титула — отдельный слайд с видео-приветствием Снежи на весь слайд
# (docs/brand/mascot/snezha_greeting.mp4): запускается со звуком, когда слайд открыт, и останавливается при уходе.
import os
_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
_ASSETS = os.path.join(_ROOT, "frontend", "src", "assets")
GREETING = os.path.join(_ROOT, "docs", "brand", "mascot", "snezha_greeting.mp4")
GREETING_AFTER = 1  # номер слайда pptx, после которого идёт видео
SNEZHA = [  # (номер слайда или начало заголовка, картинка, css-позиция, размер px, форма)
    (1, "snezha-icon.webp", "left:40px;bottom:40px", 190, "round"),
    ("Попробуйте сами", "snezha-icon.webp", "right:40px;bottom:60px", 200, "round"),
]
_DATA = {}


def _data(path, mime):
    if path not in _DATA:
        _DATA[path] = f"data:{mime};base64," + base64.b64encode(open(path, "rb").read()).decode()
    return _DATA[path]


def snezha_layer(no, title):
    for key, pic, pos, size, shape in SNEZHA:
        if key == no or (isinstance(key, str) and title.startswith(key)):
            src = _data(os.path.join(_ASSETS, pic), "image/webp")
            return (f'<div class="snz snz-{shape} el zoom" style="{pos};width:{size}px;height:{size}px;--d:700ms" aria-hidden="true">'
                    f'<img src="{src}" alt=""></div>')
    return ""


def greeting_slide(no, total):
    return (f'<section class="slide vslide" data-no="{no}" aria-roledescription="слайд" '
            f'aria-label="{no} из {total}: Снежа здоровается"><video class="vbg" src="{_data(GREETING, "video/mp4")}" '
            f'playsinline preload="auto"></video></section>')


NH = N + 1  # слайдов в HTML: pptx + видео

for no, slide in enumerate(prs.slides, 1):
    shapes = list(slide.shapes)
    full = [s for s in shapes if s.shape_type == 13 and box(s)[2] >= 1900 and box(s)[3] >= 1060]
    # заголовок: заполнитель или первый крупный текст сверху
    title_sh = next((s for s in shapes if s.is_placeholder and s.has_text_frame and s.text_frame.text.strip()), None)
    if title_sh is None:
        cand = [s for s in shapes if s.has_text_frame and s.text_frame.text.strip() and not is_static(s)]
        cand.sort(key=lambda s: (-max((r.font.size or 0) for p in s.text_frame.paragraphs for r in p.runs), s.top))
        title_sh = cand[0] if cand else None
    title = title_sh.text_frame.text.strip().replace("\n", " ") if title_sh is not None else f"Слайд {no}"
    if full and ART:
        title = "Это Артём. Ему 16."
    titles.append(title)

    movers = [s for s in shapes if not is_static(s) and s not in full and s is not title_sh]
    movers.sort(key=lambda s: (round(px(s.top) / 58), px(s.left)))
    step = min(85, 1300 / max(len(movers), 1))
    delay = {id(s): int(180 + i * step) for i, s in enumerate(movers)}
    if title_sh is not None:
        delay[id(title_sh)] = 0

    parts = []
    if full and ART:
        layer, COMIC_CSS = comic_layer()
        parts.append(layer)
    for s in shapes:
        if s in full:
            continue
        d = delay.get(id(s), 0)
        words = no in (1, N) and s.has_text_frame and s is title_sh
        if s.has_table:
            parts.append(table_html(s, d))
            continue
        paras = len([p for p in s.text_frame.paragraphs if p.runs]) if s.has_text_frame else 0
        no_fill = s.shape_type != 13 and s._element.find(f"{P}spPr/{A}solidFill") is None
        stagger = d if (s.has_text_frame and no_fill and paras >= 2 and not is_static(s) and not words) else None
        cls, st, inner = shape_html(s, no, {"stagger": stagger, "words": words})
        if is_static(s):
            if s.name == "Slide Number":
                cls.append("slnum")  # номер на слайде виден, когда нижняя панель спрятана; в панели свой счётчик
        elif words:
            cls.append("words")
            st.append(f"--d:{d}ms")
        elif stagger is None:
            kind = "zoom" if s.shape_type == 13 else ("slidein" if s is title_sh else "rise")
            cls += ["el", kind]
            st.append(f"--d:{d}ms")
        parts.append(f'<div class="{" ".join(cls)}" style="{";".join(st)}">{inner}</div>')
    parts.append(snezha_layer(no, title))
    slides_html.append(
        f'<section {background(slide)} data-no="{no}" aria-roledescription="слайд" '
        f'aria-label="{no + (no > GREETING_AFTER)} из {NH}: {html.escape(title)}">{"".join(parts)}</section>')
    if no == GREETING_AFTER:
        slides_html.append(greeting_slide(no + 1, NH))
        titles.append("Снежа здоровается")

img_css = "\n".join(f".{c}{{background-image:url({u})}}" for c, u in IMGS.values())
fonts = open(FONTS, encoding="utf-8").read()
segments = "".join(
    f'<button class="seg" data-i="{i}" title="{i + 1}. {html.escape(t)}" aria-label="Слайд {i + 1}: {html.escape(t)}"></button>'
    for i, t in enumerate(titles))

TEMPLATE = open(__file__.replace("pptx2html.py", "deck_template.html"), encoding="utf-8").read()
out = (TEMPLATE.replace("/*FONTS*/", fonts).replace("/*IMAGES*/", img_css).replace("/*COMIC*/", COMIC_CSS)
       .replace("<!--SLIDES-->", "\n".join(slides_html)).replace("<!--SEGMENTS-->", segments)
       .replace("%%N%%", str(NH)).replace("%%TITLES%%", html.escape(json.dumps(titles, ensure_ascii=False))))
open(OUT, "w", encoding="utf-8").write(out)
print(f"saved {OUT}: {NH} slides, {len(IMGS)} images, {len(out) // 1024} KB")
