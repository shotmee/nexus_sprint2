"""Черновик презентации Спринта 2 на шаблоне организаторов (тот же, что в Спринте 1).

    python docs/pitch/deck_build/build_sprint2.py                      # → docs/pitch/Старт_презентация.pptx
    python docs/pitch/deck_build/build_sprint2.py <шаблон.pptx> <выход.pptx>

Шаблон — `Старт_презентация.pptx` в корне репозитория (дека Спринта 1 на шаблоне организаторов: логотипы спонсоров,
шрифты Inter внутри файла). Стиль не придумываем: заголовок и логотипы берём из готового слайда, карточки, таблицы,
плашки и цвета — те же, что в деке Спринта 1 (#F4F4F4, #0A86E0, #CFE9FE, #FDECEC, таблицы с голубой шапкой).

Порядок слайдов — каркас `docs/pitch/sprint2_outline.md` (П8). Схемы защиты данных (`docs/security/schemes.md`)
собраны родными фигурами PowerPoint — их можно править руками. Остальные слайды — заглушки с розовой плашкой
«ЧЕРНОВИК»: что показать, откуда взять и чего ждём. Каждая мера на схемах — строка `docs/security/claims.md`
со своим статусом; меняется мера — сначала реестр, потом этот скрипт.

После сборки: `python docs/business/scripts/check_numbers.py` (П7) читает этот же файл.
"""
import copy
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
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "Старт_презентация.pptx"
DST = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "docs" / "pitch" / "Старт_презентация.pptx"

