"""Схемы защиты данных «Старта» в формате слайдов воркшопа «Защита данных» (Академия Финтеха, 20.11.2026).

    python docs/security/schemes/build.py            # все картинки
    python docs/security/schemes/build.py 05 08      # только эти

Каждый слайд — HTML 1280×720, браузер (Edge или Chrome без окна) снимает его в PNG 1920×1080 рядом со скриптом.
Тексты — в списке SLIDES ниже. Каждое утверждение на схеме есть в docs/security/claims.md со своим статусом:
меняете меру — сначала строка реестра, потом схема. Описание схем — docs/security/schemes.md.

Шрифт Inter скачивается с Google Fonts один раз в кэш (SCHEMES_CACHE или временная папка); без сети — системный.
"""
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("SCHEMES_CACHE") or Path(tempfile.gettempdir()) / "start_schemes")
W, H, SCALE = 1280, 720, 1.5
FOOTER = "nexus · «Старт» · Спринт 2 · по схемам воркшопа «Защита данных», 20.11.2026"

# ---------- Шрифт ----------
FONT_CSS = "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"


def font_face() -> str:
    """@font-face для Inter из локального кэша (латиница и кириллица) или пустая строка."""
    css_file = CACHE / "inter.css"
    if not css_file.exists():
        try:
            CACHE.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(FONT_CSS, headers={"User-Agent": UA})
            css = urllib.request.urlopen(req, timeout=20).read().decode()
            blocks = re.findall(r"/\* ([\w-]+) \*/\s*(@font-face \{.*?\})", css, re.S)
            out = []
            for subset, block in blocks:
                if subset not in ("cyrillic", "latin"):
                    continue
                url = re.search(r"url\((https://[^)]+)\)", block).group(1)
                name = CACHE / (re.sub(r"\W", "_", url.rsplit("/", 1)[-1]) or "font.woff2")
                if not name.exists():
                    name.write_bytes(urllib.request.urlopen(url, timeout=20).read())
                out.append(block.replace(url, name.as_uri()))
            css_file.write_text("\n".join(out), encoding="utf-8")
        except OSError as e:
            print(f"Шрифт Inter не скачался ({e}) — будет системный", file=sys.stderr)
            return ""
    return css_file.read_text(encoding="utf-8")


