// Карты героя. Основная — «Старт» или «Детский банк»; «Пушкинская карта» показывается рядом, если она есть.
// У Льва сначала только «Пушкинская»; после «Открыть карту „Старт“» из витрины она остаётся — карт становится две.
// Та же логика на сайте — frontend/src/lib.ts (heroCards).
import type { Persona } from './types'

export type CardKind = 'start' | 'kids' | 'pushkin'

export interface HeroCard {
  kind: CardKind
  title: string
  amount: number
  note?: string
}

/** Карты героя: первая — основная (крупная на главной), остальные — под ней. */
export function heroCards(p: Persona): [HeroCard, ...HeroCard[]] {
  const pushkin: HeroCard = { kind: 'pushkin', title: '«Пушкинская карта»', amount: p.pushkin_balance ?? 0, note: 'на театр, кино и концерты' }
  if (p.segment === 'pushkin') return [pushkin]
  const main: HeroCard =
    p.segment === 'kids'
      ? { kind: 'kids', title: '«Детский банк» · карта к счёту мамы', amount: p.balance }
      : { kind: 'start', title: 'Карта «Старт» · •• 4821', amount: p.balance }
  return p.pushkin_balance != null ? [main, pushkin] : [main]
}