# Цвета деки Спринта 1
TEXT, TITLE, NAVY, GREY = "2B2B2B", "434343", "0B2A55", "6B6B6B"
CARD, BLUE, LIGHT, PINK, RED = "F4F4F4", "0A86E0", "CFE9FE", "FDECEC", "D93F3F"
GREEN, GREEN_TEXT, AMBER, AMBER_TEXT = "E3F4E6", "2E7D32", "FDEBC8", "9A5B00"
ZEBRA, BORDER, WHITE = "F7F7F7", "E2E2E2", "FFFFFF"
TABLE_STYLE = "{5940675A-B579-460E-94D1-54222C63F5DA}"  # как у таблиц Спринта 1
FONT = {"regular": "Inter", "medium": "Inter Medium", "semibold": "Inter SemiBold"}
X0, W0 = 0.25, 9.41  # левый край и ширина контента, как в Спринте 1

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
    """parts — строка или список (текст, вес, цвет) для смешанного начертания в одной строке."""
    if isinstance(parts, str):
        parts = [(parts, weight, color)]
    for t, w, c in parts:
        r = par.add_run()
        r.text = t
        r.font.size = Pt(size)
        r.font.name = FONT[w]
        r.font.color.rgb = RGBColor.from_string(c)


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
    fill, color = {"ok": (GREEN, GREEN_TEXT), "bank": (LIGHT, BLUE), "law": (AMBER, AMBER_TEXT),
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


def strip(slide, y, h, message, fill=LIGHT, color=BLUE, size=12):
    """Вывод внизу слайда — как «Ниша одной фразой» в Спринте 1."""
    return box(slide, X0, y, W0, h, fill, [(message, size, "semibold", color, 0)], anchor=MSO_ANCHOR.MIDDLE,
               inset=0.16)


def note(slide, y, message, h=0.3):
    return text(slide, X0, y, W0, h, [(message, 9, "regular", GREY, 0)])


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
    """Таблица как в Спринте 1. Ячейка — строка или (текст, статус): статус красит ячейку (ok, bank, law, no)."""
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
            label, status = (value, None) if isinstance(value, str) else value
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
        ["Карты, телефоны и документы маскируются до LLM (C15)", "services/pii.py", ("тесты C15: 23 вида записи", "ok")],
        ["Плохой ответ LLM заменяется шаблоном (C14, C51)", "services/llm_guard.py", ("тесты C14, C51", "ok")],
        ["Текст Щита и скриншоты не храним (C02, C03)", "api/shield.py, api/sos.py", ("тесты S1, S2", "ok")],
        ["Стенд закрыт входом, входы в журнале (C54–C60, C64)", "security/auth.py, nginx", ("тесты C54–C60, C64", "ok")],
        ["Журнал действий с защитой от подделки (C32)", "services/audit.py", ("тесты S18–S20", "ok")],
        ["Всё работает без интернета (C20)", "CI", ("тесты с запретом сети", "ok")],
    ], row_h=0.44)
    card(slide, 6.55, 1.1, 3.11, 3.52, "Не проверено — так и пишем", [
        "Имена не уходят в LLM (C63) — в коде, тест до 25.11",
        "Модель угроз — Б8, до 25.11",
        "Восстановление стенда после сбоя",
        "Щит на реальных текстах 2026 года",
        "Кто даёт согласие в 14–17 — юристы банка (L3)",
    ], fill=PINK, title_color=RED, body_size=10)
    note(slide, 4.75, "Тесты безопасности пишет отдельная сессия по тексту утверждения, а не по коду. "
                      "Шифрование, роли сотрудников и SIEM — меры банка (C33–C35), не продукта.")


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
    strip(slide, 4.05, 0.6, "Инструкция «не показывай чужое» не заменяет проверку в приложении: "
                            "чужие данные в модель просто не попадают")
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
        ["LLM", "Маскированный запрос без имён", "Ничего", "Только свой герой", ("тест · C10, C15; C63 в коде", "ok")],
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
    ], row_h=0.5)
    strip(slide, 4.75, 0.55, "Оператор ПДн — ВТБ. Команда в пилоте обрабатывает данные по поручению (ч. 3 ст. 6 152-ФЗ)",
          size=11.5)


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
        ("Проверка", "CI с запретом сети; отчёт security-check", [("тесты в CI", "ok"), ("Б9 · 26.11", "plan")]),
    ]
    for i, (t, b, pills) in enumerate(items):
        x, y = X0 + (i % 3) * (w + gap), 1.1 + (i // 3) * (h + gap)
        card(slide, x, y, w, h, t, b, title_color=BLUE, title_size=13, body_size=10.5)
        px = x + 0.14
        for label, kind in pills:
            px += pill(slide, px, y + h - 0.42, label, kind) + 0.08
    note(slide, 4.98, "Не обещаем абсолютную безопасность: показываем, что спроектировано, что проверено и что осталось.")


# Порядок — каркас П8 (docs/pitch/sprint2_outline.md); схемы защиты данных — слайды 5, 6, 8, 9, 10, 17
title_slide()
draft("История", "Артём, канонический текст из брифа", "Э9", "ждёт Э9, 26.11")
draft("Что изменилось со Спринта 1", "Три вопроса жюри → где ответ; таблица «заявлено → сейчас»",
      "docs/sprint2/progress.md (Б10)", "ждёт Б10, 26.11")
draft("Было / стало: экран", "Старый и новый экран рядом, итог 5-секундного теста",
      "П2, П3 — docs/research/usability_sprint2.md", "ждёт П2–П3")
data_map()
in_code()
draft("Защита данных: как проверено", "make security-check: число проверок, коммит, «прошло»",
      "docs/security/check_report.md (Б9)", "ждёт Б9, 26.11")
ai_boundary()
access_matrix()
bank_boundary()
draft("Архитектура фазы 1", "Вариант А: схема, нагрузка = остановки антифрода, политика отказа (сбой «Старта» — "
      "стандартное окно банка)", "docs/tech/architecture.md (Э8), architecture_choice.md", "ждёт Э8, 23.11")
draft("Экономика: три слоя эффекта и порог", "Порог безубыточности ядра (N-F14) и чувствительность",
      "finmodel.xlsx, business_model.md, раздел 5 (Э4)", "ждёт заморозки 24.11")
draft("Стоимость одной остановки", "«Без „Старта“ / со „Стартом“» (N-C10, N-C11)", "Э5, панель демо (П5)",
      "ждёт Э5, 24.11")
draft("Пилот по этапам", "Теневой → мягкий → A/B → запуск; на каждом этапе — метрика, стоп и деньги под риском",
      "docs/business/pilot.md, business_model.md 7.1", "можно собирать; порог — после 24.11")
draft("Почему пилот решает по порогу", "8% и 15% на выборке пилота не различить; правило решения",
      "docs/business/pilot.md, раздел 3", "можно собирать")
draft("Что нужно от ВТБ", "Роли по этапам и точки интеграции", "docs/business/pilot.md, разделы 2 и 4", "можно собирать")
pilot_checklist()
draft("Ответы банков и родителей", "«Отправили N, получили M» по письмам в банки (Э3) и школы (П1)",
      "docs/research/interviews/bank_letters.md, parents_sprint2.md", "ждёт ответов")
draft("Демо и ссылки", "Закрытый стенд (вход по выданному логину — пароль только в форме сдачи), видео, репозиторий, QR",
      "П9, П10, docs/deploy.md", "ждёт П9–П10")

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
