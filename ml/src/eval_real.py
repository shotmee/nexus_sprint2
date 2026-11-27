"""Щит на реальных текстах вербовки из открытых источников → reports/shield_real.md.

    python src/eval_real.py

Тексты — из открытых источников (СМИ с цитатами и скриншотами объявлений, памятки банков, ЦБ, МВД и Росфинмониторинга),
у каждого — ссылка и дата публикации. Файл: data/messages_test_real_2026.csv (имя историческое: даты 2023–2026),
столбцы как у ручного теста плюс источник, дата и тип текста:
text, label, scheme, author, source, date, kind.
kind: quote — дословное сообщение или объявление (цитата, скриншот, переписанный дословно);
      memo  — формулировка вербовщика или мошенника из памятки или материала ведомства, банка, СМИ (без конкретной переписки).
В обучение эти тексты не попадают; модель не переобучаем — проверяется та, что на стенде.

Проверяется итоговый вердикт Щита в бэкенде (модель + признаки схемы), как в eval_manual.py.
Пока текстов меньше 30, скрипт пишет в отчёт, сколько собрано, и не считает метрики.
"""
import math
import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd

ML = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ML.parent / "backend"))
from app.ml import shield_model  # noqa: E402
from app.services import shield  # noqa: E402

DATA, REPORTS = ML / "data", ML / "reports"
FILE = DATA / "messages_test_real_2026.csv"
COLUMNS = ["text", "label", "scheme", "author", "source", "date"]
LABELS = ["drop_recruitment", "other_fraud", "safe"]
SHORT = {"drop_recruitment": "вербовка", "other_fraud": "другое мошенн.", "safe": "норма"}
KIND = {"quote": "дословные сообщения и объявления", "memo": "формулировки из памяток"}
MIN_TEXTS, TARGET_RECALL = 30, 0.9
# Ручной тест команды (ml/reports/metrics.md, раздел «Ручной тест команды»; N-T05 в docs/business/numbers.md)
MANUAL = {"n": 150, "accuracy": 0.83, "recall": 0.83, "precision": 0.93}


def verdict(text: str) -> str:
    label = shield.classify(text)[0]
    return label if label in ("safe", "drop_recruitment") else "other_fraud"


def signals(text: str) -> str:
    """Какие признаки схемы Щита сработали — для разбора ошибок."""
    low = shield._norm(text)
    found = [name for name, (pattern, _) in shield.DROP_SIGNALS.items() if re.search(pattern, low)]
    found += [scheme for pattern, (scheme, _) in shield.OTHER_FRAUD_PATTERNS.items() if re.search(pattern, low)]
    if re.search(shield.LINK, low):
        found.append("link")
    return ", ".join(found) or "нет"


def proba(text: str) -> str:
    if not shield_model.available():
        return "модель не загружена"
    p = shield_model.predict_proba(text)
    return " / ".join(fmt(p[k]) for k in LABELS)


def wilson(k: int, n: int, z: float = 1.96) -> str:
    if not n:
        return "—"
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f"{fmt(max(0, c - h))}–{fmt(min(1, c + h))}"