# ---------- Оформление ----------
CSS = """
* { box-sizing: border-box; }
html, body { margin: 0; }
body { width: 1280px; height: 720px; overflow: hidden; background: #fff; color: #1c2b39;
  font-family: Inter, "Segoe UI", Arial, sans-serif; position: relative; }
.kicker { position: absolute; left: 34px; top: 24px; font-size: 14px; font-weight: 700; letter-spacing: .06em;
  color: #59646f; text-transform: uppercase; }
.brand { position: absolute; right: 40px; top: 22px; font-size: 15px; font-weight: 800; color: #1f6d8c; }
.brand span { color: #8a96a2; font-weight: 600; }
h1 { position: absolute; left: 34px; top: 58px; width: 1150px; margin: 0; font-size: 40px; line-height: 1.16;
  font-weight: 800; letter-spacing: -.01em; }
.main { position: absolute; left: 34px; right: 42px; display: flex; flex-direction: column; gap: 22px; }
.main { justify-content: center; padding-bottom: 24px; }
.cards { grid-auto-rows: 1fr; }
.flow:not(.hasbelow) .box { flex: 1; }
.flow { display: flex; align-items: stretch; gap: 0; }
.flow .step { flex: 1; display: flex; flex-direction: column; }
.box { background: #f2f4f6; border-radius: 8px; box-shadow: 0 2px 6px rgba(20,40,60,.07);
  display: flex; flex-direction: column; justify-content: center; align-items: center; text-align: center;
  padding: 14px 14px; min-height: 96px; }
.box b { font-size: 23px; font-weight: 700; line-height: 1.2; }
.box small { display: block; margin-top: 6px; font-size: 15px; color: #4b5864; line-height: 1.3; }
.below { text-align: center; font-size: 17px; line-height: 1.35; color: #2b3946; padding: 14px 10px 0; }
.chev { width: 44px; flex: none; display: flex; align-items: center; justify-content: center; }
.flow.hasbelow .chev { align-items: flex-start; padding-top: 30px; }
.sub { font-size: 23px; font-weight: 700; margin-top: 4px; }
.cards { display: grid; gap: 18px; }
.card { background: #f4f5f7; border-radius: 10px; box-shadow: 0 2px 6px rgba(20,40,60,.06); padding: 20px 24px; }
.card h3 { margin: 0 0 8px; font-size: 25px; font-weight: 800; }
.card h4 { margin: 0 0 6px; font-size: 20px; font-weight: 800; }
.card p { margin: 0; font-size: 19px; line-height: 1.36; color: #26343f; }
.card ul { margin: 0; padding: 0; list-style: none; }
.card li { font-size: 19px; line-height: 1.32; margin: 0 0 6px; color: #26343f; }
.card.small p, .card.small li { font-size: 16.5px; }
.card .label { font-size: 13px; font-weight: 700; color: #6b7681; text-transform: uppercase; letter-spacing: .05em; margin: 10px 0 3px; }
.card .pills { margin-top: 10px; }
table { width: 100%; border-collapse: separate; border-spacing: 0 4px; font-size: 16px; }
th { text-align: left; font-weight: 800; font-size: 16.5px; background: #e8edf2; padding: 11px 12px; }
td { background: #f5f6f8; padding: 8px 12px; line-height: 1.28; vertical-align: middle; }
td:first-child { font-weight: 700; }
.pill { display: inline-block; padding: 3px 10px; margin: 2px 4px 2px 0; border-radius: 999px; font-size: 13.5px;
  font-weight: 700; white-space: nowrap; }
.ok { background: #dcf2e3; color: #17683a; }
.bank { background: #e0eaf8; color: #1d4a86; }
.law { background: #fbeed4; color: #7d5200; }
.plan { background: #ece4fa; color: #553596; }
.no { background: #fbe1de; color: #9a2f22; }
.banner { position: absolute; left: 34px; right: 42px; bottom: 40px; background: #e4f0fa; border-radius: 6px;
  padding: 13px 22px; font-size: 21px; line-height: 1.3; }
.note { position: absolute; left: 34px; right: 42px; bottom: 44px; font-size: 15px; color: #56616c; line-height: 1.35; }
.foot { position: absolute; left: 34px; bottom: 11px; font-size: 12px; color: #7a8590; }
.refs { position: absolute; right: 42px; bottom: 11px; font-size: 12px; color: #1f8aa3; font-weight: 600; }
.mono { font-family: Consolas, "Cascadia Mono", monospace; font-size: .9em; }
"""

CHEV = ('<div class="chev"><svg width="22" height="36" viewBox="0 0 22 36"><path d="M5 4 L17 18 L5 32" '
        'stroke="#9fb1c1" stroke-width="6.5" fill="none" stroke-linecap="square"/></svg></div>')


NOWRAP = re.compile(r"(\d+-ФЗ|security-check|\d+ × \d+[ \u00a0]МБ)")
NBSP = re.compile(r"(\d) (ч|МБ|часа|теста|последних|тыс\.)")


def e(text: str) -> str:
    """Экранирование; `код` — моноширинным; числа не отрываются от единиц, тире — от слова перед ним."""
    out = html.escape(text, quote=False).replace(" — ", "\u00a0— ")
    out = NBSP.sub("\\1\u00a0\\2", out)
    out = NOWRAP.sub(r'<span style="white-space:nowrap">\1</span>', out)
    return re.sub(r"`([^`]+)`", r'<span class="mono">\1</span>', out)


def pills(items) -> str:
    return "".join(f'<span class="pill {kind}">{e(text)}</span>' for kind, text in items)


