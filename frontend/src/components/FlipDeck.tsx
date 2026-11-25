import { useEffect, useRef, useState, type ReactNode } from 'react'

export interface Slide {
  id: string
  label: string // для скринридера и точек навигации
  node: ReactNode
}

const clamp = (x: number, a: number, b: number) => Math.min(b, Math.max(a, x))

// Прокрутить страницу к экрану колоды (для кнопок шапки и CTA)
export function goToSlide(id: string) {
  const deck = document.getElementById('deck')
  const ids = deck?.dataset.slides?.split(',') ?? []
  const i = ids.indexOf(id)
  if (!deck) return
  if (i < 0) {
    // Экрана уже нет в колоде (она защёлкнулась на lockAt) — просто наверх
    window.scrollTo({ top: 0, behavior: 'smooth' })
    return
  }
  const total = deck.offsetHeight - window.innerHeight
  window.scrollTo({ top: deck.offsetTop + (total * i) / Math.max(1, ids.length - 1), behavior: 'smooth' })
}

// Вся страница — колода экранов. Пользователь прокручивает вниз, а экраны переворачиваются справа налево
// вокруг левого края, как страницы. Высота секции = N экранов, внутри — «липкий» экран.
// lockAt — экран, дальше которого назад не листают: когда он открылся полностью, колода зовёт onLock, и родитель
// оставляет в ней только экраны с lockAt до конца. Иначе на телефоне любое движение пальцем назад начинает
// переворачивать экраны обратно, и предыдущий виден наполовину.
export default function FlipDeck({ slides, lockAt, onLock }: { slides: Slide[]; lockAt?: string; onLock?: () => void }) {
  const ref = useRef<HTMLElement>(null)
  const n = slides.length
  const [progress, setProgress] = useState(0) // 0 … n-1
  const reduced = useRef(window.matchMedia('(prefers-reduced-motion: reduce)').matches)
  const lockIndex = lockAt ? slides.findIndex((s) => s.id === lockAt) : -1
  const onLockRef = useRef(onLock)
  onLockRef.current = onLock

  useEffect(() => {
    let frame = 0
    let locked = false
    const update = () => {
      frame = 0
      const el = ref.current
      if (!el) return
      const total = el.offsetHeight - window.innerHeight
      const passed = clamp(-el.getBoundingClientRect().top, 0, total)
      const p = total > 0 ? (passed / total) * (n - 1) : 0
      setProgress(p)
      // Экран lockAt открыт полностью, когда предыдущий перевернулся до конца (см. turn ниже: пауза 0,12 шага)
      if (lockIndex > 0 && !locked && p >= lockIndex - 0.12) {
        locked = true
        onLockRef.current?.()
      }
    }
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(update)
    }
    update()
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll)
    return () => {
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
      cancelAnimationFrame(frame)
    }
  }, [n, lockIndex])

  const current = clamp(Math.round(progress), 0, n - 1)
  // Видны только два экрана: тот, что сейчас лежит сверху (или переворачивается), и тот, что под ним. Остальные скрыты,
  // и отдельный слой GPU (will-change) есть только у верхнего. Иначе на телефоне каждый из ~10 экранов — слой во весь
  // экран, Chrome не хватает памяти на тайлы, и при загрузке и прокрутке экран мигает чёрными полосами
  const top = clamp(Math.floor(progress), 0, n - 1)

  return (
    // Один экран (колода защёлкнулась на lockAt) — высота видимой области (dvh): на телефоне 100vh выше экрана
    // из-за панели браузера, и страница ездила вверх-вниз
    <section ref={ref} id="deck" data-slides={slides.map((s) => s.id).join(',')} style={{ height: n === 1 ? '100dvh' : `${n * 100}vh` }}>
      <div className={`deck-stage sticky top-0 overflow-hidden ${n === 1 ? 'h-dvh' : 'h-screen'}`}>
        {slides.map((slide, i) => {
          // 0 — экран лежит, 1 — перевёрнут; в начале и конце каждого шага — пауза, чтобы экран можно было рассмотреть
          const turn = clamp((clamp(progress - i, 0, 1) - 0.12) / 0.76, 0, 1)
          const hidden = turn >= 1 || i < top || i > top + 1
          const visibility = hidden ? ('hidden' as const) : undefined
          const style = reduced.current
            ? { opacity: 1 - turn, visibility }
            : { transform: turn ? `rotateY(${-turn * 180}deg)` : undefined, willChange: i === top && !hidden ? 'transform' : undefined, visibility }
          return (
            <div key={slide.id} className="deck-screen" style={{ zIndex: n - i, ...style }} aria-hidden={i !== current} aria-label={slide.label}>
              <div className="deck-content">{slide.node}</div>
              {turn > 0 && !hidden && <div className="deck-shade" style={{ opacity: Math.sin(turn * Math.PI) * 0.3 }} />}
            </div>
          )
        })}
        {n > 1 && (
          <nav className="deck-dots" aria-label="Экраны">
            {slides.map((s, i) => (
              <button key={s.id} onClick={() => goToSlide(s.id)} className={i === current ? 'is-on' : ''} aria-label={s.label} aria-current={i === current} />
            ))}
          </nav>
        )}
      </div>
    </section>
  )
}
