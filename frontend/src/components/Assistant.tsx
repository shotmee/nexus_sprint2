import { useEffect, useRef, useState, type CSSProperties } from 'react'

import { api } from '../api/client'
import snezhaIcon from '../assets/snezha-icon.webp'
import Icon from './Icon'

export interface Nudge {
  id: number
  text: string
  suggestions?: string[]
}

interface Message {
  role: 'bot' | 'user'
  text: string
}

const START_SUGGESTIONS = ['Что такое дроп?', 'Как устроен алгоритм?', 'Мне пришли чужие деньги', 'Что сейчас видит банк?']

// Снежа — иконка помощницы: голова снежного барса в шарфе (mascot/icon_snezha), статичная — в чате без анимации
// (решение 24.11). Тревога — красное кольцо вокруг. Анимированная Снежа с эмоциями — components/Snezha.tsx
export function Mascot({ size = 44, mood = 'calm' }: { size?: number; mood?: 'calm' | 'alert' }) {
  return (
    <span className="relative inline-block shrink-0" style={{ width: size, height: size }} aria-hidden>
      <img src={snezhaIcon} alt="" draggable={false} className="size-full rounded-full object-cover" />
      <span className={`pointer-events-none absolute inset-0 rounded-full ring-2 ring-inset ${mood === 'alert' ? 'ring-risk-high' : 'ring-line'}`} />
    </span>
  )
}

export interface Ask {
  id: number
  text: string
}