def flow(steps, below=False) -> str:
    """steps: [(заголовок, подпись)] — подпись в плашке или под ней (below)."""
    parts = []
    for i, (title, sub) in enumerate(steps):
        if i:
            parts.append(CHEV)
        if below:
            parts.append(f'<div class="step"><div class="box"><b>{e(title)}</b></div>'
                         f'<div class="below">{e(sub)}</div></div>')
        else:
            small = f"<small>{e(sub)}</small>" if sub else ""
            parts.append(f'<div class="step"><div class="box"><b>{e(title)}</b>{small}</div></div>')
    return f'<div class="flow{" hasbelow" if below else ""}">{"".join(parts)}</div>'


def cards(items, cols=None, small=False, head="h3") -> str:
    """items: [(заголовок, строки | текст, плашки-статусы)]."""
    cols = cols or len(items)
    out = []
    for title, body, status in items:
        if isinstance(body, str):
            inner = f"<p>{e(body)}</p>"
        else:
            inner = "<ul>" + "".join(f"<li>{e(x)}</li>" for x in body) + "</ul>"
        st = f'<div class="pills">{pills(status)}</div>' if status else ""
        out.append(f'<div class="card{" small" if small else ""}"><{head}>{e(title)}</{head}>{inner}{st}</div>')
    return f'<div class="cards" style="grid-template-columns: repeat({cols}, 1fr)">{"".join(out)}</div>'


def table(headers, rows, widths=None) -> str:
    cols = "".join(f'<col style="width:{w}">' for w in widths) if widths else ""
    th = "".join(f"<th>{e(h)}</th>" for h in headers)
    body = []
    for row in rows:
        cells = []
        for cell in row:
            cells.append(f"<td>{pills(cell)}</td>" if isinstance(cell, list) else f"<td>{e(cell)}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")
    return f"<table><colgroup>{cols}</colgroup><tr>{th}</tr>{''.join(body)}</table>"