def fmt(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def metrics(df: pd.DataFrame) -> dict:
    drops = df[df.label == "drop_recruitment"]
    tp = int((drops.pred == "drop_recruitment").sum())
    predicted = int((df.pred == "drop_recruitment").sum())
    return {"n": len(df), "drops": len(drops), "tp": tp, "predicted": predicted,
            "recall": tp / len(drops) if len(drops) else 0.0,
            "precision": tp / predicted if predicted else 0.0,
            "acc_k": int((df.label == df.pred).sum())}


def main():
    df = pd.read_csv(FILE) if FILE.exists() else pd.DataFrame(columns=COLUMNS)
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise SystemExit(f"В {FILE.name} нет столбцов: {', '.join(missing)}")
    no_source = df[df.source.isna() | ~df.source.astype(str).str.startswith("http")]
    if len(no_source):
        raise SystemExit(f"У {len(no_source)} текстов нет ссылки на источник — без неё текст в тест не берём")
    if df.date.isna().any():
        raise SystemExit("У части текстов нет даты публикации источника")
    if "kind" not in df.columns:
        df["kind"] = "quote"

    years = f"{str(df.date.min())[:4]}–{str(df.date.max())[:4]}" if len(df) else "—"
    lines = [
        f"# Щит на реальных текстах из открытых источников ({years})", "",
        f"_Сгенерировано `ml/src/eval_real.py` {date.today():%d.%m.%Y}. Данные — `ml/data/messages_test_real_2026.csv` "
        "(имя файла историческое, даты текстов — в таблице источников)._", "",
    ]
    if len(df) < MIN_TEXTS:
        lines += [
            f"**Тест ещё не собран: {len(df)} текстов из {MIN_TEXTS}–50.** Метрики не считаем — на таком числе они ничего не скажут.", "",
        ]
        REPORTS.mkdir(exist_ok=True)
        (REPORTS / "shield_real.md").write_text("\n".join(lines), encoding="utf-8")
        print("\n".join(lines))
        return

    df["pred"] = [verdict(t) for t in df.text]
    m = metrics(df)
    by_label = df.label.value_counts()
    quotes = df[df.kind == "quote"]
    mq = metrics(quotes)
    dates = pd.to_datetime(df.date)

    lines += [
        "## Что проверяли", "",
        f"**{len(df)} текстов**: вербовка дропов — {by_label.get('drop_recruitment', 0)}, другое мошенничество — "
        f"{by_label.get('other_fraud', 0)}, обычных сообщений — {by_label.get('safe', 0)}. Даты публикаций — "
        f"{dates.min():%d.%m.%Y}–{dates.max():%d.%m.%Y}, источников — {df.source.nunique()}.", "",
        "Два типа текстов (столбец `kind`):", "",
        f"- **{KIND['quote']}** (`quote`) — {len(quotes)}, из них вербовки — {mq['drops']}: цитаты вербовщиков из СМИ и объявления "
        "со скриншотов (Telegram, доски объявлений, «Авито», листовка в подъезде), переписанные дословно;",
        f"- **{KIND['memo']}** (`memo`) — {len(df) - len(quotes)}: фразы, которые Росфинмониторинг («Стопдроп»), Банк России, "
        "МВД, банки и СМИ приводят как типичные слова вербовщиков и мошенников, без конкретной переписки.", "",
        "Правила сбора: только дословный текст, который источник подаёт как сообщение или объявление; пересказы схем и примеры, "
        "которые источник сам называет выдуманными или приводит «примерно», не брали. Эмодзи убраны, многострочные объявления "
        "склеены в одну строку, имена и ссылки замаскированы (`[имя]`, `site.xyz`). Модель не переобучали: проверяется Щит "
        "на стенде (TF-IDF + логрег и признаки схемы в `backend/app/services/shield.py`).", "",
        "### Источники", "",
        "| Источник | Дата | Тип | Вербовка | Другое |", "|---|---|---|---|---|",
    ]
    for (src, dt, kind), g in df.groupby(["source", "date", "kind"], sort=False):
        lines.append(f"| {src} | {pd.to_datetime(dt):%d.%m.%Y} | {kind} | "
                     f"{int((g.label == 'drop_recruitment').sum())} | {int((g.label == 'other_fraud').sum())} |")

    small = " — маленькая выборка" if mq["drops"] < MIN_TEXTS else ""
    lines += [
        "", "## Метрики", "",
        "95% доверительный интервал (ДИ) — по Уилсону; на таких объёмах он широкий, это главное ограничение теста.", "",
        "| Метрика | Все тексты | Только дословные (`quote`) | Ручной тест команды [N-T05] |", "|---|---|---|---|",
        f"| Вербовка: recall | **{fmt(m['recall'])}** ({m['tp']} из {m['drops']}; ДИ {wilson(m['tp'], m['drops'])}) | "
        f"{fmt(mq['recall'])} ({mq['tp']} из {mq['drops']}; ДИ {wilson(mq['tp'], mq['drops'])}){small} | {fmt(MANUAL['recall'])} |",
        f"| Вербовка: precision | {fmt(m['precision'])} ({m['tp']} из {m['predicted']}) | "
        f"{fmt(mq['precision'])} ({mq['tp']} из {mq['predicted']}) | {fmt(MANUAL['precision'])} |",
        f"| Accuracy (3 класса) | {fmt(m['acc_k'] / m['n'])} ({m['acc_k']} из {m['n']}) | "
        f"{fmt(mq['acc_k'] / mq['n'])} ({mq['acc_k']} из {mq['n']}) | {fmt(MANUAL['accuracy'])} |",
        "",
        f"Цель по recall вербовки — ≥ {fmt(TARGET_RECALL)}. Precision здесь считается только против другого мошенничества: "
        "обычных сообщений в тесте нет, поэтому ложные срабатывания на нормальной переписке этот тест не меряет — "
        "их меряет ручной тест (2 из 45). В ручном тесте 0,83 [N-T05] — и accuracy, и recall вербовки на 150 сообщениях "
        "команды (учим на двух авторах, проверяем на третьем).", "",
        "### Путаница классов (строки — правильный ответ, столбцы — вердикт Щита)", "",
        "| | " + " | ".join(SHORT[c] for c in LABELS) + " |", "|---|---|---|---|",
    ]
    for t in LABELS:
        row = df[df.label == t]
        if len(row):
            lines.append(f"| **{SHORT[t]}** ({len(row)}) | " + " | ".join(str(int((row.pred == p).sum())) for p in LABELS) + " |")

    lines += ["", "### Recall вербовки по схемам", "", "| Схема | Текстов | Поймано |", "|---|---|---|"]
    for scheme, g in df[df.label == "drop_recruitment"].groupby("scheme"):
        lines.append(f"| `{scheme}` | {len(g)} | {int((g.pred == 'drop_recruitment').sum())} |")

    errors = df[df.label != df.pred]
    lines += [
        "", "## Ошибки", "",
        "Вероятности модели — вербовка / другое / норма. Признаки — группы правил Щита, которые нашлись в тексте "
        "(`receive`, `forward`, `cut`, `card`, `job` — вербовка; `phishing`, `relative_in_trouble`, `prize` — другое; `link` — ссылка).", "",
        "| Текст | Тип | Метка | Щит | Модель | Признаки |", "|---|---|---|---|---|---|",
    ]
    for r in errors.itertuples():
        text = r.text if len(r.text) <= 160 else r.text[:157] + "…"
        lines.append(f"| {text} | {r.kind} | {SHORT[r.label]} | {SHORT[r.pred]} | {proba(r.text)} | {signals(r.text)} |")

    lines += ["", ANALYSIS]
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "shield_real.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


# Разбор написан по прогону 27.11.2026 (49 текстов). Если набор изменится — перечитать таблицу ошибок и обновить.
ANALYSIS = """## Разбор

**Вербовку Щит ловит и на живых текстах.** Пропущены 2 из 34, оба — дословные объявления, где нет ни карты,
ни перевода, ни процента:

- *Курьер наличных* («Наша компания… отвечает за доставку денежных средств… заказы от судей», «Лента.ру»). Это вербовка
  курьера-дропа, который забирает наличные у жертв. В обучающих шаблонах этой схемы почти нет: Щит учили на картах и
  переводах, а тут «курьерские услуги» и «доставка». Модель колеблется (0,40 вербовка / 0,53 другое), признаков схемы нет —
  без них Щит требует уверенности ≥ 0,6 и отвечает «безопасно».
- *Завуалированная вакансия* («Опытная команда проводит набор… от 1000 до 3000 $ в месяц… информация на сайте»,
  «Октагон»). Из текста не видно, что это дропы: так же выглядит любая фейковая вакансия. Ссылка добавляет балл «другому
  мошенничеству» — Щит ответил «другое мошенничество», то есть предупредил, но не о той схеме. Для подростка исход
  почти тот же (экран «это опасно»), но в метрике это ошибка.

**Путаницы «другое мошенничество → вербовка» нет**, поэтому precision вербовки — 1,00. Зато 7 из 15 текстов другого
мошенничества Щит пропустил как обычные: это короткие фразы без ссылки и без слов из правил («Это ты на фото?»,
«Смотрю на фото, вспоминаю тебя», «Вы финансируете запрещенную организацию», «На ваших банковских счетах обнаружены
неучтенные средства», «Привет, у тебя будет 2500 евро до этой пятницы?»). Правила «другого мошенничества» в Щите
знают три схемы — звонок «службы безопасности», «родственник в беде» и «выигрыш»; голосования, «фото», «декларирование»,
просьбы в долг со взломанного аккаунта в них не входят. Это слабое место Щита, но не его главная задача — вербовка.

**Что улучшить (без переобучения сейчас):**

1. В признаки схемы добавить курьерскую вербовку: «доставка денежных средств», «забрать наличные/вещи», «курьер»
   вместе с оплатой — и новые схемы другого мошенничества: «это ты на фото», «проголосуй/отметь за», «одолжи/будет …
   до пятницы», «неучтенные средства», «задекларировать». Это правила, а не модель; проверять на ручном тесте, чтобы не
   выросли ложные срабатывания на нормальных сообщениях.
2. В следующем цикле обучения добавить шаблоны курьерской вербовки и завуалированных вакансий, а этот набор держать
   отдельно как тест (в обучение его не брать).
3. Пополнять набор: дословных текстов вербовки пока 18 — мало для узкого интервала. Лучше всего сработали скриншоты
   объявлений в материалах СМИ и банков (Skillbox Media, «Райффайзен Медиа», «Лапша Медиа»).

## Ограничения

- **Маленькая выборка.** 34 текста вербовки, из них 18 дословных: интервал для recall широкий (см. таблицу).
  Это проверка «на живой речи», а не точная оценка качества.
- **Тексты из публикаций, а не из переписок подростков.** СМИ и памятки показывают самые типичные и самые явные
  объявления; личные сообщения вербовщиков подросткам (голосом «от друга», «нейросеть-работодатель», «Пушкинская
  карта», «помоги с переводом для учёбы») в открытых источниках дословно почти не цитируют — их в наборе нет.
- **Половина текстов вербовки — формулировки из памяток**, а не конкретные сообщения. На них Щит не ошибся (16 из 16), но
  это короткие фразы в той же лексике, что и обучающие шаблоны; честнее смотреть на столбец «Только дословные».
- **Годы 2023–2026**, а не только 2026: дословных текстов 2026 года в открытых источниках нашлось мало.
- **Обычных сообщений в тесте нет** — ложные срабатывания на нормальной переписке меряет ручной тест [N-T05].
"""


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
