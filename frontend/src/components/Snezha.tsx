// Снежа — маскот и помощница «Старта». Один компонент на весь сайт; то же в приложении — mobile/src/components/snezha.tsx.
// Эмоции, файлы и «какое событие → какая эмоция» — content/mascot.json (карта файлов snezhaAssets.ts генерируется
// docs/brand/mascot/build_mascot.py). Новые арты меняют только файлы, код остаётся.
// Правила показа: крупно на timing.show_ms (3,5 с), потом Снежа уменьшается в угол и замирает; кнопки не закрывает;
// одна эмоция за раз. «Уменьшить движение» в системе — всегда статичная картинка.
// Кнопка помощницы и шапка чата — статичная иконка (Mascot в Assistant.tsx), не отсюда.
import { useEffect, useState, type CSSProperties } from 'react'

import { SNEZHA_ASPECT, SNEZHA_EMOTIONS, SNEZHA_EVENTS, SNEZHA_TIMING, type SnezhaEmotion, type SnezhaEvent } from './snezhaAssets'

export type { SnezhaEmotion, SnezhaEvent }

/**
 * full — как в клипе (стоя во весь рост или сидя); bust — по пояс, крупнее, срез снизу надо спрятать за краем;
 * auto — по пояс, если вариант не шире своей высоты (у «радости» и «праздника» руки и шарф разлетаются — там рост целиком)
 */
export type SnezhaCrop = 'full' | 'bust' | 'auto'

/** Эмоция для события продукта — по content/mascot.json */
export const emotionFor = (event: SnezhaEvent): SnezhaEmotion => SNEZHA_EVENTS[event]

/** Сколько играть петлю, чтобы остановиться на её конце (≈ первом кадре — он же статичная картинка) и не дёрнуться */
export function playFor(emotion: SnezhaEmotion, atLeast: number = SNEZHA_TIMING.show_ms) {
  const loop = SNEZHA_EMOTIONS[emotion].ms
  return loop ? Math.ceil(atLeast / loop) * loop : 0
}

/** Какие файлы и пропорции у эмоции в нужном кадрировании */
export function snezhaFrame(emotion: SnezhaEmotion, crop: SnezhaCrop = 'full') {
  const em = SNEZHA_EMOTIONS[emotion]
  const bust = em.bust && (crop === 'bust' || (crop === 'auto' && em.bust.aspect <= 1)) ? em.bust : null
  return bust ? { anim: bust.anim, still: bust.still, aspect: bust.aspect, bust: true } : { anim: em.anim, still: em.still, aspect: SNEZHA_ASPECT[em.crop], bust: false }
}

/**
 * Одна эмоция. Высота — числом (height) или классом (className с h-…); ширина — по пропорциям кадра.
 * playMs — сколько играть анимацию, потом статичный кадр; без него петля идёт, пока Снежа на экране.
 * fade — срез «по пояс» мягко растворяется (когда спрятать его за краем негде).
 */
export function Snezha({ emotion, crop = 'full', height, playMs, still = false, fade = false, className = '', style }: {
  emotion: SnezhaEmotion
  crop?: SnezhaCrop
  height?: number
  playMs?: number
  still?: boolean
  fade?: boolean
  className?: string
  style?: CSSProperties
}) {
  const frame = snezhaFrame(emotion, crop)
  const [stopped, setStopped] = useState(false)
  useEffect(() => {
    setStopped(false)
    if (!playMs) return
    const t = window.setTimeout(() => setStopped(true), playMs)
    return () => window.clearTimeout(t)
  }, [emotion, playMs])

  const showStill = still || stopped || !frame.anim
  const mask = fade && frame.bust ? 'linear-gradient(to bottom, #000 62%, transparent 98%)' : undefined
  return (
    <picture
      className={`block shrink-0 ${className}`}
      style={{
        aspectRatio: String(frame.aspect),
        ...(height !== undefined ? { height, width: Math.round(height * frame.aspect) } : {}),
        ...(mask ? { maskImage: mask, WebkitMaskImage: mask } : {}),
        ...style,
      }}
      aria-hidden
    >
      {!showStill && <source media="(prefers-reduced-motion: reduce)" srcSet={frame.still} />}
      <img src={showStill ? frame.still : frame.anim!} alt="" draggable={false} decoding="async" className="block h-full w-full select-none object-contain" />
    </picture>
  )
}

/**
 * Снежа над окном. По пояс — выглядывает из-за верхнего края (срез спрятан за окном); сидя — сидит на краю.
 * Внутрь окна не заходит — кнопки и текст не закрывает. Через timing.show_ms уменьшается и остаётся на левом углу.
 * Родитель — relative-обёртка окна (Modal), у самого окна z-10.
 */
export function SnezhaPerch({ emotion, startSmall = false }: { emotion: SnezhaEmotion; startSmall?: boolean }) {
  const [small, setSmall] = useState(startSmall)
  useEffect(() => {
    if (startSmall) return setSmall(true)
    setSmall(false)
    const t = window.setTimeout(() => setSmall(true), SNEZHA_TIMING.show_ms)
    return () => window.clearTimeout(t)
  }, [emotion, startSmall])
  const peek = snezhaFrame(emotion, 'bust').bust
  return (
    <div
      className={`snezha-perch pointer-events-none absolute left-6 sm:left-9 ${peek ? 'bottom-[calc(100%-20px)] z-0' : 'bottom-full z-20 -mb-1.5'}`}
      data-small={small}
      aria-hidden
    >
      <Snezha
        key={emotion}
        emotion={emotion}
        crop={peek ? 'bust' : 'full'}
        playMs={startSmall ? 1 : playFor(emotion)}
        className={peek ? 'h-[150px] sm:h-[200px]' : 'h-[120px] sm:h-[160px]'}
      />
    </div>
  )
}

/**
 * Загрузка страницы: Снежа думает, полоса заполняется до 92 % и ждёт, пока страница появится (настоящего процента
 * загрузки у браузера нет). Те же классы — у заставки в index.html, пока грузится код сайта.
 */
export function SnezhaLoader({ text }: { text: string }) {
  return (
    <div className="boot" role="status" aria-live="polite">
      <Snezha emotion={emotionFor('loading')} crop="bust" className="boot-snezha" />
      <span className="boot-bar" aria-hidden><span /></span>
      <span className="boot-text">{text}</span>
    </div>
  )
}

/** Ошибка связи: грустная Снежа и текст */
export function SnezhaError({ text, className = '' }: { text: string; className?: string }) {
  return (
    <div className={`flex items-end gap-3 overflow-hidden rounded-3xl bg-risk-high/10 pl-3 pr-5 pt-2 text-risk-high ${className}`}>
      <Snezha emotion={emotionFor('error')} crop="bust" height={104} playMs={playFor(emotionFor('error'))} />
      <p className="self-center py-3 text-[15px] font-semibold leading-snug">{text}</p>
    </div>
  )
}

/** Пустой экран: сидящая Снежа (статично) и подпись */
export function SnezhaEmpty({ text, className = '' }: { text: string; className?: string }) {
  return (
    <div className={`flex flex-col items-center gap-2 py-4 text-center text-muted ${className}`}>
      <Snezha emotion={emotionFor('empty')} height={116} still />
      <span className="text-[15px]">{text}</span>
    </div>
  )
}