export default function Assistant({ personaId, personaName, nudge, ask, onAction, shifted = false }: {
  ask?: Ask | null
  shifted?: boolean
  personaId: string
  personaName: string
  nudge: Nudge | null
  onAction: (action: string) => void
}) {
  const [open, setOpen] = useState(false)
  // Низ видимой области: во встроенных браузерах (Telegram) панель браузера при прокрутке закрывает низ экрана —
  // кнопка Снежи уходила под неё наполовину. Поднимаем кнопку на высоту перекрытого куска
  const [vvBottom, setVvBottom] = useState(0)
  useEffect(() => {
    const vv = window.visualViewport
    if (!vv) return
    const update = () => setVvBottom(Math.max(0, Math.round(window.innerHeight - vv.height - vv.offsetTop)))
    update()
    vv.addEventListener('resize', update)
    vv.addEventListener('scroll', update)
    return () => {
      vv.removeEventListener('resize', update)
      vv.removeEventListener('scroll', update)
    }
  }, [])
  const [messages, setMessages] = useState<Message[]>([
    { role: 'bot', text: `Здравствуйте, ${personaName}! Я Снежа, помощница раздела «Старт». Подскажу, если с деньгами происходит что-то странное, и отвечу на вопросы.` },
  ])
  const [suggestions, setSuggestions] = useState(START_SUGGESTIONS)
  const [input, setInput] = useState('')
  const [typing, setTyping] = useState(false)
  const [alert, setAlert] = useState(false)
  const [peek, setPeek] = useState<string | null>(null)
  const listRef = useRef<HTMLDivElement>(null)

  // Ассистент сам пишет в ключевые моменты: странное зачисление, перехват, итог сценария
  useEffect(() => {
    if (!nudge) return
    setMessages((m) => [...m, { role: 'bot', text: nudge.text }])
    if (nudge.suggestions) setSuggestions(nudge.suggestions)
    setAlert(true)
    if (!open) setPeek(nudge.text)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [nudge?.id])

  // Вопрос «Спросить Снежу» из окна сценария: открываем чат и сразу задаём его
  useEffect(() => {
    if (!ask) return
    setOpen(true)
    setPeek(null)
    setAlert(false)
    send(ask.text)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ask?.id])

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: 'smooth' })
  }, [messages, typing, open])

  const send = async (text: string) => {
    if (!text.trim()) return
    if (text === 'Открыть «Безопасный выход»') return onAction('open_sos')
    if (text === 'Открыть проверку') return onAction('open_shield')
    // Сервер использует последние 6 реплик — больше не отправляем (минимизация данных, лимит 20 на сервере)
    const history = messages.slice(-6).map((m) => ({ role: m.role, text: m.text }))
    setMessages((m) => [...m, { role: 'user', text }])
    setInput('')
    setTyping(true)
    try {
      const r = await api.assistant(personaId, text, history)
      setMessages((m) => [...m, { role: 'bot', text: r.reply }])
      setSuggestions(r.action === 'open_sos' ? ['Открыть «Безопасный выход»', ...r.suggestions.filter((s) => !s.startsWith('Открыть'))] : r.suggestions)
    } catch {
      setMessages((m) => [...m, { role: 'bot', text: 'Не получилось ответить — проверьте соединение с сервером.' }])
    } finally {
      setTyping(false)
    }
  }

  const toggle = () => {
    setOpen(!open)
    setPeek(null)
    setAlert(false)
  }

  return (
    <div
      className={`fixed bottom-[calc(1.25rem+var(--vv-bottom,0px))] right-5 z-30 flex flex-col items-end gap-3 sm:bottom-[calc(1.75rem+var(--vv-bottom,0px))] ${shifted ? 'sm:right-[448px]' : 'sm:right-7'}`}
      style={{ '--vv-bottom': `${vvBottom}px` } as CSSProperties}
    >
      {open && (
        // На телефоне чат — на весь экран; с планшета и шире — всплывающая панель над кнопкой
        <div
          className="animate-rise fixed inset-0 z-50 flex h-dvh w-full flex-col overflow-hidden bg-surface sm:static sm:z-auto sm:h-[min(620px,calc(100dvh-120px-var(--vv-bottom,0px)))] sm:w-[min(400px,calc(100vw-32px))] sm:rounded-[28px]"
          style={{ boxShadow: 'var(--shadow-pop)' }}
          role="dialog"
          aria-label="Чат со Снежей"
        >
          <div className="flex items-center gap-3 border-b border-line px-5 py-4">
            <Mascot size={40} />
            <div className="flex-1">
              <div className="font-bold">Снежа</div>
              <div className="text-xs text-muted">ИИ-помощница · отвечает сразу</div>
            </div>
            <button onClick={toggle} className="grid size-9 place-items-center rounded-full bg-page hover:bg-line" aria-label="Свернуть">
              <Icon name="close" size={18} />
            </button>
          </div>

          <div ref={listRef} className="flex-1 space-y-3 overflow-y-auto bg-page/60 p-4">
            {messages.map((m, i) => (
              <div key={i} className={`animate-rise flex ${m.role === 'user' ? 'justify-end' : ''}`}>
                <div
                  className={`max-w-[85%] whitespace-pre-line rounded-[20px] px-4 py-2.5 text-[14.5px] leading-relaxed ${
                    m.role === 'user' ? 'rounded-br-md bg-brand text-white' : 'rounded-bl-md bg-surface'
                  }`}
                  style={m.role === 'bot' ? { boxShadow: 'var(--shadow-card)' } : undefined}
                >
                  {m.text}
                </div>
              </div>
            ))}
            {typing && (
              <div className="flex gap-1 rounded-[20px] bg-surface px-4 py-3" style={{ width: 64, boxShadow: 'var(--shadow-card)' }}>
                {[0, 1, 2].map((k) => (
                  <span key={k} className="size-2 animate-bounce rounded-full bg-muted/50" style={{ animationDelay: `${k * 120}ms` }} />
                ))}
              </div>
            )}
          </div>

          <div className="border-t border-line p-3">
            <div className="mb-2 flex gap-2 overflow-x-auto pb-1">
              {suggestions.map((s) => (
                <button key={s} onClick={() => send(s)} className="chip shrink-0 border border-brand/25 bg-brand-soft text-[13px] text-brand hover:bg-brand hover:text-white">
                  {s}
                </button>
              ))}
            </div>
            <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); send(input) }}>
              <input className="field py-2.5" placeholder="Задайте вопрос" maxLength={1000} value={input} onChange={(e) => setInput(e.target.value)} />
              <button className="grid size-11 shrink-0 place-items-center rounded-2xl bg-brand text-white disabled:opacity-50" disabled={!input.trim()} aria-label="Отправить">
                <Icon name="send" size={19} />
              </button>
            </form>
          </div>
        </div>
      )}

      {peek && !open && (
        <button onClick={toggle} className="animate-rise max-w-[300px] rounded-[20px] rounded-br-md bg-surface p-4 text-left text-[14px] leading-snug" style={{ boxShadow: 'var(--shadow-pop)' }}>
          <div className="mb-1 flex items-center gap-2 text-xs font-bold text-brand"><Mascot size={26} /> Снежа</div>
          {peek.length > 150 ? peek.slice(0, 150) + '…' : peek}
        </button>
      )}

      <button data-tour="bit" onClick={toggle} className={`relative transition hover:scale-105 ${open ? 'hidden sm:block' : ''}`} aria-label="Открыть чат со Снежей">
        <span className="block rounded-[22px] bg-surface p-1.5" style={{ boxShadow: 'var(--shadow-pop)' }}>
          <Mascot size={52} mood={alert ? 'alert' : 'calm'} />
        </span>
        {alert && <span className="absolute -right-0.5 -top-0.5 size-4 animate-ping rounded-full bg-coral" />}
      </button>
    </div>
  )
}
