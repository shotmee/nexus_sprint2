"""Э6: инвестиции до полного запуска (66,5 млн ₽, базовый сценарий) — по этапам пилота и работам.

    python docs/business/scripts/split_investment.py

Суммы не меняются: это те же строки финмодели (build_finmodel.py), разложенные по кварталам Q1–Q3 2027, на которые
финмодель уже ставит затраты. Этап = квартал: теневой режим — Q1, мягкий режим — Q2, A/B — Q3. Полная разработка
(федеральный запуск, этап 2 для 23+) начинается после решения по A/B, с Q4 2027, и в 66,5 млн не входит.

Номера строк — в build_finmodel.py. Если Маша (Э4) меняет график затрат, правим ровно эти константы и перезапускаем.
"""

# ---- Команда (стр. 259–269: ROLES, колонка «FTE: разработка и пилот»), тыс. ₽ в месяц × FTE
ROLES_BUILD = {
    "Продакт-менеджер": (400, 1),
    "Backend-разработчик": (330, 2),
    "Мобильный разработчик": (340, 2),
    "ML-инженер": (370, 1),
    "Аналитик данных": (260, 1),
    "QA-инженер": (230, 1),
    "Дизайнер": (260, 1),
    "ИБ / комплаенс": (360, 0.5),
    "Методист и юрист": (200, 0.5),
}
CONTRIB, OVERHEAD = 0.30, 0.15  # стр. 244–245
CONTINGENCY = 0.10  # стр. 248
OVERRUN = 1.00  # стр. 249, база
REWARD = 20  # ₽ на MAU в год, стр. 246, база
SOM_THOUSANDS = 2900  # SOM базового сценария, ≈ 2,9 млн (business_model.md, раздел 2)
ADOPT = [0, 0, 0.02]  # стр. 315: охват в Q1–Q3 2027

# ---- График затрат по кварталам Q1, Q2, Q3 2027 (стр. 323–342), млн ₽
SCHEDULE = {
    "Сервер для on-prem LLM (GPU)": ("s_gpu, стр. 323", [6.0, 0, 0]),
    "Частное облако ВТБ": ("s_cloud, стр. 325", [0, 0.45, 0.45]),
    "Аудит ИБ, пентест, 152-ФЗ": ("s_sec, стр. 327", [0, 0, 3.0]),
    "Контент и юр. экспертиза": ("s_legal, стр. 329", [0, 1.5, 0]),
    "Маркетинг запуска пилота": ("s_mkt_launch, стр. 331", [0, 0, 2.0]),
    "Мост «Детский банк» → «Старт»": ("s_bridge, стр. 338", [0, 2.0, 1.0]),
    "«Пушкинская карта» → «Старт»": ("s_push, стр. 340", [0, 0, 1.5]),
}

STAGES = ["Этап 0. Теневой режим (Q1 2027)", "Этап 1. Мягкий режим (Q2 2027)", "Этап 2. A/B-пилот (Q3 2027)"]


def main() -> None:
    loaded = (1 + CONTRIB) * (1 + OVERHEAD)
    team_q = sum(sal * fte for sal, fte in ROLES_BUILD.values()) * 1000 * loaded * 3 / 1e6
    rows: dict[str, list[float]] = {"Команда разработки и пилота (10 FTE)": [team_q] * 3}
    for name, (_, vals) in SCHEDULE.items():
        rows[name] = vals
    rows["Вознаграждения пользователям (≈)"] = [SOM_THOUSANDS * 1000 * a * REWARD / 4 / 1e6 for a in ADOPT]

    subtotal = [sum(v[q] for v in rows.values()) for q in range(3)]
    reserve = [s * CONTINGENCY for s in subtotal]
    total = [(s + r) * OVERRUN for s, r in zip(subtotal, reserve)]

    print("| Работа | " + " | ".join(STAGES) + " | Итого |")
    print("|---|---:|---:|---:|---:|")
    for name, vals in rows.items():
        if any(vals):
            print(f"| {name} | " + " | ".join(f"{v:.2f}" if v else "—" for v in vals) + f" | {sum(vals):.2f} |")
    print("| Резерв 10% | " + " | ".join(f"{r:.2f}" for r in reserve) + f" | {sum(reserve):.2f} |")
    print("| **Итого этап** | " + " | ".join(f"**{t:.1f}**" for t in total) + f" | **{sum(total):.1f}** |")
    cum, acc = [], 0.0
    for t in total:
        acc += t
        cum.append(acc)
    print("| Под риском к концу этапа (нарастающим итогом) | " + " | ".join(f"{c:.1f}" for c in cum) + " | |")


if __name__ == "__main__":
    main()
