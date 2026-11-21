"""Э7: мощность A/B-пилота — различит ли он снижение дроп-кейсов на 8% и на 15%.

    python docs/business/scripts/pilot_power.py

Исходные данные — из финмодели и business_model.md (раздел 7): частота дроп-кейсов 1,74% в год среди молодых клиентов,
пилот 3 месяца, по ~150 тыс. клиентов в тестовой и контрольной группе. Сравнение двух долей, нормальное приближение.
"""
from math import sqrt
from statistics import NormalDist

Z = NormalDist()
P_YEAR = 0.0174  # вероятность стать дропом за год (финмодель, «Дроп-кейсы», business_model.md раздел 5.2)
N_GROUP = 150_000  # клиентов в каждой группе (business_model.md, раздел 7)
ALPHA, POWER = 0.05, 0.80
BASE_EFFECT, STOP_EFFECT = 0.15, 0.08  # целевое снижение и нынешний стоп-критерий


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


def num(x: float) -> str:
    return f"{x:,.0f}".replace(",", " ")


def main() -> None:
    for months in (3, 6):
        p0 = p_period(months)
        print(f"## Пилот {months} мес.: частота дроп-кейсов в контроле {p0 * 100:.3f}%")
        print(f"- Снижение на 15% отличить от нуля (мощность 80%): {num(n_detect(p0, BASE_EFFECT))} клиентов в группе")
        print(f"- Снижение на 8% отличить от нуля: {num(n_detect(p0, STOP_EFFECT))} клиентов в группе")
        print(f"- При {num(N_GROUP)} в группе: мощность для 15% — {power_detect(p0, BASE_EFFECT, N_GROUP):.0%}, "
              f"для 8% — {power_detect(p0, STOP_EFFECT, N_GROUP):.0%}")
        print(f"- При {num(N_GROUP)} в группе и истинных 15%: 95% ДИ снижения ±{half_width_pp(p0, BASE_EFFECT, N_GROUP):.1f} п. п.")
        print(f"- Отличить 15% от 8% (отвергнуть «не больше 8%» при истинных 15%): "
              f"{num(n_separate(p0, STOP_EFFECT, BASE_EFFECT))} клиентов в группе")
        print()


if __name__ == "__main__":
    main()
