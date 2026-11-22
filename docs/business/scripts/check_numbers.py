"""П7: сверка чисел в README, форме и слайдах с реестром чисел. Загружать нельзя, пока скрипт не прошёл чисто.

    python docs/business/scripts/check_numbers.py                 # README, форма, слайды по умолчанию
    python docs/business/scripts/check_numbers.py --strict        # + все числа с единицами, которых нет в реестре
    python docs/business/scripts/check_numbers.py путь/к/файлу.md # свои файлы

Что проверяет:
1. **Устаревшие значения** (STALE ниже: «299», «66,5», «0,998», «втрое», «миллисекунд»). Если значение есть в реестре
   как актуальное, оно не считается устаревшим — так решение о сумме 66,5 млн принимает реестр, а не скрипт.
2. **Числа с ID реестра** вида «66,5 млн ₽ [N12]»: значение рядом с ID должно совпасть с реестром.
3. С `--strict` — числа с единицами (%, ₽, млн, тыс., раз), которых нет в реестре: кандидаты в реестр или на удаление.

Реестр — таблица в docs/business/numbers.md (Э2, ведёт Маша): первая колонка — ID, вторая — значение.
Слайды .pptx читаются через python-pptx (pip install python-pptx), .html — как текст без тегов.
Код возврата: 0 — чисто, 1 — есть находки, 2 — ошибка запуска.
"""
import argparse
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REGISTRY = ROOT / "docs" / "business" / "numbers.md"
DEFAULT_TARGETS = [
    "README.md",
    "docs/pitch/sprint2_report.md",  # текст формы (Э9)
    "docs/pitch/sprint2_slides.md",  # тексты слайдов (Э9)
    "docs/pitch/form_answers.md",
    "docs/pitch/Старт_презентация.pptx",
]
# Устаревшие значения из плана Спринта 2 (П7). Числа — с границами, чтобы «1299» и «66,55» не ловились
STALE = {
    "299": r"(?<![\d,.])299(?![\d,.])",
    "66,5": r"(?<![\d,.])66[,.]5(?![\d])",
    "0,998": r"(?<![\d,.])0[,.]998(?![\d])",
    "0,997": r"(?<![\d,.])0[,.]997(?![\d])",  # PR-AUC до доработки 01.11
    "втрое": r"(?i)втрое",
    "миллисекунд": r"(?i)миллисекунд",
}
# ID реестра: «N-P01», «N-F14» (раздел и номер); короткий вид «N12», «C30» тоже принимаем
ID = r"[A-ZА-ЯЁ]{1,4}(?:-[A-ZА-ЯЁ]{1,3})?-?\d{1,4}"
ID_TAG = re.compile(rf"\[(?P<id>{ID})\]")
NUMBER = r"\d{1,3}(?:[  ]\d{3})+(?:[,.]\d+)?|\d+(?:[,.]\d+)?"
NUM_WITH_ID = re.compile(rf"(?P<num>{NUMBER})[^\[\n\d]{{0,25}}\[(?P<id>{ID})\]")
NUM_WITH_UNIT = re.compile(rf"(?P<num>{NUMBER})\s?(?:%|₽|млн|млрд|тыс|раз|п\.\s?п\.)")


def norm(value: str) -> str:
    """«27 000» → «27000», «66,5» → «66.5», «0,40» → «0.4»."""
    v = re.sub(r"[  ]", "", value.strip()).replace(",", ".")
    return v.rstrip("0").rstrip(".") if "." in v else v


def _value_columns(header: list[str]) -> list[int]:
    """Столбцы со значением: «Значение», «Значение (П / Б / О)» или три сценария финмодели."""
    cols = [i for i, h in enumerate(header) if h.lower().startswith(("значение", "пессимист", "базов", "оптимист"))]
    return cols or [1]