# ---------- Слайды ----------
# (файл, раздел, заголовок, отступ сверху для содержимого, HTML содержимого, вывод внизу, ссылки на реестр)
# Вывод начинается с «!» — мелкая сноска вместо голубой плашки.
SLIDES = [
    ("01_data_types", "Данные · карта обработки", "Не только паспорт и фамилия", 150,
     cards([
         ("Персональные данные", [
             "Операции, возраст и баланс клиента",
             "Переписка с вербовщиком — и чужие контакты в ней",
             "Скриншоты и обращения в банк",
             "Связь «подросток — родитель»",
             "На стенде: логины и IP при неудачном входе",
         ], None),
         ("Другие важные сведения", [
             "Признаки и пороги модели остановки",
             "Правила и словарь Щита",
             "Секреты: ключ подписи входа, пароль базы, ключ LLM",
             "Тексты экрана: без раскрытия мер ПОД/ФТ (115-ФЗ)",
         ], None),
     ]),
     "Самое чувствительное — переписка подростка. Её мы не храним.", "C02 · C03 · C42"),

    ("02_data_map", "Данные · карта обработки", "Карта данных шире основного потока", 138,
     flow([
         ("Клиент 14–22", "перевод в ВТБ Онлайн"),
         ("Антифрод банка", "решает остановить"),
         ("Событие остановки", "что и почему — без порогов"),
         ("Экран «Старта»", "объяснение и «Безопасный выход»"),
         ("Обращение", "оператор банка"),
     ]) + '<div class="sub">Побочные маршруты тоже входят в карту</div>' + cards([
         ("Щит и ассистент", "Текст от клиента; в LLM — только маскированный; не хранится", None),
         ("Журналы и метрики", "ПДн в журналах маскируются; события — без текстов", None),
         ("Теневая модель", "Считает риск, клиенту не показывает; итог — отчёт пилота", None),
         ("Родитель и копии", "Родителю — только факт риска; скриншоты — в обращении, по согласию", None),
     ], small=True, head="h4"),
     "На каждой стрелке: что передаётся, зачем и кому — таблица в schemes.md, раздел 2.",
     "C02 · C04 · C15 · C40 · C50"),

    ("03_roles", "Цель · основание · роли", "Кто оператор, а кто обрабатывает по поручению", 150,
     cards([
         ("Оператор — ВТБ", [
             "Определяет цели, состав данных и операции",
             "Отвечает перед клиентом, в том числе за подрядчика (ч. 5 ст. 6 152-ФЗ)",
             "Уведомляет Роскомнадзор об инциденте",
         ], None),
         ("По поручению — команда «Старта»", [
             "Только данные и операции из поручения: обезличенная история этапа 0",
             "Обязанности по защите — в договоре (ч. 3 ст. 6)",
             "Срок, возврат и удаление данных после пилота",
         ], None),
     ]),
     "Сейчас реальных ПДн у нас нет: демо на синтетике. Роли включаются с этапа 0 пилота.", "legal.md, раздел 4"),

    ("04_facts_to_measures", "Требования · применимость", "От фактов о системе — к набору мер", 138,
     flow([
         ("Данные и люди", "Клиенты 14–22, в том числе 14–17; операции и переписка; больше 100 тыс. человек"),
         ("Цели и роли", "Объяснить остановку (ч. 3.6 ст. 8 161-ФЗ); оператор — ВТБ"),
         ("Статус и угрозы", "Часть ВТБ Онлайн вне пути платежа (вариант А); 28 угроз — threat_model.md"),
         ("Уровень и меры", "Уровень защищённости — у ВТБ; меры продукта — claims.md"),
     ], below=True) + cards([
         ("ПП РФ № 1119", "4 уровня защищённости; выбирает оператор по категории данных, числу людей и типу угроз", None),
         ("Профильная ветка", "ГОСТ Р 57580.1, ФСТЭК № 21, ФСБ № 378 — сопоставление и пробелы в standards.md", None),
     ], small=True, head="h4"),
     "Проект акта ≠ действующее требование: ч. 3.8 ст. 8 161-ФЗ меняется с 01.03.2027 — перепроверить.",
     "N-M03 · legal.md"),

    ("05_applicability", "Требования · применимость", "Результат — матрица применимости", 128,
     table(["Требование", "Почему относится", "Решение", "Владелец / проверка"], [
         ["Цель и основание (152-ФЗ)", "Операции и переписка подростков",
          "Своя цель у каждой обработки; согласие — отдельно", [("law", "юристы ВТБ · L3")]],
         ["Объяснить остановку (161-ФЗ)", "Экран на остановках антифрода",
          "Текст экрана исполняет ч. 3.6 ст. 8", [("law", "юристы ВТБ · L1, L2")]],
         ["Не раскрывать ПОД/ФТ (115-ФЗ)", "Экран объясняет остановку",
          "Причины — через поведение клиента", [("ok", "тест · C42, C43")]],
         ["Внешний сервис (LLM)", "Текст Щита и вопросы ассистенту",
          "Выключена; в контуре — on-prem; маскирование", [("ok", "тест · C15, C21")]],
         ["Права доступа", "Клиент, родитель, сотрудники",
          "Демо — сессия героя; банк — IdM", [("ok", "тест · C30"), ("bank", "банк · C34")]],
         ["Срок хранения", "Скриншоты, события, журналы",
          "Текст не храним; обращение — до закрытия", [("ok", "тест · C02, C03"), ("bank", "банк · C04")]],
         ["Инцидент (ст. 21 152-ФЗ)", "Утечка ПДн клиентов",
          "24 и 72 ч — ВТБ; журнал — источник", [("bank", "банк"), ("ok", "тест · C32")]],
     ], ["24%", "23%", "29%", "24%"]),
     "!Полная матрица — schemes.md, раздел 5. Статусы — как в claims.md: тест · банк · юристы · в работе.",
     "claims.md"),

    ("06_collect_when_needed", "Проектирование · жизненный цикл", "Собирать данные в тот момент, когда они нужны", 150,
     flow([
         ("Урок или Щит", "Только текст, который клиент прислал сам; не храним"),
         ("Остановка перевода", "Данные операции — уже есть в банке"),
         ("«Безопасный выход»", "Шаги и черновик обращения — на лету"),
         ("Обращение в банк", "Скриншоты — здесь и только с согласия"),
     ], below=True),
     "Скриншоты нужны только для обращения — на первом экране их не просим.", "C02 · C03 · C04"),

    ("07_delete_lifecycle", "Проектирование · жизненный цикл", "«Удалить» — поведение всей системы", 138,
     flow([("Сбор", ""), ("Использование", ""), ("Завершение цели", "")]) + cards([
         ("Текст Щита", "Не хранится: ответили и забыли", [("ok", "тест · C02")]),
         ("Скриншоты", "Демо — только число; банк — до закрытия обращения", [("ok", "C03"), ("bank", "C04")]),
         ("Журналы", "ПДн маскируются; на стенде — 3 файла по 10 МБ", [("ok", "C50, C62")]),
         ("Резервные копии", "На стенде нет: данные синтетические; в банке — по политике банка",
          [("no", "не проверено")]),
     ], small=True, head="h4"),
     "Удаление — не одна строка в базе: после оценки удаляем стенд вместе с томом базы и .env.",
     "C02 · C03 · C04 · C50 · C62"),

    ("08_access_matrix", "Доступ · границы полномочий", "Матрица доступа «Старта»", 128,
     table(["Участник", "Смотреть", "Изменять", "Граница данных", "Статус"], [
         ["Клиент 14–22", "Свои операции и обращения", "Свои переводы и цели", "Свой счёт",
          [("ok", "демо · C30")]],
         ["Родитель 14–17", "Факт высокого риска", "Ничего", "Без переписки и трат", [("bank", "банк · C40, C41")]],
         ["Оператор КЦ", "Обращение и вложения", "Статус обращения", "Назначенное обращение",
          [("bank", "банк · C34")]],
         ["Антифрод-аналитик", "Обезличенные события", "Пороги — по процедуре", "Без переписки",
          [("bank", "банк · C34")]],
         ["Администратор", "По процедуре", "По процедуре", "Контролируемый доступ",
          [("bank", "банк · C33"), ("ok", "тест · C32")]],
         ["LLM", "Маскированный запрос без имён", "Ничего", "Только свой герой", [("ok", "тест · C10, C15, C63")]],
     ], ["17%", "22%", "20%", "20%", "21%"]) + cards([
         ("Именная запись", "Свой логин у каждого на стенде", None),
         ("Второй фактор", "В ВТБ Онлайн есть; на стенде нет", None),
         ("Срок и отзыв", "Вход — 12 ч; удалили логин — входы отозваны", None),
     ], small=True, head="h4"),
     "", "C30 · C34 · C40 · C56"),

    ("09_external_recipients", "Хранение · передача · AI", "У каждой внешней интеграции есть получатель", 150,
     cards([
         ("Вопросы к поставщику LLM", [
             "Что получает? Маскированный текст и сводку своего героя",
             "Где? Ollama — в контуре; GigaChat — облако, только демо",
             "Сколько хранит? Ollama — нет; GigaChat — не проверяли",
             "Как отключить? `LLM_PROVIDER=none` — работают шаблоны",
         ], None),
         ("Границы контроля", [
             "Передача — HTTPS; в контуре — средства банка",
             "Секреты — в .env с правами 600; утечки в git ищет gitleaks",
             "Демо отдельно от контура: синтетика, свой стенд",
             "GitHub и CI получают только код и синтетику",
         ], None),
     ]),
     "«Известный сервис» — не ответ. По умолчанию LLM выключена.", "C11 · C21 · C22 · C35 · C37"),

    ("10_ai_boundary", "Хранение · передача · AI", "Модель не решает, кому доступны данные", 138,
     flow([
         ("Клиент", ""),
         ("Сессия героя", "только свои данные"),
         ("Маскирование", "карты, телефоны, документы"),
         ("LLM", "только текст"),
         ("Проверка ответа", "плохой ответ → шаблон"),
     ]) + cards([
         ("До передачи модели", "Сводка своего героя без имён и маскированный текст; история — 6 последних реплик", None),
         ("Вместо действия — подсказка", "Вердикт ставит классификатор; экран предлагают правила, нажимает человек", None),
     ], small=True, head="h4"),
     "LLM не переводит деньги и не меняет данные — только пишет текст объяснения.",
     "C10 · C14 · C15 · C30 · C51 · C63"),

    ("11_cases", "Учебные кейсы · что у нас", "Три случая из воркшопа — на нашем стенде", 128,
     cards([
         ("1. Удобная ссылка", [
             "Ссылку на стенд получает жюри",
             "Без входа — только страница входа; пароль — в форме сдачи; вход живёт 12 ч",
         ], [("ok", "тест · C54, C56")]),
         ("2. Журнал для диагностики", [
             "Журналы бэкенда на сервере",
             "ПДн маскируются в каждой записи; текст Щита туда не попадает; ротация 3 × 10 МБ",
         ], [("ok", "тест · C02, C50"), ("ok", "C62")]),
         ("3. Пилот завершён, доступ остался", [
             "Логины жюри и команды",
             "Свой логин у каждого, входы — в журнале; после оценки — удалить логин жюри и стенд",
         ], [("ok", "C64"), ("plan", "отзыв — после оценки")]),
     ], small=True),
     "Каждый случай: какое правило, где в коде и какой тест не даст вернуть ошибку.", "C02 · C50 · C54 · C56 · C62 · C64"),

    ("12_requirement_to_evidence", "Соответствие · работающая защита", "От обещания — к проверяемому результату", 138,
     flow([
         ("Требование", "Герой А не получает данные героя Б (C30)"),
         ("Реализация", "Сервер проверяет сессию героя на каждом пути API"),
         ("Проверка", "Свои и чужие: баланс, переводы, ассистент, поток"),
         ("Свидетельство", "CI с запретом сети; 304 теста, 21.11.2026"),
     ], below=True) + cards([
         ("Изоляция героев", "Проверены свои и чужие данные на каждом пути из C30, а не один клик на экране", None),
         ("Восстановление", "Запущено копирование ≠ проверено восстановление. У стенда копий нет, "
                            "восстановление не проверяли", None),
     ], small=True, head="h4"),
     "Граница проверки: main 1a94be6, 21.11.2026. Docker-образ локально не собирали.", "C20 · C30 · C36"),

    ("13_incident", "Соответствие · работающая защита", "Инцидент: кто принимает решение и когда?", 138,
     '<div style="display:flex; gap:0; align-items:stretch">'
     '<div class="box" style="width:300px; flex:none"><b style="font-size:27px">Выявлен<br>инцидент</b>'
     '<small style="margin-top:22px; font-weight:700; letter-spacing:.05em">ОБА СРОКА — ОТ ВЫЯВЛЕНИЯ</small></div>'
     '<div style="display:flex; flex-direction:column; justify-content:space-around; width:56px">' + CHEV + CHEV + '</div>'
     '<div style="flex:1; display:flex; flex-direction:column; gap:16px">'
     '<div class="card" style="display:flex; gap:26px; align-items:center"><div style="font-size:38px; font-weight:800; '
     'width:190px; white-space:nowrap">24 часа</div><p>Первичное уведомление Роскомнадзора: что случилось, причины, вред, меры, контакт</p></div>'
     '<div class="card" style="display:flex; gap:26px; align-items:center"><div style="font-size:38px; font-weight:800; '
     'width:190px; white-space:nowrap">72 часа</div><p>Результаты внутреннего расследования</p></div>'
     '</div></div>' + cards([
         ("Уведомляет оператор — ВТБ", "Команда даёт журнал действий (C32) и данные о затронутых функциях", None),
         ("Выключить функцию — сразу", "LLM — `LLM_PROVIDER=none`; стенд — остановить; владелец стенда — Даша", None),
     ], small=True, head="h4"),
     "!Ч. 3.1 ст. 21 152-ФЗ (ред. от 26.07.2026): неправомерная или случайная передача ПДн, повлёкшая нарушение "
     "прав людей. Это не 24 + 72 часа.", "legal.md, раздел 4"),

    ("14_verified", "Соответствие · работающая защита", "Не выдавать план за выполненную проверку", 150,
     cards([
         ("Проверено", [
             "Не храним текст Щита и скриншоты — C02, C03",
             "Герой видит только свои данные — C30",
             "ПДн маскируются до LLM и в журналах — C15, C50",
             "Вход, подбор пароля, CSRF, Host — C54–C60",
             "Всё работает без сети — C20",
             "Журнал с HMAC: правку видно — C32",
         ], [("ok", "есть тест")]),
         ("Не проверено", [
             "Отказоустойчивость экрана — до этапа 1",
             "Анализ уязвимостей по ОУД 4 — ИБ банка",
             "Восстановление стенда после сбоя",
             "Стенд на сервере — чек-лист deploy.md",
             "Ложные срабатывания Щита на обычной переписке",
             "Согласие 14–17 — юристы банка, L3",
         ], [("no", "статус · владелец · условие")]),
     ], small=True),
     "Нарушение: исправить, изменить сценарий или не допускать реальные данные.", "claims.md"),

    ("15_checklist", "Итог · собственный проект", "Чек-лист перед первым пилотом", 138,
     cards([
         ("Данные", "Карта данных и цели каждой обработки", [("ok", "готово")]),
         ("Основание", "Оператор — ВТБ, мы — по поручению; основания — у юристов", [("law", "L1–L3")]),
         ("Маршруты", "LLM, журналы, обращения, родитель — на карте", [("ok", "готово"), ("no", "резервные копии")]),
         ("Права", "Демо: только свой герой; банк: матрица → IdM", [("ok", "C30"), ("bank", "C34")]),
         ("Завершение", "Текст и скриншоты не храним; логин жюри — отозвать", [("ok", "C02, C03"), ("plan", "после оценки")]),
         ("Проверка", "CI с запретом сети; отчёт security-check с коммитом", [("ok", "make security-check"), ("bank", "пентест — банк")]),
     ], cols=3),
     "Не обещаем абсолютную безопасность: показываем, что спроектировано, что проверено и что осталось.",
     "schemes.md"),
]


