// Виды копилки и ставки — те же, что на сайте (backend/app/services/deposits.py, реестр чисел N-D01…N-D06).
// Ставки по данным на ноябрь 2026; деньги демо, проценты показываем расчётом.
export type DepositKind = 'flex' | 'term'

export const FLEX_RATE = 8.3 // % годовых; снять и пополнить можно в любой момент
export const TERMS: { months: number; rate: number }[] = [
  { months: 3, rate: 12.6 },
  { months: 6, rate: 12.9 },
  { months: 12, rate: 12.7 },
] // вклад на срок: деньги лежат до конца срока

export const MAX_TERM_RATE = Math.max(...TERMS.map((t) => t.rate))

export function rateFor(kind: DepositKind, months?: number | null): number {
  if (kind === 'flex') return FLEX_RATE
  const t = TERMS.find((x) => x.months === months)
  if (!t) throw new Error('Срок вклада — 3, 6 или 12 месяцев')
  return t.rate
}

/** Ожидаемый доход по простой ставке: для вклада на срок — за срок, для свободной копилки — за год */
export function income(amount: number, kind: DepositKind, rate: number, months?: number | null) {
  const m = kind === 'term' ? months ?? 12 : 12
  return { value: (amount * rate * m) / 1200, label: kind === 'term' ? `за ${m} мес` : 'за год' }
}

export const fmtRate = (x: number) => `${String(x).replace('.', ',')}%`
