// Аватар героя без сети: тот же каталог (content/avatar.json) и те же правила, что у сервера (backend/app/api/avatar.py).
// Пол, кожа и глаза открыты сразу; причёски и одежда — свои у каждого пола и открываются за уроки, квест, действия и
// уровни. Хранятся только коды предметов у своего героя (C66).
import catalog from '../content/avatar.json'
import type { Account, Lesson } from './types'

export interface AvatarItem {
  id: string
  title: string
  unlock?: string[]
  gender?: 'female' | 'male'
  swatch?: string
}
export interface AvatarCategory {
  id: string
  title: string
  items: AvatarItem[]
}
export type AvatarSelection = Record<string, string>
export interface AvatarState {
  categories: AvatarCategory[]
  selected: AvatarSelection
  unlocked: string[]
}

export const AVATAR_CATEGORIES = (catalog as unknown as { categories: AvatarCategory[] }).categories

export const fits = (item: AvatarItem, gender: string | undefined) => !item.gender || item.gender === gender

function isOpen(item: AvatarItem, xp: number, done: Set<string>): boolean {
  return (item.unlock ?? []).every((cond) => (cond.startsWith('xp:') ? xp >= Number(cond.slice(3)) : done.has(cond)))
}

function pick(cat: AvatarCategory, gender: string | undefined, opened: Set<string>, wanted: string | undefined): string {
  const ok = cat.items.filter((i) => fits(i, gender))
  if (wanted && ok.some((i) => i.id === wanted) && opened.has(wanted)) return wanted
  return (ok.find((i) => opened.has(i.id)) ?? ok[0]).id
}

/** Состояние аватара: каталог, выбор (пол — первым, от него зависят причёска и одежда) и что открыто. */
export function avatarState(acc: Pick<Account, 'xp' | 'done' | 'avatar'>): AvatarState {
  const done = new Set(acc.done)
  const unlocked = AVATAR_CATEGORIES.flatMap((c) => c.items).filter((i) => isOpen(i, acc.xp, done)).map((i) => i.id)
  const opened = new Set(unlocked)
  const selected: AvatarSelection = {}
  for (const cat of AVATAR_CATEGORIES) selected[cat.id] = pick(cat, selected.gender, opened, acc.avatar?.[cat.id])
  return { categories: AVATAR_CATEGORIES, selected, unlocked }
}

/** Сохранить выбор без сети — те же проверки, что на сервере: предмет есть, открыт и подходит полу. */
export function saveAvatarLocal(acc: Account, selected: AvatarSelection): AvatarState {
  const done = new Set(acc.done)
  const byCat = Object.fromEntries(AVATAR_CATEGORIES.map((c) => [c.id, c.items]))
  for (const [cat, id] of Object.entries(selected)) {
    const item = byCat[cat]?.find((i) => i.id === id)
    if (!item) throw new Error('Такого предмета нет в каталоге')
    if (!isOpen(item, acc.xp, done)) throw new Error('Этот предмет ещё не открыт: он откроется за урок, квест или уровень')
  }
  const gender = selected.gender ?? avatarState(acc).selected.gender
  for (const [cat, id] of Object.entries(selected)) {
    if (!fits(byCat[cat].find((i) => i.id === id)!, gender)) throw new Error('Этот предмет для другого варианта аватара')
  }
  acc.avatar = { ...(acc.avatar ?? {}), ...selected }
  return avatarState(acc)
}

/** Выбор по умолчанию для пола: первый открытый без условий предмет каждой категории. */
export function defaultAvatar(gender?: string): AvatarSelection {
  const out: AvatarSelection = {}
  for (const c of AVATAR_CATEGORIES) {
    if (c.id === 'gender') {
      out.gender = gender ?? c.items[0].id
      continue
    }
    out[c.id] = (c.items.find((i) => !i.unlock?.length && fits(i, out.gender)) ?? c.items[0]).id
  }
  return out
}

/** Аватар настроен — выбор отличается от умолчания. Пока нет — показываем портрет героя. */
export function isCustomAvatar(state: AvatarState | null | undefined): state is AvatarState {
  if (!state) return false
  const def = defaultAvatar()
  return state.categories.some((c) => state.selected[c.id] !== def[c.id])
}

const QUESTS: Record<string, string> = { drop_job: 'А что было бы, если…' }
const ACTIONS: Record<string, string> = { safe_exit: '«Безопасный выход» до конца' }

/** «Откроется: урок «Как узнать мошенника»», «… уровень 3» — чем открывается предмет. */
export function unlockHint(item: AvatarItem, lessons: Lesson[]): string {
  const parts = (item.unlock ?? []).map((cond) => {
    const [kind, id] = cond.split(':')
    if (kind === 'xp') return Number(id) % 100 === 0 ? `уровень ${Number(id) / 100 + 1}` : `${id} XP`
    if (kind === 'lesson') return `урок «${lessons.find((l) => l.id === id)?.short ?? id}»`
    if (kind === 'quest') return `квест «${QUESTS[id] ?? id}»`
    if (kind === 'action') return ACTIONS[id] ?? cond
    return cond
  })
  return parts.length ? `Откроется: ${parts.join(' и ')}` : ''
}
