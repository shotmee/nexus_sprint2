// Аватары героев — рисованные портреты в цветах «Старта» (синий из лого на светло-голубом).
// Те же картинки в приложении — mobile/src/components/persona-avatar.tsx. Нет картинки у героя — буква на градиенте.
import artem from '../assets/personas/artem.webp'
import dima from '../assets/personas/dima.webp'
import katya from '../assets/personas/katya.webp'
import lev from '../assets/personas/lev.webp'
import sonya from '../assets/personas/sonya.webp'
import type { AvatarState } from '../api/types'
import { AVATAR_GRADIENT } from '../lib'

const PORTRAIT: Record<string, string> = { artem, dima, katya, sonya, lev }

/** Выбор по умолчанию: первый открытый без условий предмет категории, подходящий полу (пол по умолчанию — первый). */
export function defaultAvatar(a: AvatarState, gender?: string): Record<string, string> {
  const out: Record<string, string> = {}
  for (const c of a.categories) {
    const g = c.id === 'gender' ? undefined : (gender ?? out.gender)
    const item = c.items.find((i) => !i.unlock?.length && (!i.gender || i.gender === g)) ?? c.items[0]
    if (item) out[c.id] = c.id === 'gender' && gender ? gender : item.id
  }
  return out
}

/** Аватар из конструктора настроен: выбор отличается от умолчания. Пока не настроен — в шапке и профиле портрет героя. */
export const isCustomAvatar = (a: AvatarState | null): a is AvatarState => {
  if (!a) return false
  const def = defaultAvatar(a)
  return a.categories.some((c) => a.selected[c.id] !== def[c.id])
}

export default function PersonaAvatar({ id, name, className = '' }: { id: string; name: string; className?: string }) {
  const src = PORTRAIT[id]
  if (src) return <img src={src} alt="" draggable={false} className={`shrink-0 bg-brand-soft object-cover ${className}`} />
  return (
    <span className={`grid shrink-0 place-items-center font-extrabold text-white ${className}`} style={{ background: AVATAR_GRADIENT[id] ?? AVATAR_GRADIENT.artem }}>
      {name[0]}
    </span>
  )
}
