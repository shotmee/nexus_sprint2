import type { Persona, RiskLevel, Transaction } from './api/types'

export const rub = (x: number) => `${Math.round(x).toLocaleString('ru-RU')} ₽`

export const signedRub = (t: Transaction) => `${t.direction === 'in' ? '+' : '−'}${rub(t.amount)}`

export const CATEGORIES: Record<string, { label: string; color: string }> = {
  food: { label: 'Еда', color: '#ff9f43' },
  clothes: { label: 'Одежда', color: '#ff5fa2' },
  subscriptions: { label: 'Подписки', color: '#5b3df5' },
  fun: { label: 'Развлечения', color: '#3cc3f0' },
  transfers: { label: 'Переводы', color: '#22b07d' },
  other: { label: 'Остальное', color: '#b7bccb' },
}

export const categoryOf = (t: Transaction) => CATEGORIES[t.category ?? ''] ? t.category! : t.channel === 'sbp' ? 'transfers' : 'other'

export const RISK_LABEL: Record<RiskLevel, string> = { low: 'Низкий', medium: 'Средний', high: 'Высокий' }
export const RISK_COLOR: Record<RiskLevel, string> = {
  low: 'var(--color-risk-low)',
  medium: 'var(--color-risk-medium)',
  high: 'var(--color-risk-high)',
}

export const formatDate = (iso: string) => {
  const d = new Date(iso)
  const today = new Date()
  const diff = Math.floor((today.setHours(0, 0, 0, 0) - new Date(iso).setHours(0, 0, 0, 0)) / 86_400_000)
  const time = d.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })
  if (diff === 0) return `Сегодня, ${time}`
  if (diff === 1) return `Вчера, ${time}`
  return d.toLocaleDateString('ru-RU', { day: 'numeric', month: 'long' })
}

export const greeting = () => {
  const h = new Date().getHours()
  return h < 6 ? 'Доброй ночи' : h < 12 ? 'Доброе утро' : h < 18 ? 'Добрый день' : 'Добрый вечер'
}

export const AVATAR_GRADIENT: Record<string, string> = {
  artem: 'linear-gradient(135deg, #5b3df5, #3cc3f0)',
  dima: 'linear-gradient(135deg, #ff6b5a, #ff5fa2)',
  katya: 'linear-gradient(135deg, #22b07d, #c8f135)',
  sonya: 'linear-gradient(135deg, #ff9f43, #ff5fa2)',
  lev: 'linear-gradient(135deg, #16171d, #5b3df5)',
}

// Карты героя. Основная — «Старт» или «Детский банк»; «Пушкинская карта» показывается рядом, если она есть.
// У Льва сначала только «Пушкинская»; после «Открыть карту „Старт“» из витрины она остаётся — карт становится две.
// Та же логика в приложении — mobile/src/engine/cards.ts.
export interface HeroCard {
  kind: 'start' | 'kids' | 'pushkin'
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

/** Цвета карт — как в приложении: «Старт» фирменный, «Детский банк» голубой, «Пушкинская» оранжево-розовая */
export const CARD_GRADIENT: Record<HeroCard['kind'], string> = {
  // «Глубокий»: сверху тёмный тон синего из лого, книзу — цвета лого #2b3cff → #2ec5ff
  start: 'linear-gradient(170deg, #1b25b5 0%, #2b3cff 45%, #2ec5ff 100%)',
  kids: 'linear-gradient(135deg, #3cc3f0 0%, #5b3df5 55%, #ff9f43 120%)',
  pushkin: 'linear-gradient(135deg, #ff9f43 0%, #ff5fa2 55%, #8b3df5 120%)',
}

// Файл → data URL (для скриншотов: Щит и доказательства)
export const readAsDataUrl = (file: File) =>
  new Promise<string>((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result))
    reader.onerror = () => reject(reader.error)
    reader.readAsDataURL(file)
  })

// Тема сценария каждого героя — на главной и в окне смены аккаунта
export const PERSONA_TAGS: Record<string, string> = {
  artem: 'Вербовка в дропы',
  dima: 'Угрозы после перевода',
  katya: 'Первая зарплата',
  sonya: 'Переход в 14 лет',
  lev: '«Пушкинская карта»',
}

/** Мобильный номер России: 11 цифр, +7 (или 8), затем 9. То же правило на сервере (schemas.TransferRequest). */
export function isMobilePhone(s: string): boolean {
  const d = s.replace(/\D/g, '')
  return d.length === 11 && (d[0] === '7' || d[0] === '8') && d[1] === '9'
}

/** Номер по мере ввода: «89123456789», «912…» → «+7 912 345-67-89». */
export function formatPhone(raw: string): string {
  let d = raw.replace(/\D/g, '')
  if (!d) return ''
  if (d[0] === '8') d = '7' + d.slice(1)
  else if (d[0] !== '7') d = '7' + d
  d = d.slice(0, 11)
  let out = '+7'
  if (d.length > 1) out += ' ' + d.slice(1, 4)
  if (d.length > 4) out += ' ' + d.slice(4, 7)
  if (d.length > 7) out += '-' + d.slice(7, 9)
  if (d.length > 9) out += '-' + d.slice(9, 11)
  return out
}

/** Новое значение поля номера: стёрли пробел или дефис — стираем и цифру перед ним, иначе поле «залипает». */
export function nextPhone(prev: string, next: string): string {
  const pd = prev.replace(/\D/g, '')
  const nd = next.replace(/\D/g, '')
  return next.length < prev.length && nd === pd ? formatPhone(pd.slice(0, -1)) : formatPhone(next)
}
