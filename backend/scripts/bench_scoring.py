"""Замер скорости скоринга перевода на одном ядре (Б7; число — в docs/security/ai_governance.md, «Скорость»).

    cd backend && python scripts/bench_scoring.py            # таблица в markdown
    cd backend && python scripts/bench_scoring.py --n 5000   # больше повторов

Что меряем по отдельности, чтобы было видно узкое место (docs/tech/architecture_choice.md, раздел 2):
1. модель: CatBoost predict_proba на одной строке признаков;
2. модель + причины: то, что делает risk_model.predict (вероятность и SHAP для экрана);
3. признаки: сборка признаков по истории операций клиента (transfer_features);
4. весь скоринг перевода: score_transfer — признаки + модель + причины по профилю.
Данные — синтетический герой из content/ (как в демо). Один поток: CatBoost и BLAS ограничены одним ядром.
"""
import argparse
import os
import platform
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(var, "1")
os.environ.setdefault("PERSIST_STATE", "0")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ml import risk_model  # noqa: E402
from app.ml.features import FEATURES  # noqa: E402
from app.services import risk  # noqa: E402
from app.services.bank import bank  # noqa: E402


def measure(fn, n: int) -> tuple[float, float, float]:
    for _ in range(min(200, n)):  # прогрев: загрузка модели и кэши не должны портить замер
        fn()
    times = []
    for _ in range(n):
        t = time.perf_counter_ns()
        fn()
        times.append((time.perf_counter_ns() - t) / 1e6)
    times.sort()
    return statistics.median(times), times[int(0.99 * (len(times) - 1))], statistics.mean(times)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--n", type=int, default=2000, help="повторов на каждый замер")
    parser.add_argument("--persona", default="artem")
    args = parser.parse_args()

    if not risk_model.available():
        print("Модель не загружена (нет catboost или файла модели) — мерить нечего", file=sys.stderr)
        return 2
    model, _ = risk_model._load()
    account = bank.get(args.persona)
    to, amount = "Незнакомец", 27000.0
    features = risk.transfer_features(account, to, amount)
    row = [[features[name] for name in FEATURES]]

    rows = [
        ("Модель: CatBoost, одна строка", lambda: model.predict_proba(row, thread_count=1)),
        ("Модель + причины (SHAP) для экрана", lambda: risk_model.predict(features)),
        (f"Признаки по истории клиента ({len(account.transactions)} операций)",
         lambda: risk.transfer_features(account, to, amount)),
        ("Весь скоринг перевода", lambda: risk.score_transfer(account, to, amount)),
    ]
    print(f"Замер {datetime.now():%d.%m.%Y %H:%M}, {platform.processor() or platform.machine()}, "
          f"Python {platform.python_version()}, один поток, {args.n} повторов\n")
    print("| Что | p50, мс | p99, мс | среднее, мс |")
    print("|---|---|---|---|")
    for title, fn in rows:
        p50, p99, mean = measure(fn, args.n)
        print(f"| {title} | {p50:.3f} | {p99:.3f} | {mean:.3f} |")

    # Пакетом: так считает теневой режим (вариант А) — переводы за интервал, без причин для экрана
    batch = row * 1000
    p50, p99, _ = measure(lambda: model.predict_proba(batch, thread_count=1), max(20, args.n // 50))
    print(f"| Модель пакетом по 1 000 переводов, в пересчёте на один | {p50 / 1000:.4f} | {p99 / 1000:.4f} | — |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
