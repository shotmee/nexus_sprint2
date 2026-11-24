// Снежа — маскот и помощница «Старта». Один компонент на весь сайт; то же в приложении — mobile/src/components/snezha.tsx.
// Эмоции, файлы и «какое событие → какая эмоция» — content/mascot.json (карта файлов snezhaAssets.ts генерируется
// docs/brand/mascot/build_mascot.py). Новые арты меняют только файлы, код остаётся.
// Правила показа: крупно на timing.show_ms (3,5 с), потом Снежа уменьшается в угол и замирает; кнопки не закрывает;
// одна эмоция за раз. «Уменьшить движение» в системе — всегда статичная картинка.
import { useEffect, useState, type CSSProperties } from 'react'

import {
  SNEZHA_ASPECT,
  SNEZHA_EMOTIONS,
  SNEZHA_EVENTS,
  SNEZHA_STILL_BELOW,
  SNEZHA_TIMING,
  type SnezhaEmotion,
  type SnezhaEvent,
} from './snezhaAssets'

export type { SnezhaEmotion, SnezhaEvent }

/** Эмоция для события продукта — по content/mascot.json */
export const emotionFor = (event: SnezhaEvent): SnezhaEmotion => SNEZHA_EVENTS[event]

/** Сколько играть петлю, чтобы остановиться на её конце (≈ первом кадре — он же статичная картинка) и не дёрнуться */
export function playFor(emotion: SnezhaEmotion, atLeast: number = SNEZHA_TIMING.show_ms) {
  const loop = SNEZHA_EMOTIONS[emotion].ms
  return loop ? Math.ceil(atLeast / loop) * loop : 0
}

/**
 * Одна эмоция. Высота — числом (height) или классом (className с h-…); ширина — по пропорциям холста эмоции.
 * playMs — сколько играть анимацию, потом статичный кадр; без него петля идёт, пока Снежа на экране.
 */
export function Snezha({ emotion, height, playMs, still = false, className = '', style }: {
  emotion: SnezhaEmotion
  height?: number
  playMs?: number
  still?: boolean
  className?: string
  style?: CSSProperties
}) {
  const em = SNEZHA_EMOTIONS[emotion]
  const [stopped, setStopped] = useState(false)
  useEffect(() => {
    setStopped(false)
    if (!playMs) return
    const t = window.setTimeout(() => setStopped(true), playMs)
    return () => window.clearTimeout(t)
  }, [emotion, playMs])

  const showStill = still || stopped || !em.anim || (height !== undefined && height < SNEZHA_STILL_BELOW)
  const aspect = SNEZHA_ASPECT[em.crop]
  return (
    <picture
      className={`block shrink-0 ${className}`}
      style={{ aspectRatio: String(aspect), ...(height !== undefined ? { height, width: Math.round(height * aspect) } : {}), ...style }}
      aria-hidden
    >
      {!showStill && <source media="(prefers-reduced-motion: reduce)" srcSet={em.still} />}
      <img
        src={showStill ? em.still : em.anim!}
        alt=""
        draggable={false}
        decoding="async"
        className="block h-full w-full select-none object-contain"
      />
    </picture>
  )
}

/**
 * Снежа над окном: выпрыгивает над верхним краем (внутрь окна не заходит — кнопки и текст не закрывает),
 * через timing.show_ms уменьшается и остаётся сидеть на левом углу окна, анимация замирает.
 * Родитель — relative-обёртка окна (Modal). Новая эмоция — новый показ.
 */
export function SnezhaPerch({ emotion, startSmall = false, className = '' }: { emotion: SnezhaEmotion; startSmall?: boolean; className?: string }) {
  const [small, setSmall] = useState(startSmall)
  useEffect(() => {
    if (startSmall) return setSmall(true)
    setSmall(false)
    const t = window.setTimeout(() => setSmall(true), SNEZHA_TIMING.show_ms)
    return () => window.clearTimeout(t)
  }, [emotion, startSmall])
  return (
    <div
      className={`snezha-perch pointer-events-none absolute bottom-full left-8 z-10 -mb-1.5 sm:left-10 ${className}`}
      data-small={small}
      aria-hidden
    >
      <Snezha key={emotion} emotion={emotion} playMs={startSmall ? 1 : playFor(emotion)} className="h-[104px] sm:h-[150px]" />
    </div>
  )
}

/** Голова Снежи в круге — кнопка помощницы, шапка чата, уведомления. alert — красное кольцо (тревога) */
export function SnezhaHead({ size = 44, alert = false }: { size?: number; alert?: boolean }) {
  return (
    <span
      className="relative inline-block shrink-0 overflow-hidden rounded-full"
      style={{ width: size, height: size, background: 'radial-gradient(circle at 50% 30%, #f3f6ff 0%, #d4defe 70%, #bccbff 100%)' }}
      aria-hidden
    >
      <Snezha emotion={emotionFor('assistant')} height={size} className="absolute inset-0" />
      <span className={`pointer-events-none absolute inset-0 rounded-full ring-2 ring-inset ${alert ? 'ring-risk-high' : 'ring-line'}`} />
    </span>
  )
}

/** Пустой экран: сидящая Снежа (статично) и подпись */
export function SnezhaEmpty({ text, className = '' }: { text: string; className?: string }) {
  return (
    <div className={`flex flex-col items-center gap-2 py-4 text-center text-muted ${className}`}>
      <Snezha emotion={emotionFor('empty')} height={84} still />
      <span className="text-[15px]">{text}</span>
    </div>
  )
}
