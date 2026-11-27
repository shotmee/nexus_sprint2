"""Презентация Спринта 2 на шаблоне организаторов (тот же, что в Спринте 1).

    python docs/pitch/deck_build/build_sprint2.py                      # → docs/pitch/Старт_презентация.pptx
    python docs/pitch/deck_build/build_sprint2.py <шаблон.pptx> <выход.pptx>

Шаблон — `template_sprint1.pptx` в этой папке (дека Спринта 1 на шаблоне организаторов: логотипы спонсоров,
шрифты Inter внутри файла). Стиль не придумываем: заголовок и логотипы берём из готового слайда, карточки, таблицы,
плашки и цвета — те же, что в деке Спринта 1 (#F4F4F4, #0A86E0, #CFE9FE, #FDECEC, таблицы с голубой шапкой).

Порядок слайдов — каркас `docs/pitch/sprint2_outline.md` (П8), тексты — `docs/pitch/sprint2_slides.md` (Э9).
Всё собрано родными фигурами PowerPoint — можно править руками. Слайды, для которых ещё нет данных, — заглушки
с розовой плашкой «ЧЕРНОВИК»: что показать, откуда взять и чего ждём. Каждая мера на схемах — строка
`docs/security/claims.md` со своим статусом; меняется мера — сначала реестр, потом этот скрипт. Числа — с ID из
`docs/business/numbers.md` (мелко серым рядом с числом). Слайд 20 читает `docs/security/check_report.md` при сборке:
после нового прогона `make security-check` деку достаточно пересобрать. Фразы для выступления — в заметках слайда.

После сборки: `python docs/business/scripts/check_numbers.py` (П7) читает этот же файл.
PDF и HTML — `README.md` в этой папке.
"""
import copy
import re
import sys
import uuid
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[3]
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "template_sprint1.pptx"
DST = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "docs" / "pitch" / "Старт_презентация.pptx"
REPORT = ROOT / "docs" / "security" / "check_report.md"
SCREENS = ROOT / "docs" / "research" / "sprint2" / "img"
QR = ROOT / "docs" / "pitch" / "qr_nexus-start.png"  # собирает make_qr.py

# Цвета — монохромная синяя система (26.11, редизайн). Один оттенок синего, холодные серые; статусы различаются
# словами и заливкой, а не красным, зелёным и жёлтым. Контраст на белом и на своих фонах замерен (WCAG):
#   текст TEXT 14,6:1, NAVY 14,2:1, GREY 7,6:1 (на ACCENT_2 — 6,3:1); акцент BLUE 5,3:1 на белом и 4,9:1 на LIGHT;
#   белый на заливке BLUE — 5,3:1; на ACCENT_2 мелкий синий текст — только BLUE_DEEP (5,7:1).
#   Синий шаблона организаторов #0A86E0 даёт 3,8:1 — его не используем для текста и под белым текстом.
TEXT, TITLE, NAVY, GREY = "1E293B", "434343", "0B2A55", "475569"   # основной текст, —, сильный, вторичный
BLUE, BLUE_DEEP = "0A6CC2", "075AA6"                               # акцент: текст и заливка; текст на ACCENT_2
CARD, LIGHT, ACCENT_2, MUTED = "F3F5F8", "EEF5FC", "DCEBFA", "E7EBF0"  # поверхности: нейтральная, акцентная, сильная, приглушённая
ZEBRA, BORDER, WHITE = "F8FAFC", "E2E8F0", "FFFFFF"
# Статусы (прежние имена оставлены, чтобы не переписывать слайды): «да» — сильная синяя поверхность,
# «риск» и «нет» — приглушённая серая; смысл несут слова в ячейке и на плашке
GREEN, GREEN_TEXT = ACCENT_2, BLUE_DEEP
AMBER, AMBER_TEXT = MUTED, NAVY
PINK, RED = MUTED, NAVY
TABLE_STYLE = "{5940675A-B579-460E-94D1-54222C63F5DA}"  # как у таблиц Спринта 1
FONT = {"regular": "Inter", "medium": "Inter Medium", "semibold": "Inter SemiBold"}
X0, W0 = 0.25, 9.41  # левый край и ширина контента, как в Спринте 1
TRY_X, TRY_Y, TRY_W = 5.05, 0.33, 4.6  # плашка «Попробовать» на титуле — справа от логотипов

prs = Presentation(str(SRC))
N_TEMPLATE = len(prs.slides)
TITLE_SLIDE, BASE_SLIDE = 0, 11  # титул и слайд с заголовком и логотипами (Спринт 1: «Работающий MVP»)
KEEP_ON_BASE = {2, 3}  # id заголовка и картинки с логотипами


# ---------- Копирование слайдов шаблона ----------
def dup_slide(src_idx: int, keep_ids: set[int] | None = None):
    """Копия слайда шаблона в конец: фон, картинки, фигуры (только keep_ids, если задано)."""
    src = prs.slides[src_idx]
    new = prs.slides.add_slide(src.slide_layout)
    for sh in list(new.shapes):
        sh._element.getparent().remove(sh._element)
    rid_map = {}
    for rId, rel in src.part.rels.items():
        if rel.reltype.endswith("/slideLayout") or rel.reltype.endswith("/notesSlide"):
            continue
        if rel.is_external:
            rid_map[rId] = new.part.relate_to(rel.target_ref, rel.reltype, is_external=True)
        else:
            rid_map[rId] = new.part.relate_to(rel.target_part, rel.reltype)

    def remap(el):
        for node in el.iter():
            for attr in (qn("r:embed"), qn("r:id"), qn("r:link")):
                if node.get(attr) in rid_map:
                    node.set(attr, rid_map[node.get(attr)])
        return el

    for el in src.shapes._spTree.iterchildren():
        if el.tag in (qn("p:nvGrpSpPr"), qn("p:grpSpPr")):
            continue
        c_nv = el.find(".//" + qn("p:cNvPr"))
        if keep_ids is not None and (c_nv is None or int(c_nv.get("id")) not in keep_ids):
            continue
        new.shapes._spTree.append(remap(copy.deepcopy(el)))
    bg = src._element.cSld.find(qn("p:bg"))
    if bg is not None:
        new._element.cSld.insert(0, remap(copy.deepcopy(bg)))
    return new


def set_text_keep_style(shape, text: str) -> None:
    """Текст фигуры шаблона с форматированием её первого run'а."""
    par = shape.text_frame.paragraphs[0]
    runs = par.runs
    runs[0].text = text
    for r in runs[1:]:
        r._r.getparent().remove(r._r)
    for p in shape.text_frame.paragraphs[1:]:
        p._p.getparent().remove(p._p)


def content_slide(title: str, subtitle: str | None = None):
    slide = dup_slide(BASE_SLIDE, KEEP_ON_BASE)
    for sh in slide.shapes:
        if sh.shape_id == 2:
            set_text_keep_style(sh, title)
    if subtitle:
        text(slide, 0.24, 0.66, 9.40, 0.36, [(subtitle, 11, "regular", GREY)])
    return slide


# ---------- Фигуры в стиле деки ----------
def _no_shadow(shape) -> None:
    shape.shadow.inherit = False


def _runs(par, parts, size, weight, color):
    """parts — строка или список (текст, вес, цвет[, размер]) для смешанного начертания в одной строке."""
    if isinstance(parts, str):
        parts = [(parts, weight, color)]
    for part in parts:
        t, w, c = part[:3]
        r = par.add_run()
        r.text = t
        r.font.size = Pt(part[3] if len(part) > 3 else size)
        r.font.name = FONT[w]
        r.font.color.rgb = RGBColor.from_string(c)


def num(value: str, id_: str, weight="semibold", color=TEXT):
    """Число и мелкий серый ID реестра рядом: «60%  [N-E02]». check_numbers.py сверяет пару с реестром."""
    return [(value, weight, color), (f" [{id_}]", "regular", GREY, 7.5)]


def say(slide, speech: str) -> None:
    """Что сказать на слайде — в заметки докладчика (в PDF и HTML не попадает)."""
    slide.notes_slide.notes_text_frame.text = speech


def _fill_tf(tf, paras, align, anchor, inset):
    tf.word_wrap = True
    tf.auto_size = None
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(inset)
    tf.margin_top = tf.margin_bottom = Inches(inset)
    for i, (parts, size, weight, color, *after) in enumerate(paras):
        par = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        par.alignment = align
        par.space_after = Pt(after[0] if after else 3)
        par.space_before = Pt(0)
        par.line_spacing = 1.0
        _runs(par, parts, size, weight, color)


def text(slide, x, y, w, h, paras, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, inset=0.0):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    _fill_tf(tb.text_frame, paras, align, anchor, inset)
    return tb


