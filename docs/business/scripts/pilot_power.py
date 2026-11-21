"""Э7: мощность A/B-пилота — различит ли он снижение дроп-кейсов на 8% и на 15% и что даёт правило решения по порогу.

    python docs/business/scripts/pilot_power.py

Исходные данные — из финмодели и business_model.md (раздел 7): частота дроп-кейсов 1,74% в год среди молодых клиентов.
Дизайн пилота (решение команды 21.11): A/B 6 месяцев, Q2–Q3 2027, по ~250 тыс. клиентов в тестовой и контрольной группе.
Для сравнения считаются и прежние варианты: 3 и 6 месяцев по 150 тыс. Сравнение двух долей, нормальное приближение.

Правило решения (pilot.md, раздел 3): нижняя граница одностороннего 95% ДИ снижения выше порога N-F14 → запуск;
верхняя граница ниже порога → стоп; порог внутри интервала → продлеваем.
"""
from math import sqrt
from statistics import NormalDist

Z = NormalDist()
P_YEAR = 0.0174  # вероятность стать дропом за год (финмодель, «Дроп-кейсы», business_model.md раздел 5.2)
N_GROUP, MONTHS = 250_000, 6  # дизайн пилота: клиентов в каждой группе и длительность (business_model.md, раздел 7)
DESIGNS = [(3, 150_000), (6, 150_000), (MONTHS, N_GROUP)]  # прежние варианты — для сравнения
ALPHA, POWER = 0.05, 0.80
BASE_EFFECT, STOP_EFFECT = 0.15, 0.08  # базовое допущение N-E01 и прежний стоп-критерий
EFFECTS = {"пессимистичный": 0.08, "базовый": 0.15, "оптимистичный": 0.25}  # N-E01: 8% / 15% / 25%
THRESHOLD = 0.1766  # порог безубыточности N-F14 из finmodel.xlsx (лист «Итоги», база; пересчёт 21.11 под A/B в Q2–Q3): 18% (17,7%)


def p_period(months: int) -> float:
    return 1 - (1 - P_YEAR) ** (months / 12)


def var(p: float) -> float:
    return p * (1 - p)


def n_detect(p0: float, effect: float, alpha=ALPHA, power=POWER) -> float:
    """Клиентов в группе, чтобы отличить эффект от нуля (двусторонний тест)."""
    p1 = p0 * (1 - effect)
    return (Z.inv_cdf(1 - alpha / 2) + Z.inv_cdf(power)) ** 2 * (var(p0) + var(p1)) / (p0 - p1) ** 2


def power_detect(p0: float, effect: float, n: float, alpha=ALPHA) -> float:
    p1 = p0 * (1 - effect)
    se = sqrt((var(p0) + var(p1)) / n)
    return Z.cdf(abs(p0 - p1) / se - Z.inv_cdf(1 - alpha / 2))


def half_width_pp(p0: float, effect: float, n: float) -> float:
    """Полуширина 95% доверительного интервала для относительного снижения, п. п."""
    p1 = p0 * (1 - effect)
    return Z.inv_cdf(0.975) * sqrt((var(p0) + var(p1)) / n) / p0 * 100


def n_separate(p0: float, low: float, high: float, alpha=ALPHA, power=POWER) -> float:
    """Клиентов в группе, чтобы при истинном снижении high отвергнуть «снижение не больше low» (односторонний тест)."""
    p_low, p_high = p0 * (1 - low), p0 * (1 - high)
    return (Z.inv_cdf(1 - alpha) + Z.inv_cdf(power)) ** 2 * (2 * var(p0) + var(p_low) + var(p_high)) / 2 / (p_low - p_high) ** 2


def se_rel(p0: float, effect: float, n: float) -> float:
    """Стандартная ошибка оценки относительного снижения (доля)."""
    p1 = p0 * (1 - effect)
    return sqrt((var(p0) + var(p1)) / n) / p0


def decision(p0: float, effect: float, n: float, threshold: float = THRESHOLD, alpha=ALPHA) -> dict[str, float]:
    """Вероятности исходов правила решения при истинном снижении effect."""
    se, z = se_rel(p0, effect, n), Z.inv_cdf(1 - alpha)
    launch = 1 - Z.cdf((threshold + z * se - effect) / se)
    stop = Z.cdf((threshold - z * se - effect) / se)
    return {"запуск": launch, "стоп": stop, "продлить": 1 - launch - stop}


def shares(d: dict[str, float]) -> dict[str, int]:
    """Проценты исходов с округлением по наибольшему остатку — в сумме ровно 100."""
    pct = {k: v * 100 for k, v in d.items()}
    out = {k: int(v) for k, v in pct.items()}
    for k in sorted(pct, key=lambda k: pct[k] - out[k], reverse=True)[:100 - sum(out.values())]:
        out[k] += 1
    return out


def num(x: float) -> str:
    return f"{x:,.0f}".replace(",", " ")


def main() -> None:
    for months, n in DESIGNS:
        p0 = p_period(months)
        mark = " — дизайн пилота" if (months, n) == (MONTHS, N_GROUP) else ""
        print(f"## Пилот {months} мес., {num(n)} в группе{mark}: частота дроп-кейсов в контроле {p0 * 100:.3f}%")
        print(f"- Снижение на 15% отличить от нуля (мощность 80%): {num(n_detect(p0, BASE_EFFECT))} клиентов в группе")
        print(f"- Снижение на 8% отличить от нуля: {num(n_detect(p0, STOP_EFFECT))} клиентов в группе")
        print(f"- При {num(n)} в группе: мощность для 15% — {power_detect(p0, BASE_EFFECT, n):.0%}, "
              f"для 8% — {power_detect(p0, STOP_EFFECT, n):.0%}")
        print(f"- При {num(n)} в группе и истинных 15%: 95% ДИ снижения ±{half_width_pp(p0, BASE_EFFECT, n):.1f} п. п.")
        print(f"- Отличить 15% от 8% (отвергнуть «не больше 8%» при истинных 15%): "
              f"{num(n_separate(p0, STOP_EFFECT, BASE_EFFECT))} клиентов в группе")
        print(f"- Правило по порогу {THRESHOLD:.1%} при {num(n)} в группе:")
        for name, eff in EFFECTS.items():
            d = decision(p0, eff, n)
            print(f"  - истинное снижение {eff:.0%} ({name}): " + ", ".join(f"{k} {v}%" for k, v in shares(d).items()))
        print(f"- Подтвердить «выше порога» при истинных 25% (мощность 80%): "
              f"{num(n_separate(p0, THRESHOLD, EFFECTS['оптимистичный']))} клиентов в группе")
        print(f"- Остановить при истинных 8% (мощность 80%): "
              f"{num(n_separate(p0, EFFECTS['пессимистичный'], THRESHOLD))} клиентов в группе")
        print(f"- Отличить базовые 15% от порога: {num(n_separate(p0, BASE_EFFECT, THRESHOLD))} клиентов в группе")
        print()


if __name__ == "__main__":
    main()
