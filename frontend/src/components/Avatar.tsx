// Аватар героя (внутренний план команды, 1.8): рендеры команды, нарезанные на слои (docs/brand/avatar/build_avatar.py).
// Слои кладутся по порядку: тело нужного оттенка → глаза → одежда → причёска в выбранном цвете. Коды предметов из
// content/avatar.json задают слой: gender, skin_s1…s5, eyes_<цвет>, hair_<f|m><номер>, hc_<цвет>, outfit_<f|m><номер>.
// То же в приложении — mobile/src/components/avatar-view.tsx.
import type { AvatarSelection } from '../api/types'
import { BUST, CANVAS, RECTS } from './avatarLayers'

const FILES = import.meta.glob('../assets/avatar/*.webp', { eager: true, import: 'default' }) as Record<string, string>
const file = (key: string) => FILES[`../assets/avatar/${key}.webp`]

/** Ключи слоёв для выбора, снизу вверх. Нет такого слоя — пропускаем. */
export function avatarLayers(sel: AvatarSelection): string[] {
  const g = sel.gender === 'male' ? 'm' : 'f'
  const skin = (sel.skin ?? 'skin_s2').replace('skin_', '')
  const eyes = (sel.eyes ?? 'eyes_brown').replace('eyes_', '')
  const outfit = /^outfit_[fm](\d)$/.exec(sel.outfit ?? '')?.[1]
  const hair = /^hair_[fm](\d)$/.exec(sel.hair ?? '')?.[1]
  const color = (sel.hair_color ?? 'hc_natural').replace('hc_', '')
  const keys = [`${g}_body_${skin}`, `${g}_eyes_${eyes}`]
  if (outfit) keys.push(`${g}_outfit${outfit}`)
  if (hair) keys.push(`${g}_hair${hair}_${color}`)
  return keys.filter((k) => RECTS[k])
}

/** view: bust — голова и плечи (шапка, профиль, плитки), full — в полный рост (конструктор). */
export default function Avatar({ selected, className = '', view = 'bust', label = 'Аватар' }: {
  selected: AvatarSelection
  className?: string
  view?: 'bust' | 'full'
  label?: string
}) {
  const win = view === 'bust' ? BUST : { x: 0, y: 0, w: CANVAS.w, h: CANVAS.h }
  return (
    <div
      role="img"
      aria-label={label}
      className={`relative shrink-0 overflow-hidden bg-brand-soft ${className}`}
      style={view === 'full' ? { aspectRatio: `${CANVAS.w} / ${CANVAS.h}` } : undefined}
    >
      {avatarLayers(selected).map((key) => {
        const [x, y, w, h] = RECTS[key]
        return (
          <img
            key={key}
            src={file(key)}
            alt=""
            draggable={false}
            className="absolute max-w-none select-none"
            style={{ left: `${((x - win.x) / win.w) * 100}%`, top: `${((y - win.y) / win.h) * 100}%`, width: `${(w / win.w) * 100}%`, height: `${(h / win.h) * 100}%` }}
          />
        )
      })}
    </div>
  )
}