def box(slide, x, y, w, h, fill, paras=(), align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, inset=0.14, radius=0.07):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.adjustments[0] = min(0.5, radius / min(w, h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = RGBColor.from_string(fill)
    sh.line.fill.background()
    _no_shadow(sh)
    if paras:
        _fill_tf(sh.text_frame, list(paras), align, anchor, inset)
    return sh


def card(slide, x, y, w, h, title, body, fill=CARD, title_color=TEXT, body_size=10.5, title_size=12):
    paras = [(title, title_size, "semibold", title_color, 4)]
    for line in ([body] if isinstance(body, str) else body):
        paras.append((line, body_size, "regular", TEXT, 3))
    return box(slide, x, y, w, h, fill, paras)


def pill(slide, x, y, label, kind, h=0.26, size=9):
    fill, color = {"ok": (BLUE, WHITE), "bank": (ACCENT_2, BLUE_DEEP), "law": (AMBER, AMBER_TEXT),
                   "no": (PINK, RED), "plan": (LIGHT, NAVY)}[kind]
    upper = sum(ch.isupper() for ch in label)
    w = 0.24 + (len(label) + 0.3 * upper) * size * 0.0082
    sh = box(slide, x, y, w, h, fill, [(label, size, "semibold", color, 0)], align=PP_ALIGN.CENTER,
             anchor=MSO_ANCHOR.MIDDLE, inset=0.02, radius=h / 2)
    sh.text_frame.word_wrap = False
    return w


def flow(slide, y, h, steps, highlight=None):
    """Цепочка плашек со стрелками «→» между ними, как в деке Спринта 1 (слайд про лестницу продуктов)."""
    gap = 0.30
    w = (W0 - gap * (len(steps) - 1)) / len(steps)
    for i, (title, sub) in enumerate(steps):
        x = X0 + i * (w + gap)
        hl = i == highlight
        fill, c1, c2 = (BLUE, WHITE, WHITE) if hl else (CARD, TEXT, GREY)
        paras = [(title, 11.5, "semibold", c1, 2)]
        if sub:
            paras.append((sub, 9.5, "regular", c2, 0))
        box(slide, x, y, w, h, fill, paras, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, inset=0.08)
        if i:
            text(slide, x - gap, y, gap, h, [("→", 16, "regular", BLUE, 0)], align=PP_ALIGN.CENTER,
                 anchor=MSO_ANCHOR.MIDDLE)


STRIP_BOTTOM = 4.98  # общая нижняя кромка вывода на всех слайдах (редизайн 26.11)
FOOTER_Y = 5.12      # подвал: источник одной-двумя строками, левее номера слайда


def strip(slide, y, h, message, fill=LIGHT, color=BLUE, size=12):
    """Вывод внизу слайда. Опускается к общей кромке STRIP_BOTTOM, если контент кончился выше: так выводы стоят
    на одной высоте от слайда к слайду; y — верхняя граница, выше которой вывод не поднимается."""
    y = max(y, STRIP_BOTTOM - h)
    return box(slide, X0, y, W0, h, fill, [(message, size, "semibold", color, 0)], anchor=MSO_ANCHOR.MIDDLE,
               inset=0.16)


def note(slide, y, message, h=0.3):
    """Источник или оговорка — всегда в подвале на FOOTER_Y (y оставлен для совместимости вызовов)."""
    return text(slide, X0, FOOTER_Y, 8.2, 0.3, [(message, 8, "regular", GREY, 0)])


def _tc_style(tc, fill: str) -> None:
    tcPr = tc.get_or_add_tcPr()
    for child in list(tcPr):
        tcPr.remove(child)
    tcPr.set("marL", "54864"), tcPr.set("marR", "54864"), tcPr.set("marT", "32004"), tcPr.set("marB", "32004")
    tcPr.set("anchor", "ctr")
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        ln = etree.SubElement(tcPr, qn(tag), w="6350")
        sf = etree.SubElement(ln, qn("a:solidFill"))
        etree.SubElement(sf, qn("a:srgbClr"), val=BORDER)
    sf = etree.SubElement(tcPr, qn("a:solidFill"))
    etree.SubElement(sf, qn("a:srgbClr"), val=fill)


STATUS_FILL = {"ok": GREEN, "bank": LIGHT, "law": AMBER, "no": PINK, "plan": LIGHT}


def table(slide, x, y, col_w, header, rows, row_h=0.46, size=9.5):
    """Таблица как в Спринте 1. Ячейка — строка, список частей (см. _runs) или (текст, статус): статус красит
    ячейку (ok, bank, law, no)."""
    shape = slide.shapes.add_table(len(rows) + 1, len(col_w), Inches(x), Inches(y), Inches(sum(col_w)),
                                   Inches(row_h * (len(rows) + 1)))
    tbl = shape.table
    tblPr = tbl._tbl.find(qn("a:tblPr"))
    tblPr.set("firstRow", "0"), tblPr.set("bandRow", "0")
    style = tblPr.find(qn("a:tableStyleId"))
    if style is None:
        style = etree.SubElement(tblPr, qn("a:tableStyleId"))
    style.text = TABLE_STYLE
    for i, w in enumerate(col_w):
        tbl.columns[i].width = Inches(w)
    for r in range(len(rows) + 1):
        tbl.rows[r].height = Inches(row_h)
    for c, h in enumerate(header):
        cell = tbl.cell(0, c)
        _tc_style(cell._tc, LIGHT)
        cell.text_frame.paragraphs[0].text = ""
        _runs(cell.text_frame.paragraphs[0], h, size, "semibold", NAVY)
    for r, row in enumerate(rows, 1):
        base = WHITE if r % 2 else ZEBRA
        for c, value in enumerate(row):
            label, status = (value, None) if isinstance(value, (str, list)) else value
            cell = tbl.cell(r, c)
            _tc_style(cell._tc, STATUS_FILL.get(status, base))
            cell.text_frame.word_wrap = True
            cell.text_frame.paragraphs[0].text = ""
            _runs(cell.text_frame.paragraphs[0], label, size, "medium" if c == 0 else "regular", TEXT)
    return shape


# ---------- Слайды ----------
def title_slide():
    slide = dup_slide(TITLE_SLIDE)
    for sh in slide.shapes:
        if sh.has_text_frame and "Спринт 1" in sh.text_frame.text:
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    r.text = r.text.replace("Спринт 1", "Спринт 2")
    # QA-сессия 26.11: «ярко подсветите в презентации, где можно зайти и попробовать» — уже на титуле
    box(slide, TRY_X, TRY_Y, TRY_W, 0.46, WHITE, [([("Попробовать: ", "semibold", BLUE), ("nexus-start.ru", "semibold", NAVY),
                                                    (" · логин жюри — на диске", "regular", TEXT)], 11, "regular", TEXT, 0)],
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, inset=0.1, radius=0.23)


def draft(title: str, show: str, source: str, waits: str):
    """Заглушка по каркасу П8: видно, что это черновик, и что в него положить."""
    slide = content_slide(title)
    pill(slide, X0, 1.0, f"ЧЕРНОВИК · {waits}", "no", h=0.3, size=9.5)
    card(slide, X0, 1.45, W0, 1.55, "Что показать", [show, "", f"Источник: {source}"], body_size=11, title_size=13)
    note(slide, 3.2, "Каркас и правила подачи — docs/pitch/sprint2_outline.md. Каждое число — с ID из "
                      "docs/business/numbers.md; меры защиты — только со статусом из docs/security/claims.md.")


def data_map():
    slide = content_slide("Какие данные и куда идут",
                          "Вариант А: перевод останавливает антифрод банка, модель «Старта» работает в теневом режиме")
    flow(slide, 1.12, 0.9, [
        ("Клиент 14–22", "перевод в ВТБ Онлайн"),
        ("Антифрод банка", "решает остановить"),
        ("Событие остановки", "причины — без порогов"),
        ("Экран «Старта»", "объяснение и «Безопасный выход»"),
        ("Обращение", "оператор банка"),
    ], highlight=3)
    text(slide, X0, 2.2, W0, 0.3, [("Побочные маршруты тоже входят в карту", 12, "semibold", TEXT, 0)])
    w, gap = (W0 - 3 * 0.15) / 4, 0.15
    for i, (t, b) in enumerate([
        ("Щит и ассистент", "Текст присылает клиент. В LLM — только маскированный, без имён. Не хранится"),
        ("Журналы и метрики", "ПДн в журналах маскируются; события — без текстов сообщений"),
        ("Теневая модель", "Считает риск по обезличенной истории. Клиенту не показывается — только отчёт пилота"),
        ("Родитель и обращения", "Родителю — только факт высокого риска. Скриншоты — в обращении, по согласию"),
    ]):
        card(slide, X0 + i * (w + gap), 2.55, w, 1.35, t, b, body_size=10, title_size=11.5)
    strip(slide, 4.05, 0.6, "Самое чувствительное — переписка подростка с вербовщиком. «Старт» её у себя "
                            "не хранит: ни текст из Щита, ни скриншоты (C02, C03)")
    note(slide, 4.78, "Что передаётся на каждой стрелке, зачем и кому — docs/security/schemes.md, раздел 2. "
                      "В демо антифрода нет: остановку изображает наша модель.")


def in_code():
    slide = content_slide("Защита в коде и чем она проверена",
                          "Только меры со статусом «есть тест» в реестре утверждений docs/security/claims.md")
    table(slide, X0, 1.1, [2.55, 1.75, 1.95], ["Мера", "Где в коде", "Чем проверено"], [
        ["Герой видит и меняет только свои данные (C30)", "security/access.py", ("тесты C30: чужой герой — отказ", "ok")],
        ["До LLM маскируются карты и телефоны, имён нет (C15, C63)", "services/pii.py, assistant.py", ("тесты C15: 23 вида; C63", "ok")],
        ["Плохой ответ LLM заменяется шаблоном (C14, C51)", "services/llm_guard.py", ("тесты C14, C51", "ok")],
        ["Текст Щита и скриншоты не храним (C02, C03)", "api/shield.py, api/sos.py", ("тесты S1, S2", "ok")],
        ["Стенд закрыт входом, входы в журнале (C54–C60, C64)", "security/auth.py, nginx", ("тесты C54–C60, C64", "ok")],
        ["Журнал действий с защитой от подделки (C32)", "services/audit.py", ("тесты S18–S20", "ok")],
        ["Всё работает без интернета (C20)", "CI", ("тесты с запретом сети", "ok")],
    ], row_h=0.44)
    card(slide, 6.55, 1.1, 3.11, 3.52, "Не проверено", [
        "Анализ уязвимостей по ОУД 4 — с банком до этапа 1 пилота",
        "Отказоустойчивость: восстановление стенда после сбоя",
        "Щит: ложные срабатывания на реальной обычной переписке не мерили",
        "Кто даёт согласие в 14–17 — юристы банка (L3)",
    ], fill=PINK, title_color=RED, body_size=10)
    note(slide, 4.75, "Тесты безопасности пишет отдельная сессия по тексту утверждения, а не по коду. "
                      "Шифрование, роли сотрудников и SIEM — меры банка (C33–C35), не продукта. "
                      "Модель угроз — docs/security/threat_model.md.")


def ai_boundary():
    slide = content_slide("ИИ не решает, кому доступны данные",
                          "LLM по умолчанию выключена; если банк включит — только on-prem модель в контуре (C21, C22)")
    flow(slide, 1.12, 0.9, [
        ("Клиент", "вопрос или сообщение"),
        ("Сессия героя", "только свои данные · C30"),
        ("Маскирование", "карты, телефоны, документы, имена · C15, C63"),
        ("LLM", "только текст объяснения"),
        ("Проверка ответа", "плохой ответ → шаблон · C14, C51"),
    ], highlight=3)
    w = (W0 - 0.15) / 2
    card(slide, X0, 2.25, w, 1.6, "Вердикт ставит классификатор, а не LLM",
         ["LLM не может изменить уровень риска, тип схемы и последствия — это проверяет тест (C10). "
          "Законы — только из content/legal.json со ссылкой на источник (C13)."], body_size=10.5)
    card(slide, X0 + w + 0.15, 2.25, w, 1.6, "Рекомендация отделена от исполнения",
         ["LLM не переводит деньги и не меняет данные. Экран, который стоит открыть, выбирают правила; "
          "кнопку нажимает человек."], body_size=10.5)
    strip(slide, 4.05, 0.6, "Чужие данные отсекает проверка в приложении ещё до запроса, поэтому в модель они "
                            "не попадают")
    note(slide, 4.8, "Без LLM всё работает на шаблонах (C11). Подробнее — docs/security/schemes.md, раздел 10.")


def access_matrix():
    slide = content_slide("Кто что видит: матрица доступа",
                          "Право проверяется по принадлежности данных, а не только по роли")
    table(slide, X0, 1.1, [1.6, 1.95, 1.75, 1.95, 2.16], ["Участник", "Смотреть", "Изменять", "Граница данных", "Статус"], [
        ["Клиент 14–22", "Свои операции и обращения", "Свои переводы и цели", "Свой счёт", ("демо: тест C30", "ok")],
        ["Родитель 14–17", "Факт высокого риска", "Ничего", "Без переписки и трат", ("банк · C40, C41", "bank")],
        ["Оператор КЦ", "Обращение и вложения", "Статус обращения", "Назначенное обращение", ("банк · C34", "bank")],
        ["Антифрод-аналитик", "Обезличенные события", "Пороги — по процедуре", "Без переписки", ("банк · C34", "bank")],
        ["Администратор", "По процедуре", "По процедуре", "Контролируемый доступ", ("банк · C33; журнал C32", "bank")],
        ["LLM", "Маскированный запрос без имён", "Ничего", "Только свой герой", ("тест · C10, C15, C63", "ok")],
    ], row_h=0.42)
    w = (W0 - 2 * 0.15) / 3
    for i, (t, b) in enumerate([
        ("Именная запись", "На стенде у каждого свой логин; входы и выходы — в журнале (C64)"),
        ("Второй фактор", "Есть в ВТБ Онлайн. На стенде нет: там только синтетика"),
        ("Срок и отзыв", "Вход живёт 12 ч; логин удалили — все входы закрыты (C56)"),
    ]):
        card(slide, X0 + i * (w + 0.15), 4.2, w, 1.0, t, b, body_size=10, title_size=11.5)


def bank_boundary():
    slide = content_slide("Где граница с банком",
                          "Матрица применимости: требование → почему относится → решение → кто отвечает")
    table(slide, X0, 1.1, [2.15, 2.25, 2.85, 2.16], ["Требование", "Почему относится", "Решение", "Кто отвечает"], [
        ["152-ФЗ: цель и основание", "Операции и переписка подростков", "Своя цель у каждой обработки; согласие — отдельно (ч. 1 ст. 9)",
         ("юристы ВТБ · L3", "law")],
        ["161-ФЗ, ч. 3.6 ст. 8", "Экран на остановках антифрода", "Объяснение и рекомендации — обязанность банка, мы делаем их понятными",
         ("юристы ВТБ · L1, L2", "law")],
        ["115-ФЗ, п. 6 ст. 7", "Экран объясняет остановку", "Причины — через поведение клиента, без мер ПОД/ФТ", ("тест · C42, C43", "ok")],
        ["Внешний сервис (LLM)", "Текст Щита и вопросы ассистенту", "Выключена; в контуре — on-prem; маскирование до отправки",
         ("тест · C15, C21", "ok")],
        ["152-ФЗ, ч. 5 ст. 18", "ПДн граждан РФ", "Базы — в контуре ВТБ; стенд — у российского провайдера, только синтетика",
         ("банк · C23", "bank")],
        ["152-ФЗ, ч. 3.1 ст. 21", "Утечка ПДн клиентов", "Роскомнадзору — 24 и 72 ч от выявления; уведомляет ВТБ",
         ("банк; журнал C32", "bank")],
    ], row_h=0.44)
    strip(slide, 4.47, 0.42, "Оператор ПДн — ВТБ. Команда в пилоте обрабатывает данные по поручению (ч. 3 ст. 6 152-ФЗ)",
          size=11.5)
    # Пробелы — из «⚠️ Пробелы стенда» в docs/security/standards.md (Б8); закрыли пробел — убрать его отсюда
    text(slide, X0, FOOTER_Y - 0.04, 8.2, 0.34, [([
        ("Сопоставили с ГОСТ Р 57580.1 и приказом ФСТЭК № 21: ", "semibold", TEXT),
        ("что закрывает продукт, что стенд, что банк. Пробелы названы: на стенде нет отключения после бездействия "
         "и второго фактора — это меры ВТБ Онлайн; анализ уязвимостей по ОУД 4 — до пилота "
         "(docs/security/standards.md).", "regular", GREY),
    ], 8, "regular", GREY, 0)])


def pilot_checklist():
    slide = content_slide("Готовность к первому пилоту",
                          "Чек-лист по воркшопу «Защита данных»: что спроектировано, что проверено и что осталось")
    w, gap, h = (W0 - 2 * 0.15) / 3, 0.15, 1.82
    items = [
        ("Данные", "Карта данных и цель у каждой обработки", [("готово", "ok")]),
        ("Основание", "Оператор — ВТБ, мы — по поручению; основания — у юристов", [("L1–L3 юристам", "law")]),
        ("Маршруты", "LLM, журналы, обращения, родитель, теневая модель — на карте", [("готово", "ok"), ("резервные копии", "no")]),
        ("Права", "Демо: только свой герой. Банк: матрица доступа → IdM", [("тест · C30", "ok"), ("банк · C34", "bank")]),
        ("Завершение", "Текст и скриншоты не храним; журналы — 3 × 10 МБ; логин жюри — отозвать",
         [("тест · C02, C03", "ok"), ("после оценки", "plan")]),
        ("Проверка", "make security-check — отчёт с коммитом, в CI на каждом изменении",
         [("тесты в CI", "ok"), ("отчёт с коммитом", "ok")]),
    ]
    for i, (t, b, pills) in enumerate(items):
        x, y = X0 + (i % 3) * (w + gap), 1.1 + (i // 3) * (h + gap)
        card(slide, x, y, w, h, t, b, title_color=BLUE, title_size=13, body_size=10.5)
        px = x + 0.14
        for label, kind in pills:
            px += pill(slide, px, y + h - 0.42, label, kind) + 0.08
    note(slide, 4.98, "Синяя плашка — сделано или проверено тестом, голубая — мера банка, серая — решают юристы "
                      "или ещё осталось.")


def circle(slide, x, y, d, label, fill=BLUE, color=WHITE, size=13):
    sh = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    sh.fill.solid()
    sh.fill.fore_color.rgb = RGBColor.from_string(fill)
    sh.line.fill.background()
    _no_shadow(sh)
    _fill_tf(sh.text_frame, [(label, size, "semibold", color, 0)], PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, 0.0)
    return sh


def story():
    """Слайд 2 — история Артёма по шагам (sprint2_slides.md, раздел 2)."""
    slide = content_slide("Артёму 16, и ему предложили «подработку»",
                          "Сценарий из нашего демо повторяет настоящую схему вербовки дропов")
    steps = [
        ("Предложение", ["«Ищем ребят на подработку, без опыта, 3–5к в день»"], CARD, TEXT, BLUE),
        ("Чужие деньги", ["От незнакомца приходят 30 000 ₽.", "«Переведи 27 000 по номеру, 3к твои. Только быстро»"],
         CARD, TEXT, BLUE),
        ("Банк останавливает", ["Антифрод банка останавливает перевод"], LIGHT, NAVY, BLUE),
        ("«Старт» объясняет", ["Стандартное окно не говорит, что делать с чужими деньгами.",
                               "«Старт» говорит: «Похоже, через вашу карту хотят провести чужие деньги», и даёт "
                               "одну кнопку «Вернуть деньги через банк»"], BLUE, WHITE, WHITE),
    ]
    widths, gap, y, h = [2.0, 2.0, 2.0, 2.81], 0.2, 1.12, 3.0
    x = X0
    for i, ((head, body, fill, color, dot), w) in enumerate(zip(steps, widths)):
        box(slide, x, y, w, h, fill)
        circle(slide, x + 0.16, y + 0.16, 0.38, str(i + 1), fill=WHITE if fill == BLUE else dot,
               color=BLUE if fill == BLUE else WHITE)
        paras = [(head, 13, "semibold", color, 6)] + [(b, 11.5, "regular", color, 6) for b in body]
        text(slide, x + 0.16, y + 0.68, w - 0.32, h - 0.8, paras)
        x += w + gap
    strip(slide, 4.0, 0.6, "Банк уже останавливает такой перевод. «Старт» отвечает за то, что подросток увидит в эту секунду "
                           "и что сделает дальше", size=12)
    note(slide, 0, [("Суммы — из сценария демо. ", "regular", GREY), *num("С 16 лет", "N-P07", "regular", GREY),
                    (" за такой перевод отвечают по ст. 187 УК.", "regular", GREY)])
    say(slide, "Это сценарий из нашего демо, и он повторяет настоящую схему. Банк уже останавливает такой перевод. "
               "Мы отвечаем на вопрос, что подросток увидит в эту секунду и что сделает дальше.")


def jury_questions():
    """Слайд 3 — три вопроса жюри Спринта 1 и ответы (sprint2_slides.md, раздел 3; docs/sprint2/progress.md)."""
    slide = content_slide("Вопросы жюри после Спринта 1", "Что спросили и что мы сделали")
    table(slide, X0, 1.12, [2.3, 7.11], ["Вопрос жюри", "Ответ в Спринте 2"], [
        ["Откуда эффект?", [("Два измеримых множителя: антифрод останавливает перевод в ", "regular", TEXT),
                            *num("60%", "N-E02"), (" дроп-кейсов, экран «Старта» спасает ", "regular", TEXT),
                            *num("25%", "N-E08"), (" из них", "regular", TEXT)]],
        ["На что инвестиции?", [*num("67,2 млн ₽", "N-F01"),
                                (" разложены на три этапа пилота, после каждого банк решает, продолжать ли",
                                 "regular", TEXT)]],
        ["Как пилотировать?", [("Теневой режим, затем A/B на ", "regular", TEXT), *num("6 месяцев", "N-K02"),
                               ("; решение — по порогу безубыточности", "regular", TEXT)]],
    ], row_h=0.72, size=12.5)
    strip(slide, 4.12, 0.6, "В первом спринте эффект был одним допущением. Теперь каждое число лежит в реестре "
                            "с формулой и способом проверки на пилоте", size=12)
    note(slide, 4.85, "Подробно — docs/sprint2/progress.md: «заявлено → сейчас» по каждому критерию; "
                      "реестр чисел — docs/business/numbers.md.")
    say(slide, "В первом спринте эффект был одним допущением. Теперь каждое число лежит в реестре с формулой "
               "и способом проверки на пилоте.")


def before_after():
    """Слайд 4 — экран после отмены: было / стало. Итог теста экрана и опросов Спринта 2 (surveys_sprint2.md)."""
    slide = content_slide("Новый экран после отмены перевода", "Было и стало: переделали по тесту с подростками 14–17")
    img_h = 3.82
    for i, (label, kind, name) in enumerate([("Было · Спринт 1", "plan", "after_cancel_A.png"),
                                             ("Стало · после опросов", "ok", "after_cancel_B2.png")]):
        x = X0 + i * 2.0
        pill(slide, x, 1.05, label, kind, h=0.28, size=9.5)
        pic = slide.shapes.add_picture(str(SCREENS / name), Inches(x), Inches(1.43), height=Inches(img_h))
        pic.line.color.rgb = RGBColor.from_string(BORDER)
        pic.line.width = Pt(0.75)
    x, w = 4.3, W0 - (4.3 - X0)
    card(slide, x, 1.05, w, 0.86, "Было", "Окно закрылось, внизу «Перевод отменён». Что делать с 30 000 ₽ на карте, "
                                          "не сказано", body_size=10.5, title_size=11.5)
    card(slide, x, 2.01, w, 1.08, "Стало", "Главное наверху: «Эти деньги чужие. Не тратьте и не возвращайте их сами». "
                                           "Сумма, от кого и одна кнопка «Вернуть деньги через банк»",
         fill=LIGHT, title_color=BLUE, body_size=10.5, title_size=11.5)
    card(slide, x, 3.19, w, 0.86, "Почему", "Проанализировали опросы: подростки не понимали, что сделает главная "
                                            "кнопка. Сократили текст и сделали экран читаемее", fill=GREEN,
         title_color=GREEN_TEXT, body_size=10.5, title_size=11.5)
    box(slide, x, 4.15, w, 1.1, LIGHT)
    pill(slide, x + 0.14, 4.27, "ТЕСТ ЭКРАНА · подростки 14–17", "ok", h=0.26, size=9)
    text(slide, x + 0.14, 4.6, w - 0.28, 0.62, [
        ("Поняли главную кнопку: 5 из 11 до правки → 15 из 18 после", 10.5, "semibold", TEXT, 2),
        ("Разные участники, тенденция. Источник: docs/research/sprint2/surveys_sprint2.md [N-R13, N-R15]", 9.5,
         "regular", GREY, 0)])


def check_report():
    """Итог `make security-check` из docs/security/check_report.md: коммит, дата, разделы."""
    t = REPORT.read_text(encoding="utf-8")
    commit = re.search(r"\|\s*Коммит\s*\|\s*`([0-9a-f]{7})", t)
    when = re.search(r"\|\s*Когда\s*\|\s*([\d.]+)", t)
    rows = []
    section = t.split("## 1.", 1)[1].split("## 2.", 1)[0]
    for line in section.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 3 or cells[0] in ("Раздел", "") or cells[0].startswith("-"):
            continue
        name = re.sub(r"\s*со статусом ✅ и тестом", " с тестом", cells[0])
        result = re.sub(r"тесты пропущены на этой платформе: (C\d+(?:, C\d+)*)", r"\1 — в CI на Linux", cells[2])
        rows.append((name, result, "ok" if cells[1].startswith("✅") else "no"))
    return {"ok": "**Итог: всё прошло**" in t, "commit": commit.group(1) if commit else "?",
            "when": when.group(1) if when else "?", "rows": rows}


def security_check():
    """Слайд 20 — одна команда проверяет все утверждения (sprint2_slides.md, раздел 20)."""
    rep = check_report()
    slide = content_slide("Все проверки — одной командой",
                          "make security-check: тот же отчёт собирает CI на каждом изменении")
    w_left, gap = 4.3, 0.15
    for i, (t, b) in enumerate([
        ("Тесты и реестр", "Прогоняет все тесты и сверяет их с реестром: у каждого утверждения «в коде, есть тест» "
                           "тест найден и прошёл"),
        ("Конфигурация стенда", "Секреты без значений по умолчанию, наружу только nginx, контейнеры без привилегий, "
                                "ротация журналов"),
        ("Журнал действий", "Подделывает журнал и проверяет, что подделку видно"),
        ("Отчёт с коммитом", "Номер коммита и дата — в отчёте; CI собирает его на каждом изменении"),
    ]):
        card(slide, X0, 1.1 + i * (0.8 + 0.1), w_left, 0.8, t, b, body_size=10, title_size=11.5)
    x, w = X0 + w_left + gap, W0 - w_left - gap
    box(slide, x, 1.1, w, 3.5, CARD)
    text(slide, x + 0.14, 1.2, w - 0.28, 0.3, [([("docs/security/check_report.md", "semibold", TEXT),
                                                  (f" · коммит {rep['commit']} · {rep['when']}", "regular", GREY)],
                                                 10, "regular", GREY, 0)])
    pill(slide, x + 0.14, 1.55, "Итог: всё прошло" if rep["ok"] else "Итог: есть ошибки", "ok" if rep["ok"] else "no",
         h=0.3, size=10)
    table(slide, x + 0.14, 2.0, [2.1, w - 0.28 - 2.1], ["Что проверено", "Результат"],
          [[name, (result, status)] for name, result, status in rep["rows"]], row_h=0.42, size=9)
    strip(slide, 4.75, 0.55, "Каждое утверждение о защите данных — строка в реестре с тестом, и одна команда "
                             "проверяет их все", size=11.5)
    say(slide, "Каждое утверждение о защите данных — строка в реестре, у неё есть тест, и одна команда проверяет "
               "их все. Отчёт с номером коммита собирает и CI.")


def architecture():
    """Слайд 11 — архитектура фазы 1, вариант А (sprint2_slides.md, раздел 11; docs/tech/architecture.md)."""
    slide = content_slide("«Старт» стоит рядом с платежом, а не в нём",
                          "Архитектура фазы 1, вариант А: событие идёт в одну сторону — из антифрода в «Старт»")
    y, h = 1.1, 1.85
    w1, wa, w2, wb = 2.6, 1.1, 3.05, 0.3
    w3 = W0 - w1 - wa - w2 - wb
    x1, x2 = X0, X0 + w1 + wa
    x3 = x2 + w2 + wb
    box(slide, x1, y, w1, h, CARD, [("Путь платежа · банк", 12, "semibold", TEXT, 6),
                                    ("Клиент 14–22 переводит деньги", 10.5, "regular", TEXT, 4),
                                    ("Антифрод банка решает остановить", 10.5, "regular", TEXT, 4),
                                    ("Перевод остановлен", 10.5, "semibold", TEXT, 0)])
    text(slide, x1 + w1, y + 0.45, wa, 0.3, [("событие остановки", 9, "semibold", BLUE, 0)], align=PP_ALIGN.CENTER)
    text(slide, x1 + w1, y + 0.68, wa, 0.45, [("→", 24, "regular", BLUE, 0)], align=PP_ALIGN.CENTER,
         anchor=MSO_ANCHOR.MIDDLE)
    text(slide, x1 + w1, y + 1.16, wa, 0.5, [("обратного", 9, "regular", RED, 0), ("канала нет", 9, "regular", RED, 0)],
         align=PP_ALIGN.CENTER)
    box(slide, x2, y, w2, h, BLUE, [("«Старт» · в контуре ВТБ", 12, "semibold", WHITE, 6),
                                    ("Сервис объяснений без состояния", 10.5, "regular", WHITE, 4),
                                    ("Причины для экрана: CatBoost + SHAP", 10.5, "regular", WHITE, 4),
                                    ("Тексты: legal.json и шаблоны", 10.5, "regular", WHITE, 4),
                                    ("«Безопасный выход»", 10.5, "regular", WHITE, 4),
                                    ("Теневая модель → отчёт пилота", 10.5, "regular", WHITE, 0)])
    text(slide, x2 + w2, y, wb, h, [("↔", 16, "regular", GREY, 0)], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    box(slide, x3, y, w3, h, LIGHT, [("Системы банка", 12, "semibold", NAVY, 6),
                                     ("История операций — чтение, не копия", 10.5, "regular", TEXT, 4),
                                     ("API банка: возврат, пауза, обращение", 10.5, "regular", TEXT, 4),
                                     ("SIEM: журнал действий (C32)", 10.5, "regular", TEXT, 0)])
    w = (W0 - 2 * 0.15) / 3
    for i, (t, b) in enumerate([
        ("Решает антифрод", ["Перевод останавливает антифрод банка, как сейчас. «Старт» получает событие и показывает "
                             "экран, а его модель пока считает риск в теневом режиме"]),
        ("Нагрузка — остановки", [[("Около ", "regular", TEXT), *num("30 тыс. остановок в год", "N-T07", "regular"),
                                   (", а одно ядро объясняет ", "regular", TEXT),
                                   *num("40 остановок в секунду", "N-T08", "regular")]]),
        ("Отказ не трогает платёж", ["Если «Старт» не ответил, клиент видит обычное окно банка. Перевод остаётся "
                                     "остановленным"]),
    ]):
        card(slide, X0 + i * (w + 0.15), 3.07, w, 1.41, t, b, body_size=10, title_size=11.5)
    strip(slide, 4.62, 0.58, "Сбой или взлом «Старта» не может ни провести перевод, ни остановить его: "
                             "обратного канала в процессинг нет", size=11.5)
    say(slide, "Сбой или взлом «Старта» не может ни провести перевод, ни остановить его: обратного канала "
               "в процессинг нет.")


def economics():
    """Экономика: три группы эффекта в терминах банка и порог (sprint2_slides.md, раздел «Экономика»;
    business_model.md, раздел 5.2). QA-сессия 26.11: банк считает всё в деньгах — время сотрудников, снижение рисков
    потерь, дополнительная выручка — и смотрит на кумулятивный эффект."""
    slide = content_slide("Откуда эффект и когда остановиться",
                          "Банк считает в деньгах: время сотрудников, снижение рисков потерь, выручка. База, 5 лет")
    groups = [
        ("Защита", "время сотрудников и риски потерь", "разбор дроп-кейсов, звонки в контакт-центр",
         "345 млн ₽", "N-F17", 345.0),
        ("Молодые клиенты", "дополнительная выручка", "удержание и привлечение", "274,2 млн ₽", "N-F18", 274.2),
        ("Новые каналы", "дополнительная выручка", "мост, «Пушкинская карта», клиенты 23+", "361,6 млн ₽", "N-F19",
         361.6),
    ]
    base, top, bar_w, gap = 4.0, 2.62, 1.42, 0.38
    text(slide, X0, 1.08, 5.5, 0.36,
         [([("Эффект за 5 лет — ", "regular", TEXT), *num("981 млн ₽", "N-F03"), (" при затратах ", "regular", TEXT),
            *num("402 млн ₽", "N-F02")], 12, "regular", TEXT, 0)])
    # Критерий «эффект и ROI»: ROI, NPV и окупаемость — рядом с итогом, а не в подвале
    kx, kg = X0, 0.12
    for label, value, id_, kw in [("ROI за 5 лет", "+144%", "N-F06", 1.5), ("NPV за 5 лет", "+302,2 млн ₽", "N-F04", 2.0),
                                  ("Окупаемость от старта", "23 мес.", "N-F07", 1.62)]:
        tile = box(slide, kx, 1.47, kw, 0.62, WHITE,
                   [(label, 8.5, "regular", GREY, 1), (num(value, id_, "semibold", BLUE), 14, "semibold", BLUE, 0)],
                   anchor=MSO_ANCHOR.MIDDLE, inset=0.1)
        tile.line.color.rgb = RGBColor.from_string(BORDER)
        tile.line.width = Pt(1)
        kx += kw + kg
    peak = max(g[5] for g in groups)
    for i, (name, money, sub, value, id_, amount) in enumerate(groups):
        x = X0 + 0.1 + i * (bar_w + gap)
        h = (base - top) * amount / peak
        first = i == 0
        bar = box(slide, x, base - h, bar_w, h, BLUE if first else LIGHT, radius=0.05)
        if first:
            _fill_tf(bar.text_frame, [("по ней — порог", 9.5, "semibold", WHITE, 0)], PP_ALIGN.CENTER,
                     MSO_ANCHOR.BOTTOM, 0.1)
        text(slide, x - 0.15, base - h - 0.32, bar_w + 0.3, 0.28, [(num(value, id_), 11, "semibold", TEXT, 0)],
             align=PP_ALIGN.CENTER)
        text(slide, x - 0.12, base + 0.07, bar_w + 0.24, 0.95, [(name, 11.5, "semibold", BLUE if first else TEXT, 1),
                                                               (money, 9, "semibold", NAVY, 1),
                                                               (sub, 9, "regular", GREY, 0)], align=PP_ALIGN.CENTER)
    x = X0 + 3 * (bar_w + gap) + 0.15
    w = W0 - (x - X0)
    box(slide, x, 1.1, w, 1.85, LIGHT, [
        ("Порог безубыточности", 12, "semibold", BLUE, 2),
        (num("18%", "N-F14", "semibold", BLUE), 26, "semibold", BLUE, 4),
        ("Столько дроп-кейсов нужно предотвратить, чтобы одна «Защита» окупила ядро. Это стоп-критерий пилота: "
         "её эффект пилот измеряет за время A/B", 10, "regular", TEXT, 0),
    ], inset=0.16)
    box(slide, x, 3.07, w, 1.3, AMBER, [
        ([("Наше базовое допущение — ", "regular", TEXT), *num("15%", "N-E01"), (", ниже порога", "regular", TEXT)],
         10.5, "regular", TEXT, 4),
        ("В базовом сценарии ядро окупается за счёт «Молодых клиентов», а «Защиту» пилот проверит отдельно", 10,
         "regular", TEXT, 0),
    ], inset=0.16)
    note(slide, 5.08, "Готовность банка платить не доказываем: показываем, из чего складывается эффект, и каждый "
                      "компонент меряем на пилоте. Числа заморожены 23.11 — finmodel.xlsx")
    say(slide, "Банк считает любое решение в деньгах. «Защита» — это время аналитиков и операторов и меньше дроп-кейсов, "
               "то есть снижение рисков потерь. «Молодые клиенты» и «Новые каналы» — дополнительная выручка. Вместе — "
               "981 миллион эффекта за 5 лет против 402 миллионов затрат: ROI плюс 144%, NPV плюс 302 миллиона, "
               "окупаемость — 23 месяца от старта проекта. Мы не утверждаем, что банк готов платить: мы "
               "показываем, из чего складывается эффект. Порог считаем только по «Защите», потому что её пилот измеряет "
               "за время A/B. Если эффект окажется меньше 18%, проект не масштабируем.")


def stop_cost():
    """Слайд 13 — стоимость одной остановки (sprint2_slides.md, раздел 13; панель «Что видит банк», П5).
    Разбивка — та же, что в frontend/src/data/stopCost.ts."""
    slide = content_slide("Одна остановка дроп-перевода для банка",
                          "Стоимость одной остановки антифрода на переводе подростка — как на панели «Что видит банк»")
    w, gap = (W0 - 0.2) / 2, 0.2
    small = lambda s: (s, 9.5, "regular", GREY, 6)
    line = lambda parts: (parts, 12, "regular", TEXT, 2)
    for i, (title, sub, lines, total, fill, color) in enumerate([
        ("Без «Старта»", "Стандартное окно — кейс случается", [
            line([("Разбор кейса — ", "regular", TEXT), *num("5 600 ₽", "N-C01", "regular")]),
            small("аналитик антифрода, звонки в контакт-центр, обжалование"),
            line("Клиент уходит после блокировки — 5 003 ₽"),
        ], num("10 603 ₽", "N-C10", "semibold", RED), PINK, RED),
        ("Со «Стартом»", "Подросток отменил перевод на экране", [
            line("Кейса нет: разбирать и обжаловать нечего"),
            small("перевод не ушёл, чужие деньги можно вернуть через банк"),
            line("Звонки, которые экран не закрыл: 60% × 250 ₽"),
            line("Клиент остаётся в банке"),
        ], num("150 ₽", "N-C11", "semibold", GREEN_TEXT), GREEN, GREEN_TEXT),
    ]):
        x = X0 + i * (w + gap)
        box(slide, x, 1.1, w, 2.25, fill, [(title, 13, "semibold", color, 1), (sub, 9.5, "regular", GREY, 10), *lines],
            inset=0.2)
        box(slide, x, 3.47, w, 0.72, WHITE if fill == LIGHT else CARD, [([("Итого  ", "regular", GREY, 11), *total], 20, "semibold", color, 0)],
            anchor=MSO_ANCHOR.MIDDLE, inset=0.18)
    strip(slide, 3.92, 0.55, [("Отменит не каждый, поэтому в среднем по всем остановкам со «Стартом» выходит ",
                               "semibold", BLUE), *num("7 990 ₽", "N-C11", "semibold", BLUE)], size=11.5)
    note(slide, 4.58, "Оценка снизу вверх по финмодели, базовый сценарий; на стенде — остановка антифрода банка "
                      "(симуляция). На пилоте проверяется по учёту затрат антифрода и контакт-центра.", h=0.45)
    say(slide, "Одна остановка дроп-перевода без «Старта» стоит банку около десяти тысяч рублей: разбор кейса и "
               "потерянный клиент. Если подросток отменил перевод на нашем экране, остаются только звонки. Не каждый "
               "отменит, поэтому в среднем выходит 7 990 рублей на остановку, и эту долю мы проверим на пилоте.")


def pilot_stages():
    """Слайд 14 — пилот по этапам (sprint2_slides.md, раздел 14; docs/business/pilot.md, раздел 1)."""
    slide = content_slide("Четыре этапа и решение после каждого",
                          "Пилот по этапам: что проверяем, когда останавливаемся и сколько денег под риском")
    table(slide, X0, 1.1, [1.75, 0.85, 2.55, 2.66, 1.6], ["Этап", "Когда", "Что проверяем", "Стоп или пауза, если",
                                                         "Стоимость"], [
        ["0. Теневой режим", "Q1 2027", "Работает ли модель на данных банка",
         "Модель не лучше правил банка или много ложных сигналов", num("20,4 млн ₽", "N-K09", "regular")],
        ["1. A/B, месяцы 1–3", "Q2 2027", "Не растут ли звонки, жалобы, ложные остановки",
         "Звонков или жалоб больше, чем в контроле → пауза", num("20,9 млн ₽", "N-K10", "regular")],
        ["2. A/B, месяцы 4–6", "Q3 2027", "Снижаются ли дроп-кейсы сильнее порога",
         "Эффект ниже порога → стоп; порог внутри интервала → ещё квартал", num("25,9 млн ₽", "N-K11", "regular")],
        ["3. Запуск", "Q4 2027", "Раздел для всех молодых клиентов", "—", "эксплуатация"],
    ], row_h=0.64, size=10)
    strip(slide, 4.35, 0.6, [("Всего до запуска — ", "semibold", BLUE), *num("67,2 млн ₽", "N-F01", "semibold", BLUE),
                             ("; в A/B около ", "semibold", BLUE), *num("500 тыс.", "N-K01", "semibold", BLUE),
                             (" молодых клиентов", "semibold", BLUE)], size=12)
    note(slide, 5.05, "Если «Старт» не окупается, остаётся дешёвый модуль: «Безопасный выход», мост и уроки без "
                      "своей модели. Подробно — docs/business/pilot.md.")
    say(slide, "Банк не покупает весь проект сразу: после каждого этапа он решает, продолжать ли, и под риском "
               "только деньги этого этапа.")


def pilot_threshold():
    """Слайд 15 — почему пилот решает по порогу (sprint2_slides.md, раздел 15; pilot.md, раздел 3)."""
    slide = content_slide("Пилот должен уметь сказать «стоп»", "Мощность A/B пересчитана: решение — по порогу "
                                                                "безубыточности, а не по «эффект есть»")
    w_left = 4.5
    card(slide, X0, 1.1, w_left, 1.0, "Прежний дизайн: 3 месяца", [
        [("Оценивал эффект с точностью ", "regular", TEXT), *num("±10,4 п. п.", "N-K13", "semibold"),
         (" и не отличал 8% от 15%", "regular", TEXT)]], fill=PINK, title_color=RED, body_size=10.5, title_size=11.5)
    card(slide, X0, 2.22, w_left, 1.0, "Дизайн пилота: 6 месяцев", [
        [("Точность ", "regular", TEXT), *num("±5,7 п. п.", "N-K12", "semibold"),
         (": по ~250 тыс. клиентов в группе", "regular", TEXT)]],
         fill=LIGHT, title_color=BLUE, body_size=10.5, title_size=11.5)
    x, w = X0 + w_left + 0.2, W0 - w_left - 0.2
    text(slide, x, 1.1, w, 0.3, [("Правило решения на 6 месяцах", 12, "semibold", TEXT, 0)])
    for i, (parts, fill, color) in enumerate([
        ([("Нижняя граница интервала выше порога ", "regular", TEXT), *num("18%", "N-F14"),
          (" → запуск", "semibold", GREEN_TEXT)], GREEN, GREEN_TEXT),
        ([("Порог внутри интервала → ", "regular", TEXT), ("продлить на квартал", "semibold", AMBER_TEXT)], AMBER,
         AMBER_TEXT),
        ([("Верхняя граница ниже порога → ", "regular", TEXT), ("стоп", "semibold", RED)], PINK, RED),
    ]):
        box(slide, x, 1.45 + i * 0.6, w, 0.5, fill, [(parts, 10.5, "regular", TEXT, 0)], anchor=MSO_ANCHOR.MIDDLE)
    box(slide, X0, 3.42, W0, 0.72, AMBER, [([("При базовом эффекте 15% вероятнее всего исход «продлить» — ", "regular",
                                               TEXT), *num("76%", "N-K14"),
                                              (". Мы закладываем это как риск сдвига запуска на квартал", "regular",
                                               TEXT)], 12, "regular", TEXT, 0)], anchor=MSO_ANCHOR.MIDDLE, inset=0.16)
    note(slide, 4.3, "Порог — доля предотвращённых дроп-кейсов, при которой одна «Защита» (разбор кейсов и звонки) "
                     "окупает ядро; её пилот измеряет за время A/B. Расчёт — docs/business/scripts/pilot_power.py.",
         h=0.45)
    say(slide, "Порог выше нашего базового допущения, поэтому вероятнее всего пилот попросит ещё квартал. Этот "
               "сдвиг запуска мы заложили в план как риск.")


def vtb_needs():
    """Слайд 16 — что нужно от ВТБ (sprint2_slides.md, раздел 16; pilot.md, разделы 2 и 4)."""
    slide = content_slide("Одна точка интеграции и семь ролей", "Что нужно от ВТБ: остальное подключается по этапам")
    w_tab = 6.0
    table(slide, X0, 1.1, [0.65, 1.95, w_tab - 2.6], ["Этап", "Кто от ВТБ", "Зачем"], [
        ["0", "Антифрод", "Событие остановки, разметка подтверждённых кейсов"],
        ["0", "Владелец данных и ИБ", "Обезличенный поток в контуре, аудит ИБ до A/B"],
        ["0", "Продукт ВТБ Онлайн", "Экран объяснения и «Безопасный выход» в приложении"],
        ["0", "Юристы и комплаенс", "Тексты экрана, граница 161-ФЗ и 115-ФЗ"],
        ["0–2", "Аналитика", "Рандомизация групп и расчёт эффекта"],
        ["1–2", "Контакт-центр", "Звонки на одну остановку: тест против контроля"],
        ["1–2", "«Детский банк»", "Перенос целей и копилки, согласие родителя"],
    ], row_h=0.44, size=10)
    x, w = X0 + w_tab + 0.15, W0 - w_tab - 0.15
    card(slide, x, 1.1, w, 3.52, "Точка интеграции", [
        [("Событие «перевод остановлен» от антифрода — без порогов и правил", "semibold", TEXT)],
        "",
        "Нагрузка — число остановок, а не переводов",
        "Возвращаем текст объяснения, причины и ссылку на «Безопасный выход»",
        "Отказ «Старта» — банк показывает свой экран, как сейчас",
    ], fill=LIGHT, title_color=BLUE, body_size=10.5, title_size=12.5)
    note(slide, 4.75, "Данные — обезличенные операции в контуре банка, без выгрузки. Подробно — docs/business/pilot.md, "
                      "разделы 2 и 4; docs/tech/architecture.md.")
    say(slide, "Обязательная точка интеграции одна — событие остановки от антифрода. Остальные роли подключаются "
               "по этапам пилота.")


def research():
    """Слайд 18 — исследование Спринта 2: подростки, родители, юрист (sprint2_slides.md, раздел 18;
    docs/research/sprint2/surveys_sprint2.md, docs/research/interviews/lawyer_interview.md)."""
    slide = content_slide("Подростки, родители и юрист",
                          "Что мы узнали в Спринте 2: онлайн-формы с согласием родителя и интервью эксперта")
    w, gap, y, h = (W0 - 2 * 0.15) / 3, 0.15, 1.1, 2.78
    cols = [
        ("Подростки 14–17", [*num("47", "N-R26", "regular", GREY), (" с письменным согласием родителя, 3 волны", "regular", GREY)],
         (num("17 из 18", "N-R24", "semibold", BLUE), 22),
         "после правки экрана поняли, что деньги чужие и их нельзя трогать",
         "В продукте: на экране «Перевод отменён» главное наверху и одна кнопка", LIGHT, BLUE),
        ("Родители 14–17", [*num("47", "N-R27", "regular", GREY), (" анкет, 2 волны", "regular", GREY)],
         (num("27 из 29", "N-R16", "semibold", BLUE), 22),
         "хотят знать о риске для ребёнка, но половина против того, чтобы видеть все его траты",
         "В продукте: сигнал родителю по отдельному согласию — факт риска и что делать, без трат и переписки", CARD, TEXT),
        ("Юрист по финансовым проектам", [("интервью 24.11", "regular", GREY)],
         ("«Сказать родителям — самый верный шаг»", 14),
         "Банк блокирует операцию и ждёт доказательств, а пошаговых инструкций почти не даёт",
         "В продукте: «Безопасный выход» готовит обращение в банк без обещаний разблокировки",
         GREEN, GREEN_TEXT),
    ]
    for i, (head, sample, (big, big_size), body, outcome, fill, color) in enumerate(cols):
        x = X0 + i * (w + gap)
        box(slide, x, y, w, h, fill, [
            (head, 12.5, "semibold", color, 1),
            (sample, 9, "regular", GREY, 8),
            (big, big_size, "semibold", BLUE if fill != GREEN else GREEN_TEXT, 4),
            (body, 10.5, "regular", TEXT, 8),
            (outcome, 10, "semibold", color, 0),
        ], inset=0.16)
    strip(slide, 4.02, 0.6, "Подросток, который считает себя жертвой, юридически может оказаться соучастником: "
                            "доказывать «не знал» — от месяца до года (юрист)", size=11.5)
    note(slide, 4.75, "Онлайн-формы: 5 секунд участник отмеряет сам; выборки до 30 человек в волне — тенденция. "
                      "Источники: docs/research/sprint2/surveys_sprint2.md, docs/research/interviews/lawyer_interview.md",
         h=0.45)
    say(slide, "Мы проверили решения на тех, для кого делаем продукт. Подростки после правки экрана понимают, что "
               "деньги чужие. Родители хотят знать о риске, но не хотят видеть все траты ребёнка, поэтому сигнал "
               "родителю — только факт и что делать. Юрист подтвердил шаги «Безопасного выхода»: сказать родителям, "
               "сохранить переписку, писать в банк и ничего не обещать.")


def product():
    """Слайд 19 — что ещё сделали в продукте (CHANGELOG, раздел «Продукт и демо»)."""
    slide = content_slide("Что ещё сделали в продукте",
                          "Доработки Спринта 2 помимо нового экрана")
    w, gap, h = (W0 - 0.15) / 2, 0.15, 1.3
    items = [
        ("Снежа ведёт подростка", ["Помощница и маскот раздела: тур по кабинету при первом входе, эмоции на "
                                   "перехвате, в «Безопасном выходе» и Щите. При «уменьшить движение» — статичная "
                                   "картинка"]),
        ("Копилка: вклад и подтверждение родителя", [[
            ("Свободная копилка или вклад на 3, 6, 12 месяцев. Подтверждение родителя — по желанию: готовы "
             "подтверждать ", "regular", TEXT), *num("13 из 18", "N-R23", "semibold"),
            (" родителей", "regular", TEXT)]]),
        ("Уроки о криптовалюте", ["Миф о лёгких деньгах и ловушка P2P — «треугольная» схема, которую юрист назвал "
                                  "главной для молодых"]),
        ("Стенд и приложение", ["Закрытый стенд по HTTPS, прогресс героев сохраняется. Приложение работает со "
                                "стендом или без сети: APK для Android, веб-версия для iPhone"]),
    ]
    for i, (t, b) in enumerate(items):
        x = X0 + (i % 2) * (w + gap)
        yy = 1.1 + (i // 2) * (h + 0.15)
        card(slide, x, yy, w, h, t, b, fill=LIGHT if i == 0 else CARD, title_color=BLUE if i == 0 else TEXT,
             body_size=10.5, title_size=12)
    strip(slide, 3.84, 0.58, "Всё это можно пройти на закрытом стенде и посмотреть в видео: путь Артёма от перехвата до «Безопасного выхода»",
          size=11.5)
    note(slide, 4.55, "Подробно — CHANGELOG.md, раздел «Спринт 2»; что изменилось по критериям — docs/sprint2/progress.md.")
    say(slide, "Кроме экрана, мы довели продукт: Снежа ведёт подростка, копилка стала вкладом с подтверждением "
               "родителя, появились уроки о криптовалюте, а стенд и приложение работают у жюри.")


def marketing():
    """Слайд 17 — маркетинговая кампания запуска (docs/business/marketing_campaign.md, реестр, раздел 12)."""
    slide = content_slide("Снежа выходит в город",
                          "Кампания запуска: 12 месяцев с Q4 2027, сценарий сверх финмодели")
    pw = 3.95
    pic = slide.shapes.add_picture(str(ROOT / "docs" / "brand" / "marketing" / "welcome_kit.jpg"), Inches(X0),
                                   Inches(1.1), width=Inches(pw))
    pic.line.color.rgb = RGBColor.from_string(BORDER)
    pic.line.width = Pt(0.75)
    text(slide, X0, 1.1 + pic.height / 914400 + 0.05, pw, 0.3,
         [("Welcome-кит к карте: конверт с фольгой, карта, стикерпак", 9, "regular", GREY, 0)])
    x, w = X0 + pw + 0.2, W0 - pw - 0.2
    items = [
        ("Билборды и ролик со Снежей", "Запуск зимой. Каждое сообщение учит защите: «Не скину код», «Это развод»"),
        ("Дропы дизайнов карт", "Мем-дизайн со Снежей раз в месяц, следующий выбирают голосованием"),
        ("Аватар из «Детского банка»", "В 14 лет аватар, цели и опыт переезжают в «Старт»"),
        ("Блогеры, «Позови друга», уроки", "Микроблогеры с маркировкой; за друга — редкий дизайн карты, не деньги"),
    ]
    for i, (t, b) in enumerate(items):
        box(slide, x, 1.1 + i * 0.57, w, 0.5, CARD if i else LIGHT, [(t, 10.5, "semibold", BLUE if i == 0 else TEXT, 1),
                                                                      (b, 9, "regular", TEXT, 0)], inset=0.1)
    y, h = 3.72, 0.78
    bw = (W0 - 2 * 0.15) / 3
    for i, (label, parts, fill, color) in enumerate([
        ("Бюджет за год", num("62,7 млн ₽", "N-MK01", "semibold", BLUE), LIGHT, BLUE),
        ("Новых и активированных клиентов", num("24,2 тыс.", "N-MK02", "semibold", BLUE), LIGHT, BLUE),
        ("NPV за 5 лет, база", num("+11,4 млн ₽", "N-MK03", "semibold", GREEN_TEXT), GREEN, GREEN_TEXT),
    ]):
        box(slide, X0 + i * (bw + 0.15), y, bw, h, fill, [(label, 9.5, "regular", GREY, 2), (parts, 17, "semibold", color, 0)],
            inset=0.12, anchor=MSO_ANCHOR.MIDDLE)
    box(slide, X0, y + h + 0.12, W0, 0.5, AMBER, [([
        ("Окупаемость ", "regular", TEXT), *num("35 мес.", "N-MK05", "semibold"),
        (". В пессимистичном сценарии кампания убыточна, поэтому после первой волны есть стоп-кран: вторую "
         "волну отменяем, если карта дороже 1 600 ₽", "regular", TEXT)], 10, "regular", TEXT, 0)], anchor=MSO_ANCHOR.MIDDLE,
        inset=0.14)
    say(slide, "Запуск выпадает на зиму, а наш маскот — снежный барс. Снежа выходит на билборды и в ролики, и каждое "
               "её сообщение учит защите: «Не скину код», «Это развод». Новый дизайн карты выходит "
               "раз в месяц, а в 14 лет аватар из «Детского банка» переезжает в «Старт». Кампания стоит 62,7 миллиона "
               "и в базовом сценарии окупается за три года; если первая волна не сработает, вторую отменяем.")


def demo_links():
    """Слайд 25 — стенд с QR-кодом, видео (П9) и репозиторий с тегом sprint-2 (П10). Пароль жюри не ставим."""
    if not QR.exists():
        raise SystemExit(f"Нет {QR.relative_to(ROOT)} — сначала python docs/pitch/deck_build/make_qr.py")
    slide = content_slide("Попробуйте сами", "Демо и ссылки: закрытый стенд, видео и код")
    w = 5.55
    card(slide, X0, 1.1, w, 1.3, "Закрытый стенд — nexus-start.ru", [
        "Весь сайт закрыт входом. Логин и пароль жюри — на диске в папке с видео, на слайде их нет",
        "С телефона: iPhone — «Старт» на экран «Домой», Android — APK или Chrome",
    ], fill=LIGHT, title_color=BLUE, body_size=10.5, title_size=12.5)
    for i, (title, body) in enumerate([
        ("Видео-демо, 2:36", ["Снежа ведёт подростка: тур по кабинету, сценарий Артёма, «Безопасный выход», "
                                  "панель стоимости, защита данных. Ссылка — в форме сдачи"]),
        ("Код и документы", [[("github.com/shotmee/nexus_sprint2", "semibold", TEXT),
                              (", тег sprint-2. Отчёт проверок с коммитом — docs/security/check_report.md",
                               "regular", TEXT)]]),
    ]):
        card(slide, X0, 2.55 + i * 1.2, w, 1.08, title, body, fill=CARD, title_color=TEXT, body_size=10, title_size=11.5)
    qs = 3.25
    qx = X0 + w + (W0 - w - qs) / 2
    slide.shapes.add_picture(str(QR), Inches(qx), Inches(1.05), width=Inches(qs), height=Inches(qs))
    text(slide, X0 + w, 1.05 + qs + 0.02, W0 - w, 0.6, [("nexus-start.ru", 13, "semibold", NAVY, 1),
                                                        ("Наведите камеру телефона", 10, "regular", GREY, 0)],
         align=PP_ALIGN.CENTER)
    say(slide, "Всё, что мы показали, можно попробовать самим: QR-код ведёт на закрытый стенд, логин жюри — на диске "
               "в папке с видео.")


def problem():
    """Проблема в цифрах — сразу после истории. QA-сессия 26.11: «обязательно нужно подтверждение того, что решаемая
    проблема существует»; порядок жюри — проблема → доказательство → эффект → реализация."""
    slide = content_slide("Таких подростков много", "Масштаб проблемы и рынка: данные ЦБ, наш опрос молодёжи и охват ВТБ")
    w, gap, card_h = (W0 - 0.15) / 2, 0.15, 2.3
    big = lambda parts: (parts, 20, "semibold", BLUE, 1)
    small = lambda s: (s, 10, "regular", TEXT, 8)
    box(slide, X0, 1.1, w, card_h, CARD, [
        ("Рынок и закон", 12.5, "semibold", TEXT, 8),
        big(num("больше 50%", "N-P01", "semibold", BLUE)),
        small("людей в базе дропов Банка России моложе 25 лет"),
        big(num("×4", "N-P02", "semibold", BLUE)),
        small("рост доли дропов 14–17 лет у ВТБ за год (по данным СМИ; по рынку ЦБ видит снижение)"),
        ([*num("С 16 лет", "N-P07", "semibold", RED), (" — уголовная статья (ст. 187 УК)", "regular", TEXT)], 11,
         "regular", TEXT, 0),
    ], inset=0.18)
    box(slide, X0 + w + gap, 1.1, w, card_h, LIGHT, [
        ("Наш опрос: 231 человек 18–22 лет", 12.5, "semibold", NAVY, 8),
        big(num("37%", "N-S01", "semibold", BLUE)),
        small("получали предложения «подработки» через карту"),
        big(num("73%", "N-S02", "semibold", BLUE)),
        small("из них — впервые до 18 лет"),
        ([("Если на карту пришли чужие деньги, позвонить в банк выбирает только ", "regular", TEXT),
          *num("51%", "N-S03", "semibold", RED)], 11, "regular", TEXT, 0),
    ], inset=0.18)
    # Рынок (критерий «подтверждённость рынка»): воронка TAM → SAM → SOM и каналы, которые есть только у ВТБ
    my, mh, fw, aw = 1.1 + card_h + 0.12, 0.7, 1.62, 0.18
    for i, (value, id_, label) in enumerate([("14,6 млн", "N-M01", "TAM: молодёжь 14–22"),
                                             ("12,4 млн", "N-M02", "SAM: с картой банка"),
                                             ("2,9 млн", "N-M03", "SOM: клиенты ВТБ 14–22")]):
        x = X0 + i * (fw + aw)
        box(slide, x, my, fw, mh, LIGHT if i == 2 else CARD,
            [(num(value, id_, "semibold", BLUE), 13, "semibold", BLUE, 1), (label, 8.5, "regular", GREY, 0)],
            align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, inset=0.06)
        if i:
            text(slide, x - aw, my, aw, mh, [("→", 13, "regular", BLUE, 0)], align=PP_ALIGN.CENTER,
                 anchor=MSO_ANCHOR.MIDDLE)
    cx = X0 + 3 * fw + 2 * aw + 0.15
    box(slide, cx, my, W0 - (cx - X0), mh, LIGHT, [
        ("Каналы, которые есть только у ВТБ", 9, "semibold", NAVY, 2),
        ([*num("~110 тыс.", "N-M04", "semibold"), (" в год: 14-летние из «Детского банка»", "regular", TEXT)],
         8.5, "regular", TEXT, 1),
        ([*num("~1,5 млн", "N-M05", "semibold"), (" в год: новые держатели «Пушкинской карты»", "regular", TEXT)],
         8.5, "regular", TEXT, 0),
    ], anchor=MSO_ANCHOR.MIDDLE, inset=0.12)
    strip(slide, my + mh + 0.12, 0.62, [("Банк обязан остановить перевод и объяснить остановку, но стандартное окно не говорит, что "
                              "делать с чужими деньгами. Жалоб в ЦБ на отказы в операциях — ", "semibold", BLUE),
                             *num("в 6 раз", "N-P05", "semibold", BLUE), (" больше, чем в 2023", "semibold", BLUE)],
          size=11)
    note(slide, 4.84, "Источники: docs/research/slide_numbers.md, docs/research/survey_results.md; частота, последствия "
                      "и как решают сейчас — docs/research/problem_strength.md; рынок — docs/research/market.md, "
                      "docs/business/business_model.md, раздел 2", h=0.45)
    say(slide, "Артём не один. Больше половины базы дропов ЦБ — люди моложе 25, у ВТБ доля подростков среди "
               "дропов за год выросла в 4 раза. В нашем опросе 37% получали такие предложения, у трёх из четырёх — до "
               "18 лет. А если чужие деньги уже пришли, позвонить в банк выбирает только половина. Рынок — 14,6 "
               "миллиона молодых 14–22, у 12,4 миллиона есть карта, 2,9 миллиона уже клиенты ВТБ. И только у ВТБ есть "
               "два готовых канала: дети «Детского банка», которым исполняется 14, и держатели «Пушкинской карты».")


def value():
    """Ценность для трёх адресатов: польза минус затраты, в сравнении с альтернативами (воркшоп «Ценность продукта»,
    26.11; docs/business/value.md)."""
    slide = content_slide("Ценность: что получает и чем платит каждый",
                          "Польза минус затраты и усилия, рядом с тем, что есть сейчас")
    w, gap, y, h = (W0 - 2 * 0.15) / 3, 0.15, 1.08, 3.0
    cols = [
        ("Подросток · пользуется", LIGHT, BLUE, [
            ("Получает", "Не стать дропом и избавиться от чужих денег без уголовной статьи: одна кнопка «Вернуть деньги "
                         "через банк»"),
            ("Платит", "Страхом, стыдом «я повёлся» и отказом от обещанных «3к». Поэтому экран говорит спокойно: "
                       "«ситуацию можно исправить»"),
            ("Сейчас", [("Стандартное окно: позвонить в банк выбирает только ", "regular", TEXT),
                        *num("51%", "N-S03", "semibold")]),
        ]),
        ("ВТБ · платит и получает эффект", CARD, TEXT, [
            ("Получает", [("Остановка: ", "regular", TEXT), *num("10 603 ₽", "N-C10", "semibold"),
                          (" без «Старта», ", "regular", TEXT), *num("150 ₽", "N-C11", "semibold"),
                          (" — если подросток отменил перевод; клиент остаётся", "regular", TEXT)]),
            ("Платит", [*num("67,2 млн ₽", "N-F01", "semibold"), (" этапами пилота и одна обязательная интеграция",
                                                                 "regular", TEXT)]),
            ("Сейчас", "Детектор у банка уже есть, это антифрод. Экран и путь выхода у вендора не купить"),
        ]),
        ("Родитель 14–17 · подстраховывает", CARD, TEXT, [
            ("Получает", "Сигнал только при высоком риске: что случилось и что делать, без переписки"),
            ("Платит", "Отдельное согласие и доверие вместо слежки"),
            ("Сейчас", [("Уведомления обо всех тратах — их не хотят ", "regular", TEXT),
                        *num("14 из 29", "N-R19", "semibold"), (" родителей", "regular", TEXT)]),
        ]),
    ]
    for i, (head, fill, color, rows) in enumerate(cols):
        x = X0 + i * (w + gap)
        paras = [(head, 12, "semibold", color, 8)]
        for label, body in rows:
            paras.append((label, 9.5, "semibold", NAVY if fill == LIGHT else GREY, 1))
            paras.append((body, 10, "regular", TEXT, 7))
        box(slide, x, y, w, h, fill, paras, inset=0.15)
    strip(slide, 4.2, 0.62, "Мы помогаем ВТБ превращать остановку дроп-перевода подростка в отменённый перевод и не терять "
                            "молодого клиента через понятный экран в остановках, которые антифрод уже делает",
          size=11)
    note(slide, 4.92, "Затраты и усилия по видам, четыре вида ценности, юнит-экономика и «разработать / купить» — "
                      "docs/business/value.md")
    say(slide, "Ценность — это польза минус затраты, в сравнении с тем, что есть сейчас. Подросток платит не деньгами, "
               "а страхом и стыдом, поэтому экран говорит спокойно и даёт одну кнопку. Банк получает отменённый перевод "
               "вместо кейса за десять тысяч. Родитель получает сигнал только при реальной опасности. Детектор у банка "
               "уже есть, а то, что даёт ценность — экран и путь выхода, — купить нельзя.")


def quality():
    """Качество модели и бенчмарк — правила на тех же клиентах (ml/reports/metrics.md). QA-сессия 26.11: спрашивать
    будут «как это работает внутри, метрики качества, бенчмарки»."""
    slide = content_slide("Качество модели: сравниваем с правилами",
                          "Бенчмарк — правила на тех же тестовых клиентах; данные синтетические")
    table(slide, X0, 1.08, [3.35, 1.2, 1.55, 3.31], ["Метрика", "Правила", "«Старт»", "Что значит"], [
        ["PR-AUC: выделение редких транзитов", "0,70", num("0,998", "N-T01"), "1 — идеально"],
        ["Recall: сколько транзитов дропов останавливаем", "0,29", num("0,992", "N-T09"),
         "почти все переводы дропов в тесте"],
        ["Честные клиенты с остановкой за 60 дней", "27%", num("2,3%", "N-T03"), "честных почти не трогаем"],
        ["Самозанятые с ложной остановкой за 60 дней", "22,4% до доработки", (num("7,5%", "N-T04"), "law"),
         ("цель 5% не достигнута — проверяем на пилоте", "law")],
        ["Щит: точность на 150 сообщениях, написанных вручную", "—", num("0,83", "N-T05"),
         "вербовка, другое мошенничество, норма"],
        ["Щит на реальных текстах из открытых источников (2023–2026): recall вербовки", "—", num("0,94", "N-T10"),
         [("34 текста; на 18 дословных — ", "regular", TEXT), *num("0,89", "N-T11"),
          ("; другое мошенничество не принимает", "regular", TEXT)]],
    ], row_h=0.45, size=10)
    strip(slide, 4.35, 0.58, "На синтетике подход обходит правила. Качество на данных банка проверит этап 0 пилота: модель "
                             "в теневом режиме на реальных остановках, клиент ничего не видит", size=11)
    note(slide, 5.03, "Тест: 600 клиентов, не участвовавших в обучении. Отчёты — ml/reports/metrics.md, "
                      "false_intercepts_clients.md, self_employed.md, shield_real.md")
    say(slide, "Бенчмарк — правила на тех же клиентах. Модель находит почти все транзиты и почти не трогает честных: "
               "остановка за два месяца у 2,3% против 27% у правил. Слабое место — самозанятые, 7,5% при цели 5%. "
               "Данные синтетические, поэтому первый этап пилота — теневой режим на реальных остановках. "
               "Щит мы проверили и на реальных текстах вербовки из открытых источников: recall 0,94 на 34 текстах, "
               "на 18 дословных объявлениях 0,89; другое мошенничество за вербовку он не принимает.")


def readiness():
    """Готовность к внедрению: что берём у ВТБ готовым и что меняется в процессах (docs/tech/architecture.md,
    раздел 11). QA-сессия 26.11: «внедрение часто стоит дороже самого продукта»; использовать то, что в банке уже
    есть, — плюс."""
    slide = content_slide("Готовность к внедрению",
                          "Берём то, что в ВТБ уже есть, и почти не меняем процессы банка")
    table(slide, X0, 1.08, [2.2, 3.0, 4.21], ["Что нужно «Старту»", "Уже есть в ВТБ", "Что меняется в процессе"], [
        ["Остановить перевод", "Антифрод: остановка уже обязательна (161-ФЗ, приказ ЦБ ОД-2506)",
         ("Правила и пороги — без изменений; выгрузка события об остановке", "ok")],
        ["Экран клиенту", "ВТБ Онлайн и обязанность объяснить остановку",
         ("Новый экран; если «Старт» не ответил — то же окно, что сейчас", "ok")],
        ["Вернуть деньги, обращение", "Процедуры и API банка",
         ("Исполняет банк; обращение приходит с черновиком", "ok")],
        ["Модель риска", "Обезличенная история операций в контуре",
         ("Теневой режим: клиент ничего не видит, пока банк не решит", "ok")],
        ["Журнал и доступ", "SIEM и IdM банка", ("Новый источник событий в знакомом формате", "ok")],
        ["Мост, копилка, канал", "«Детский банк», накопительный счёт 14–25, «Пушкинская карта»",
         ("Новых продуктов не нужно: «Старт» их соединяет", "ok")],
        ["Объяснения простым языком", "Шаблоны и законы из legal.json",
         ("Языковая модель выключена по умолчанию; в контуре — по решению банка", "bank")],
    ], row_h=0.4, size=9.5)
    strip(slide, 4.48, 0.5, "Обязательная интеграция одна — событие об остановке. Ни одна из семи точек не меняет "
                             "процессинг платежа и правила антифрода", size=11)
    note(slide, 5.15, [("Интеграция — внутри команды разработки в ", "regular", GREY),
                       *num("67,2 млн ₽", "N-F01", "regular", GREY),
                       ("; трудозатраты антифрода и ВТБ Онлайн — оценка на этапе 0 (architecture.md, раздел 11)",
                        "regular", GREY)], h=0.26)
    say(slide, "Внедрение часто стоит дороже продукта, поэтому мы почти ничего не строим заново. Остановку делает "
               "антифрод, экран показывает ВТБ Онлайн, деньги двигает банк. Обязательная интеграция одна — событие об "
               "остановке, и ни одна точка не трогает процессинг.")


# Порядок — как жюри смотрит решение (QA-сессия 26.11): проблема → доказательство → эффект и для кого → реализация.
# Защита данных — отдельным блоком после пилота: для вопросов и чтения. Каркас — docs/pitch/sprint2_outline.md,
# тексты — docs/pitch/sprint2_slides.md, что сказали эксперты — docs/sprint2/expert_feedback.md
title_slide()
story()            # 1. Проблема
problem()          # 2. Доказательство проблемы
jury_questions()   #    вопросы жюри Спринта 1
research()         #    исследования Спринта 2 — «обязательно показать»
before_after()
value()            # 3. Ценность и эффект — для кого
economics()
stop_cost()
architecture()     # 4. Как реализовано
quality()
readiness()
pilot_stages()     #    пилот и что нужно от банка
pilot_threshold()
vtb_needs()
product()
marketing()
data_map()         #    защита данных
in_code()
security_check()
ai_boundary()
access_matrix()
bank_boundary()
pilot_checklist()
demo_links()

# Слайды шаблона больше не нужны: оставляем только собранные
lst = prs.slides._sldIdLst
for sld in list(lst)[:N_TEMPLATE]:
    rId = sld.get(qn("r:id"))
    lst.remove(sld)
    prs.part.drop_rel(rId)

# Номера слайдов (поле slidenum), кроме титульного — как в деке Спринта 1
for n, slide in enumerate(prs.slides, 1):
    if n == 1:
        continue
    tb = slide.shapes.add_textbox(Inches(8.66), Inches(5.44), Inches(1.0), Inches(0.16))
    tb.name = "Slide Number"
    tf = tb.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.word_wrap = False
    par = tf.paragraphs[0]
    par.alignment = PP_ALIGN.RIGHT
    fld = etree.SubElement(par._p, qn("a:fld"), id="{%s}" % str(uuid.uuid4()).upper(), type="slidenum")
    rpr = etree.SubElement(fld, qn("a:rPr"), lang="ru-RU", sz="900")
    sf = etree.SubElement(rpr, qn("a:solidFill"))
    etree.SubElement(sf, qn("a:srgbClr"), val=GREY)
    etree.SubElement(rpr, qn("a:latin"), typeface="Inter")
    etree.SubElement(fld, qn("a:t")).text = str(n)

DST.parent.mkdir(parents=True, exist_ok=True)
prs.save(str(DST))
print(f"{DST.relative_to(ROOT) if DST.is_relative_to(ROOT) else DST}: {len(prs.slides)} слайдов")
