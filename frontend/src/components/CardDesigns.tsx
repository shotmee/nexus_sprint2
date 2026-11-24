import clouds from '../assets/cards/clouds.webp'
import friends from '../assets/cards/friends.webp'
import neon from '../assets/cards/neon.webp'
import pixel from '../assets/cards/pixel.webp'
import ink from '../assets/cards/ink.webp'
import ribbons from '../assets/cards/ribbons.webp'
import miami from '../assets/cards/miami.webp'
import paw from '../assets/cards/paw.webp'
import violet from '../assets/cards/violet.webp'
import night from '../assets/cards/night.webp'
import snow from '../assets/cards/snow.webp'
import space from '../assets/cards/space.webp'
import Modal from './Modal'

// Дизайны карты «Старт» с маскотом — снежным барсом (концепты команды). Без логотипов банка и платёжной системы.
// image — лицевая сторона карты; hero — фон герой-зоны в тон карте, на нём читается белый текст.
// Те же дизайны в приложении — mobile/src/components/card-designs.ts.
export interface CardDesign {
  id: string
  title: string
  image: string
  hero: string
}

export const CARD_DESIGNS: CardDesign[] = [
  { id: 'clouds', title: 'Облака', image: clouds, hero: 'linear-gradient(170deg, #1b25b5 0%, #3446ff 50%, #6a9cff 100%)' },
  { id: 'friends', title: 'Барсы', image: friends, hero: 'linear-gradient(170deg, #11177f 0%, #1b25b5 45%, #2b3cff 100%)' },
  { id: 'pixel', title: 'Пиксели', image: pixel, hero: 'linear-gradient(170deg, #0d0f17 0%, #1d2030 55%, #1b25b5 125%)' },
  { id: 'neon', title: 'Неон', image: neon, hero: 'linear-gradient(170deg, #2a0a78 0%, #6a1fd0 55%, #c13cf0 115%)' },
  { id: 'ink', title: 'Тушь', image: ink, hero: 'linear-gradient(170deg, #17171c 0%, #34343f 55%, #9b2335 130%)' },
  { id: 'ribbons', title: 'Ленты', image: ribbons, hero: 'linear-gradient(170deg, #6e2148 0%, #b03e72 55%, #e57fa9 115%)' },
  { id: 'miami', title: 'Майами', image: miami, hero: 'linear-gradient(170deg, #6a1b9a 0%, #d63e6e 55%, #ff9f43 120%)' },
  { id: 'paw', title: 'Привет', image: paw, hero: 'linear-gradient(170deg, #141a33 0%, #283366 55%, #4b5cc0 115%)' },
  { id: 'violet', title: 'Фиолет', image: violet, hero: 'linear-gradient(170deg, #1f1663 0%, #3a2eb0 55%, #7a4ee0 115%)' },
  { id: 'night', title: 'Ночной город', image: night, hero: 'linear-gradient(170deg, #100b30 0%, #281d66 55%, #6a3fb5 120%)' },
  { id: 'snow', title: 'Снежинки', image: snow, hero: 'linear-gradient(170deg, #1b25b5 0%, #3a52e0 55%, #7a5ee0 115%)' },
  { id: 'space', title: 'Космос', image: space, hero: 'linear-gradient(170deg, #050507 0%, #16131f 55%, #4a2a5e 125%)' },
]

export const findCardDesign = (id: string | null): CardDesign | null => CARD_DESIGNS.find((d) => d.id === id) ?? null

// Выбор хранится только в браузере, у каждого героя свой: это настройка вида, на сервер не уходит
const key = (personaId: string) => `start-card-design:${personaId}`

export function loadCardDesign(personaId: string): string | null {
  try {
    // Раньше здесь хранился CSS-градиент: такие значения больше не дизайн — считаем, что выбрана обычная карта
    return findCardDesign(localStorage.getItem(key(personaId)))?.id ?? null
  } catch {
    return null
  }
}

export function saveCardDesign(personaId: string, design: string | null) {
  try {
    if (design) localStorage.setItem(key(personaId), design)
    else localStorage.removeItem(key(personaId))
  } catch {
    // без хранилища (приватный режим) — выбор живёт до перезагрузки
  }
}

export function CardDesignModal({ base, current, onPick, onClose }: { base: string; current: string | null; onPick: (design: string | null) => void; onClose: () => void }) {
  const tile = 'block aspect-[1.586] w-full rounded-2xl object-cover outline outline-1 -outline-offset-1 outline-black/10 transition-[translate] duration-150 ease-out group-hover:-translate-y-0.5'
  const ring = (on: boolean) => (on ? 'ring-4 ring-brand ring-offset-2 ring-offset-surface' : '')
  return (
    <Modal title="Дизайн карты" onClose={onClose} width="max-w-[640px]">
      <div className="grid grid-cols-2 gap-4">
        <button onClick={() => onPick(null)} aria-pressed={current === null} className="group text-left">
          <span className={`${tile} ${ring(current === null)}`} style={{ background: base, boxShadow: 'var(--shadow-card)' }} />
          <span className="mt-2 block text-sm font-semibold">Обычная</span>
        </button>
        {CARD_DESIGNS.map((d) => (
          <button key={d.id} onClick={() => onPick(d.id)} aria-pressed={current === d.id} className="group text-left">
            <img src={d.image} alt="" className={`${tile} ${ring(current === d.id)}`} style={{ boxShadow: 'var(--shadow-card)' }} />
            <span className="mt-2 block text-sm font-semibold">{d.title}</span>
          </button>
        ))}
      </div>
    </Modal>
  )
}