def load_registry(path: Path) -> dict[str, set[str]]:
    """ID → все числа из столбцов значения. В строке их бывает несколько («0,70 → 0,998», «27% → 2,3%»,
    три сценария финмодели) — число рядом с ID должно совпасть с одним из них."""
    if not path.exists():
        return {}
    registry: dict[str, set[str]] = {}
    value_cols = [1]
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip().strip("*`").strip() for c in line.strip().strip("|").split("|")]
        if cells and cells[0] == "ID":
            value_cols = _value_columns(cells)
            continue
        if len(cells) < 2 or not re.fullmatch(ID, cells[0]):
            continue
        values = {norm(m.group(0)) for i in value_cols if i < len(cells) for m in re.finditer(NUMBER, cells[i])}
        if values:
            registry[cells[0]] = values
    return registry


def read_text(path: Path) -> list[str]:
    """Строки файла; у .pptx — «слайд N: текст фигуры»."""
    if path.suffix.lower() == ".pptx":
        try:
            from pptx import Presentation
        except ImportError:
            print(f"! {path}: нужен python-pptx (pip install python-pptx) — слайды не проверены", file=sys.stderr)
            return []
        lines = []
        for i, slide in enumerate(Presentation(str(path)).slides, 1):
            for shape in slide.shapes:
                if shape.has_text_frame:
                    for p in shape.text_frame.paragraphs:
                        text = "".join(r.text for r in p.runs).strip()
                        if text:
                            lines.append(f"[слайд {i}] {text}")
        return lines
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() in (".html", ".htm"):
        text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", text)))
    return text.splitlines()


def check(paths: list[Path], registry: dict[str, str], strict: bool) -> int:
    current = set().union(*registry.values()) if registry else set()
    problems = 0
    for path in paths:
        if not path.exists():
            print(f"- {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}: файла нет — пропущен")
            continue
        rel = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
        for n, line in enumerate(read_text(path), 1):
            for label, pattern in STALE.items():
                for m in re.finditer(pattern, line):
                    if norm(m.group(0)) in current:
                        continue  # значение подтверждено реестром
                    problems += 1
                    print(f"УСТАРЕЛО  {rel}:{n}: «{label}» → {line.strip()[:140]}")
            for m in NUM_WITH_ID.finditer(line):
                want = registry.get(m.group("id"))
                if want is None:
                    problems += 1
                    print(f"НЕТ ID    {rel}:{n}: [{m.group('id')}] нет в реестре → {line.strip()[:140]}")
                elif norm(m.group("num")) not in want:
                    problems += 1
                    print(f"РАСХОДИТСЯ {rel}:{n}: {m.group('num')} [{m.group('id')}], в реестре {' / '.join(sorted(v.replace('.', ',') for v in want))}")
            if strict and registry:
                for m in NUM_WITH_UNIT.finditer(line):
                    if norm(m.group("num")) not in current:
                        problems += 1
                        print(f"НЕ В РЕЕСТРЕ {rel}:{n}: {m.group(0)} → {line.strip()[:140]}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Сверка чисел с реестром (П7)")
    parser.add_argument("files", nargs="*", help="файлы для проверки (по умолчанию README, форма, слайды)")
    parser.add_argument("--registry", type=Path, default=REGISTRY)
    parser.add_argument("--strict", action="store_true", help="числа с единицами, которых нет в реестре, — тоже находки")
    args = parser.parse_args(argv)

    registry = load_registry(args.registry)
    if registry:
        print(f"Реестр: {len(registry)} ID", file=sys.stderr)
    else:
        print(f"! Реестр {args.registry} пуст или не найден — проверяю только устаревшие значения", file=sys.stderr)
    paths = [Path(f).resolve() for f in args.files] if args.files else [ROOT / f for f in DEFAULT_TARGETS]
    problems = check(paths, registry, args.strict)
    print(f"\nНаходок: {problems}. " + ("Чисто — можно загружать." if problems == 0 else "Загружать нельзя, пока поиск не пуст."))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