def page(kicker, title, top, body, banner, refs) -> str:
    if banner.startswith("!"):
        bottom, bottom_px = f'<div class="note">{e(banner[1:])}</div>', 104
    elif banner:
        bottom, bottom_px = f'<div class="banner">{e(banner)}</div>', 122
    else:
        bottom, bottom_px = "", 52
    return (f'<!doctype html><html lang="ru"><head><meta charset="utf-8"><style>{font_face()}{CSS}</style></head><body>'
            f'<div class="kicker">{e(kicker)}</div><div class="brand">nexus <span>·</span> «Старт»</div>'
            f'<h1>{e(title)}</h1><div class="main" style="top:{top}px; bottom:{bottom_px}px">{body}</div>{bottom}'
            f'<div class="foot">{e(FOOTER)}</div><div class="refs">{e(refs)}</div></body></html>')


def browser() -> str:
    for cand in (os.environ.get("BROWSER"),
                 r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                 r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                 r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                 shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser")):
        if cand and Path(cand).exists():
            return cand
    sys.exit("Нужен Edge или Chrome: укажите путь в переменной BROWSER")


def main(only: list[str]) -> None:
    exe = browser()
    work = CACHE / "html"
    work.mkdir(parents=True, exist_ok=True)
    for name, kicker, title, top, body, banner, refs in SLIDES:
        if only and name[:2] not in only:
            continue
        src = work / f"{name}.html"
        src.write_text(page(kicker, title, top, body, banner, refs), encoding="utf-8")
        png = OUT / f"{name}.png"
        subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                        f"--user-data-dir={CACHE / 'profile'}", f"--force-device-scale-factor={SCALE}",
                        f"--window-size={W},{H}", f"--screenshot={png}", src.as_uri()],
                       check=True, capture_output=True, timeout=120)
        print(png.relative_to(OUT.parents[2]))


if __name__ == "__main__":
    main(sys.argv[1:])
