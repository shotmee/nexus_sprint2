import { useCallback, useEffect, useLayoutEffect, useState } from 'react'

import Icon from './Icon'
import { emotionFor, playFor, Snezha } from './Snezha'

// Тур по ЛК: окошки подсвечивают, что и где. Элементы находятся по атрибуту data-tour.
export interface TourStep {
  target: string // значение data-tour
  title: string
  text: string
}

export const TOUR_STEPS: TourStep[] = [
  { target: 'balance', title: 'Ваш счёт', text: 'Здесь баланс карты «Старт» и четыре главных действия под ним.' },
  { target: 'design', title: 'Дизайн карты', text: 'Нажмите и выберите дизайн карты со Снежей: карта и верхняя зона поменяют вид.' },
  { target: 'actions', title: 'Главные действия', text: 'Пополнить, перевести или оплатить. Если деньги приходят от незнакомца, «Старт» остановит перевод и объяснит почему.' },
  { target: 'sos', title: 'Я влип — что делать?', text: 'Если вам уже пришли чужие деньги или угрожают, откройте «Безопасный выход»: план по шагам и черновик обращения в банк.' },
  { target: 'stories', title: 'Истории', text: 'Короткие уроки про деньги и мошенников. За каждую даются очки, а за очки открываются предметы для аватара.' },
  { target: 'goal', title: 'Копилка', text: 'Поставьте цель и откладывайте на неё. Здесь видно, сколько осталось до цели.' },
  { target: 'spending', title: 'Операции', text: 'На что уходят деньги за месяц и последние операции.' },
  { target: 'bank', title: 'Что видит банк', text: 'Так банк оценивает риск операций. Эта карточка для демонстрации: показывает, как работает защита.' },
  { target: 'level', title: 'Уровень и аватар', text: 'За пройденные истории растёт уровень и открываются новые скины для аватара. Нажмите сюда: профиль и конструктор аватара там.' },
  { target: 'bit', title: 'Снежа — помощница', text: 'Спросите Снежу, если что-то непонятно или вам пришло странное сообщение. Повторить этот тур можно кнопкой «?» слева вверху.' },
]

const key = (personaId: string) => `start-tour-seen:${personaId}`

export function tourSeen(personaId: string): boolean {
  try {
    return localStorage.getItem(key(personaId)) === '1'
  } catch {
    return true // без хранилища не навязываем тур при каждой загрузке
  }
}

export function markTourSeen(personaId: string) {
  try {
    localStorage.setItem(key(personaId), '1')
  } catch {
    // приватный режим — тур просто покажется снова
  }
}

interface Rect {
  top: number
  left: number
  width: number
  height: number
}

const PAD = 8

export default function Tour({ steps = TOUR_STEPS, onClose }: { steps?: TourStep[]; onClose: () => void }) {
  const [i, setI] = useState(0)
  const [rect, setRect] = useState<Rect | null>(null)
  // оставляем только шаги, чьи элементы есть на странице (у героя может не быть, например, копилки)
  const [list] = useState(() => steps.filter((s) => document.querySelector(`[data-tour="${s.target}"]`)))
  const step = list[i]

  const measure = useCallback(() => {
    const el = step && document.querySelector<HTMLElement>(`[data-tour="${step.target}"]`)
    if (!el) return setRect(null)
    const r = el.getBoundingClientRect()
    setRect({ top: r.top, left: r.left, width: r.width, height: r.height })
  }, [step])

  useLayoutEffect(() => {
    const el = step && document.querySelector<HTMLElement>(`[data-tour="${step.target}"]`)
    // шапка прилипает к верху — оставляем под неё запас
    el?.scrollIntoView({ block: 'center', behavior: 'instant' as ScrollBehavior })
    measure()
  }, [step, measure])

  useEffect(() => {
    window.addEventListener('resize', measure)
    window.addEventListener('scroll', measure, { passive: true })
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
      if (e.key === 'ArrowRight') setI((v) => Math.min(list.length - 1, v + 1))
      if (e.key === 'ArrowLeft') setI((v) => Math.max(0, v - 1))
    }
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('resize', measure)
      window.removeEventListener('scroll', measure)
      window.removeEventListener('keydown', onKey)
    }
  }, [measure, onClose, list.length])

  if (!step || !rect) return null
  const last = i === list.length - 1
  const below = rect.top + rect.height + PAD + 230 < window.innerHeight
  const popW = Math.min(420, window.innerWidth - 24)
  // Тур ведёт Снежа: первый шаг — машет, в середине — подмигивает, последний — радуется
  const mood = emotionFor(i === 0 ? 'tour_start' : last ? 'tour_end' : 'tour_step')
  const left = Math.max(12, Math.min(rect.left + rect.width / 2 - popW / 2, window.innerWidth - popW - 12))
  const top = below ? rect.top + rect.height + PAD + 12 : Math.max(12, rect.top - PAD - 12 - 210)

  return (
    <div className="fixed inset-0 z-[70]" role="dialog" aria-modal aria-label="Как устроен кабинет">
      {/* подсветка: вырез в затемнении */}
      <div
        className="pointer-events-none absolute rounded-[22px] transition-all duration-300"
        style={{
          top: rect.top - PAD,
          left: rect.left - PAD,
          width: rect.width + PAD * 2,
          height: rect.height + PAD * 2,
          boxShadow: '0 0 0 9999px rgb(14 15 20 / 0.62), 0 0 0 3px rgb(255 255 255 / 0.9)',
        }}
      />
      <div className="absolute inset-0" onClick={onClose} />
      <div className="animate-fade absolute flex gap-3 overflow-hidden rounded-3xl bg-surface p-5 pl-3 text-ink" style={{ top, left, width: popW, boxShadow: 'var(--shadow-pop)' }}>
        {/* Снежа по пояс слева, срез — по нижнему краю карточки */}
        <Snezha key={i} emotion={mood} crop="auto" height={150} playMs={playFor(mood)} className="-mb-5 shrink-0 self-end" />
        <div className="min-w-0 flex-1">
        <div className="flex items-start gap-3">
          <h3 className="flex-1 text-[17px] font-bold leading-tight">{step.title}</h3>
          <button onClick={onClose} className="grid size-7 shrink-0 place-items-center rounded-full bg-page text-muted hover:bg-line" aria-label="Закрыть тур">
            <Icon name="close" size={14} />
          </button>
        </div>
        <p className="mt-2 text-[14px] leading-snug text-muted">{step.text}</p>
        <div className="mt-4 flex items-center gap-2">
          <span className="text-xs text-muted">{i + 1} из {list.length}</span>
          <span className="flex-1" />
          {i > 0 && (
            <button onClick={() => setI(i - 1)} className="btn-ghost px-3 py-2 text-sm">Назад</button>
          )}
          <button onClick={() => (last ? onClose() : setI(i + 1))} className="btn-primary px-4 py-2 text-sm">
            {last ? 'Готово' : 'Дальше'}
          </button>
        </div>
        </div>
      </div>
    </div>
  )
}
