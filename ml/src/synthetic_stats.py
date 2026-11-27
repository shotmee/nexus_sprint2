"""Числа для reports/synthetic_vs_od2506.md: важности признаков и параметры синтетики дропов.

    python src/synthetic_stats.py

Ничего не записывает: модель и данные не меняются, отчёт пишется руками по выводу скрипта.
1. Важность признаков (PredictionValuesChange) из backend/app/ml/models/risk.cbm — сверка с metrics.md.
2. Синтетика пересобирается в памяти тем же генератором (3000 клиентов, 60 дней, seed=42, как в train_risk.py);
   проверяем, что тестовая выборка совпадает с metrics.md (12447 переводов, 3030 транзитов).
3. Параметры дропов, которые можно сверить с открытой статистикой: возраст, суммы зачислений от «жертв»
   и транзитов, доля пересылки и наличных, время до пересылки, ночь, частота, доля дропов среди клиентов.
   Зачисления внутри drop_episode помечаем обёрткой над Client.add — поток случайных чисел не меняется.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier

import gen_transactions as gt
from features import FEATURES, build_dataset
from train_risk import split_clients

MODELS = Path(__file__).resolve().parents[2] / "backend" / "app" / "ml" / "models"
DROPS = ["drop_newbie", "drop_active"]


def importances() -> None:
    model = CatBoostClassifier()
    model.load_model(str(MODELS / "risk.cbm"))
    meta = json.loads((MODELS / "risk_meta.json").read_text(encoding="utf-8"))
    imp = sorted(zip(meta["features"], model.get_feature_importance()), key=lambda x: -x[1])
    print("## Важность признаков (PredictionValuesChange, сумма 100)")
    for name, v in imp:
        print(f"  {name}: {v:.1f}")


def generate_tagged():
    """gt.generate, но с пометкой операций, созданных внутри drop_episode."""
    episode_tx: list[dict] = []
    orig_episode, orig_add = gt.Client.drop_episode, gt.Client.add

    def episode(self, *a, **kw):
        self._in_episode = True
        try:
            return orig_episode(self, *a, **kw)
        finally:
            self._in_episode = False

    def add(self, ts, amount, direction, counterparty, channel, label=0):
        n = len(self.txs)
        orig_add(self, ts, amount, direction, counterparty, channel, label)
        if getattr(self, "_in_episode", False) and len(self.txs) > n:
            episode_tx.append({"client_id": self.id, "profile": self.profile, "ts": ts, "amount": round(float(amount), 0),
                               "direction": direction, "channel": channel, "label": label})

    gt.Client.drop_episode, gt.Client.add = episode, add
    try:
        tx, clients = gt.generate(3000, 60, 42)
    finally:
        gt.Client.drop_episode, gt.Client.add = orig_episode, orig_add
    return tx, clients, pd.DataFrame(episode_tx)


def q(s: pd.Series) -> str:
    return f"среднее {s.mean():,.0f}, медиана {s.median():,.0f}, p10–p90 {s.quantile(.1):,.0f}–{s.quantile(.9):,.0f}".replace(",", " ")


def main():
    importances()
    tx, clients, ep = generate_tagged()

    ds = build_dataset(tx, clients)
    split = split_clients(ds)
    test = ds[ds.client_id.isin(split["test"])]
    print(f"\n## Воспроизводимость: тест {test.client_id.nunique()} клиентов, {len(test)} переводов, "
          f"транзитов {int(test.label.sum())} (metrics.md: 600 / 12447 / 3030)")

    drops = clients[clients.profile.isin(DROPS)]
    print("\n## Клиенты")
    print(f"  всего {len(clients)}, дропов {len(drops)} ({len(drops) / len(clients):.1%}); "
          f"по профилям: {clients.profile.value_counts().to_dict()}")
    print(f"  дропы: возраст {drops.age.min()}–{drops.age.max()}, младше 18 — {(drops.age < 18).mean():.1%}, "
          f"14–15 — {(drops.age < 16).mean():.1%}")
    for p in DROPS:
        d = clients[clients.profile == p]
        print(f"  {p}: {len(d)}, младше 18 — {(d.age < 18).mean():.1%}")

    inc = ep[ep.direction == "in"]
    out = ep[(ep.direction == "out") & (ep.label == 1)]
    cash = ep[(ep.direction == "out") & (ep.channel == "cash")]
    print("\n## Суммы, ₽")
    print(f"  зачисление от «жертвы» в эпизоде дропа: {q(inc.amount)} (n={len(inc)})")
    for p in DROPS:
        print(f"    {p}: {q(inc[inc.profile == p].amount)}")
    print(f"  транзитный перевод (label=1): {q(out.amount)} (n={len(out)})")
    print(f"  доля транзитов с stranger_incoming_24h > 100 тыс.: {(ds[ds.label == 1].stranger_incoming_24h > 100_000).mean():.1%}, "
          f"> 200 тыс.: {(ds[ds.label == 1].stranger_incoming_24h > 200_000).mean():.1%}")
    print(f"  максимум stranger_incoming_24h у транзита: {ds[ds.label == 1].stranger_incoming_24h.max():,.0f}".replace(",", " "))

    print("\n## Куда уходят деньги из эпизодов")
    total_in = inc.amount.sum()
    print(f"  переслано дальше: {out.amount.sum() / total_in:.1%} зачислений, снято наличными: {cash.amount.sum() / total_in:.1%}")
    print(f"  клиентов-дропов со снятием наличных: {cash.client_id.nunique()} из {ep.client_id.nunique()}")

    tr = ds[ds.label == 1]
    print("\n## Время")
    print(f"  минут от последнего зачисления незнакомца до транзита: медиана {tr.minutes_since_stranger_incoming.median():.0f}, "
          f"доля ≤ 60 мин {(tr.minutes_since_stranger_incoming <= 60).mean():.1%}")
    print(f"  транзиты ночью (00–06): {tr.is_night.mean():.1%}; честные переводы ночью: {ds[ds.label == 0].is_night.mean():.1%}")
    print(f"  транзит новому получателю: {tr.is_new_recipient.mean():.1%}; честный перевод новому: "
          f"{ds[ds.label == 0].is_new_recipient.mean():.1%}")

    print("\n## Частота (60 дней)")
    for p in DROPS:
        e = ep[ep.profile == p]
        per = e.groupby("client_id").size()
        print(f"  {p}: операций в эпизодах на дропа — медиана {per.median():.0f}, транзитов — "
              f"{e[e.label == 1].groupby('client_id').size().median():.0f}")
    print(f"  все дропы: операций в эпизодах на дропа за 60 дней — медиана {ep.groupby('client_id').size().median():.0f}, "
          f"в пересчёте на год ×365/60 — {ep.groupby('client_id').size().median() * 365 / 60:.0f}")
    print(f"\n## Каналы: {tx.channel.value_counts().to_dict()}; поля операции: {list(tx.columns)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
