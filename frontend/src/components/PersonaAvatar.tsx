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

/** Аватар из конструктора настроен: хоть в одной категории выбран не первый предмет каталога. Пока не настроен —
 *  в шапке и профиле портрет героя. */
export const isCustomAvatar = (a: AvatarState | null): a is AvatarState =>
  !!a && a.categories.some((c) => c.items.length > 0 && a.selected[c.id] !== c.items[0].id)

export default function PersonaAvatar({ id, name, className = '' }: { id: string; name: string; className?: string }) {
  const src = PORTRAIT[id]
  if (src) return <img src={src} alt="" draggable={false} className={`shrink-0 bg-brand-soft object-cover ${className}`} />
  return (
    <span className={`grid shrink-0 place-items-center font-extrabold text-white ${className}`} style={{ background: AVATAR_GRADIENT[id] ?? AVATAR_GRADIENT.artem }}>
      {name[0]}
    </span>
  )
}
