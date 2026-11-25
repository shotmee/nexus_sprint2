import type { ReactNode } from 'react'
import { useEffect } from 'react'

import Icon from './Icon'
import { SnezhaPerch, type SnezhaEmotion } from './Snezha'

interface Props {
  title?: ReactNode
  onClose: () => void
  onBack?: () => void
  children: ReactNode
  width?: string
  tone?: 'default' | 'danger'
  /** Снежа над окном: анимация 3,5 с, потом статичный кадр того же размера. Над окном оставлено место на её высоту */
  mascot?: SnezhaEmotion | null
  /** Снежа без появления и сразу статичная — когда она уже выпрыгивала на прошлом шаге этого же окна */
  mascotQuiet?: boolean
}

export default function Modal({ title, onClose, onBack, children, width = 'max-w-[520px]', tone = 'default', mascot, mascotQuiet = false }: Props) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="animate-fade fixed inset-0 z-40 flex items-end justify-center bg-night/40 sm:items-center sm:p-6" onClick={onClose}>
      {/* Со Снежей сверху оставлено место под неё — даже высокое окно не выталкивает её за край экрана.
          Нажатие на это пустое место закрывает окно, как нажатие на фон */}
      <div className={`animate-rise w-full ${width} ${mascot ? 'pt-[130px] sm:pt-[180px]' : ''}`}>
        <div className="relative" onClick={(e) => e.stopPropagation()}>
          {mascot && <SnezhaPerch emotion={mascot} quiet={mascotQuiet} />}
          <div
            role="dialog"
            aria-modal
            className={`relative z-10 w-full overflow-y-auto rounded-t-[32px] bg-surface p-6 sm:rounded-[32px] sm:p-8 ${mascot ? 'max-h-[calc(92dvh-130px)] sm:max-h-[calc(100dvh-48px-180px)]' : 'max-h-[92dvh]'} ${tone === 'danger' ? 'ring-4 ring-risk-high/15' : ''}`}
            style={{ boxShadow: 'var(--shadow-pop)' }}
          >
            <div className="mb-5 flex items-center gap-3">
              {onBack && (
                <button onClick={onBack} className="grid size-9 place-items-center rounded-full bg-page hover:bg-line" aria-label="Назад">
                  <Icon name="back" size={18} />
                </button>
              )}
              <h2 className="flex-1 text-[22px] font-bold leading-tight">{title}</h2>
              <button onClick={onClose} className="grid size-9 place-items-center rounded-full bg-page hover:bg-line" aria-label="Закрыть">
                <Icon name="close" size={18} />
              </button>
            </div>
            {children}
          </div>
        </div>
      </div>
    </div>
  )
}
