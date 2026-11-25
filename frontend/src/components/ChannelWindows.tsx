import { useEffect, useState } from 'react'

import { api } from '../api/client'
import type { Goal, GoalProducts, ScenarioPopup } from '../api/types'
import { rub } from '../lib'
import Icon from './Icon'
import Modal from './Modal'
import { emotionFor, type SnezhaEmotion } from './Snezha'

// Окна каналов роста «Старта»: скоро 14, мост из «Детского банка», витрина «Пушкинской карты», цель.

function Title({ icon, children }: { icon: string; children: React.ReactNode }) {
  return (
    <span className="flex items-center gap-3">
      <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-brand text-white">
        <Icon name={icon} size={21} />
      </span>
      {children}
    </span>
  )
}

/** Ожидаемый доход по простой ставке: для вклада на срок — за срок, для свободной копилки — за год */
export function goalIncome(goal: Goal): { amount: number; label: string } {
  const months = goal.kind === 'term' ? goal.term_months ?? 12 : 12
  return { amount: (goal.saved * goal.rate * months) / 1200, label: goal.kind === 'term' ? `за ${months} мес` : 'за год' }
}

const fmtRate = (x: number) => `${String(x).replace('.', ',')}%`

function GoalRow({ goal }: { goal: Goal }) {
  const pct = Math.min(100, Math.round((goal.saved / goal.target) * 100))
  const inc = goalIncome(goal)
  return (
    <div className="rounded-2xl bg-page p-3.5">
      <div className="flex justify-between text-[15px]">
        <span className="font-semibold">{goal.title}</span>
        <span className="text-muted">{rub(goal.saved)} / {rub(goal.target)}</span>
      </div>
      <div className="mt-2 h-2 overflow-hidden rounded-full bg-surface">
        <div className="h-full rounded-full bg-sky transition-all duration-700" style={{ width: `${pct}%` }} />
      </div>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-x-3 text-[13px] text-muted">
        <span>
          {goal.kind === 'term' ? `Вклад на ${goal.term_months} мес.` : 'Свободная копилка'} · {fmtRate(goal.rate)} годовых{goal.parent_confirm ? ' · снятие с подтверждением родителя' : ''}
        </span>
        {goal.saved > 0 && <span className="font-semibold text-ok">+{rub(inc.amount)} {inc.label}</span>}
      </div>
    </div>
  )
}

export function BirthdayWindow({ popup, onClose }: { popup: ScenarioPopup; onClose: () => void }) {
  return (
    <Modal onClose={onClose} mascot={emotionFor('birthday')} title={<Title icon="star">{popup.title ?? 'Скоро 14!'}</Title>}>
      <p className="text-[16px] leading-relaxed text-ink/80">{popup.text}</p>
      <ul className="mt-4 space-y-2 text-[15px]">
        {['Своя карта по паспорту — без новой заявки', 'Цели, копилка и опыт переносятся', 'Родитель подтвердит переход в своём приложении'].map((x) => (
          <li key={x} className="flex gap-2.5 rounded-2xl bg-page p-3">
            <Icon name="check" size={18} className="mt-px shrink-0 text-brand" />
            {x}
          </li>
        ))}
      </ul>
      <div className="mt-6 grid gap-2">
        <button className="btn-primary" onClick={onClose}>Понятно, жду!</button>
      </div>
    </Modal>
  )
}

export function BridgeWindow({ popup, goals, xp, onMigrate, onClose }: {
  popup: ScenarioPopup
  goals: Goal[]
  xp: number
  onMigrate: () => Promise<void>
  onClose: () => void
}) {
  const [stage, setStage] = useState<'offer' | 'waiting' | 'error'>('offer')

  const ask = async () => {
    setStage('waiting')
    // В демо родитель «подтверждает» сам через секунду; в ВТБ — запрос в его ВТБ Онлайн
    await new Promise((r) => window.setTimeout(r, 1300))
    try {
      await onMigrate()
    } catch {
      setStage('error')
    }
  }

  return (
    <Modal onClose={onClose} mascot={emotionFor('bridge')} title={<Title icon="spark">{popup.title ?? 'Переход в «Старт»'}</Title>}>
      <p className="text-[16px] leading-relaxed text-ink/80">{popup.text}</p>
      <div className="mt-4 text-sm font-bold uppercase tracking-wide text-muted">Переносим в «Старт»</div>
      <div className="mt-2 space-y-2">
        {goals.map((g) => <GoalRow key={g.id} goal={g} />)}
        <div className="flex items-center gap-2.5 rounded-2xl bg-page p-3.5 text-[15px]">
          <Icon name="star" size={18} className="text-brand" /> <b>{xp} XP</b> <span className="text-muted">и пройденные истории</span>
        </div>
      </div>
      {stage === 'waiting' && (
        <div className="animate-fade mt-4 flex items-center gap-2.5 rounded-2xl bg-brand-soft p-3 text-[14px] font-medium text-brand">
          <span className="size-2 animate-ping rounded-full bg-brand" /> Ждём подтверждения в приложении мамы…
        </div>
      )}
      {stage === 'error' && <p className="mt-4 text-sm text-risk-high">Не получилось перейти — попробуйте ещё раз.</p>}
      <div className="mt-6 grid gap-2">
        <button className="btn-primary" disabled={stage === 'waiting'} onClick={ask}>
          <Icon name="users" size={18} /> Попросить маму подтвердить
        </button>
        <button className="btn-ghost" onClick={onClose}>Позже</button>
      </div>
      <p className="mt-3 text-xs text-muted">С 1 августа 2025 года счёт подростку 14–17 открывается только с согласия родителя.</p>
    </Modal>
  )
}

export function PushkinWindow({ popup, onActivate, onClose }: {
  popup: ScenarioPopup
  onActivate: () => Promise<void>
  onClose: () => void
}) {
  const [offers, setOffers] = useState<string[]>([])
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    api.pushkinOffers().then(setOffers).catch(() => setOffers([]))
  }, [])

  return (
    <Modal onClose={onClose} mascot={emotionFor('pushkin')} title={<Title icon="film">{popup.title ?? '«Пушкинская карта»'}</Title>}>
      <p className="text-[16px] leading-relaxed text-ink/80">{popup.text}</p>
      <ul className="mt-4 space-y-2 text-[15px]">
        {offers.map((x) => (
          <li key={x} className="flex gap-2.5 rounded-2xl bg-page p-3">
            <Icon name="check" size={18} className="mt-px shrink-0 text-brand" />
            {x}
          </li>
        ))}
      </ul>
      <div className="mt-6 grid gap-2">
        <button
          className="btn-primary"
          disabled={busy}
          onClick={async () => {
            setBusy(true)
            await onActivate().finally(() => setBusy(false))
          }}
        >
          <Icon name="card" size={18} /> Открыть карту «Старт»
        </button>
        <button className="btn-ghost" onClick={onClose}>Не сейчас</button>
      </div>
    </Modal>
  )
}

export function GoalWindow({ popup, goal, amount, onDeposit, onClose }: {
  popup: ScenarioPopup
  goal: Goal | null
  amount: number
  onDeposit: () => Promise<void>
  onClose: () => void
}) {
  const [busy, setBusy] = useState(false)
  return (
    <Modal onClose={onClose} mascot={emotionFor('goal_deposit')} title={<Title icon="piggy">{popup.title ?? 'Копилка'}</Title>}>
      <p className="text-[16px] leading-relaxed text-ink/80">{popup.text}</p>
      {goal && <div className="mt-4"><GoalRow goal={goal} /></div>}
      <div className="mt-6 grid gap-2">
        <button
          className="btn-primary"
          disabled={busy}
          onClick={async () => {
            setBusy(true)
            await onDeposit().finally(() => setBusy(false))
          }}
        >
          <Icon name="piggy" size={18} /> Отложить {rub(amount)}
        </button>
        <button className="btn-ghost" onClick={onClose}>Не сейчас</button>
      </div>
    </Modal>
  )
}

// Копилка вне сценария: пополнить цель или завести новую
export function GoalsModal({ personaId, goals, onChanged, onClose, notify, fail }: {
  personaId: string
  goals: Goal[]
  onChanged: () => Promise<void>
  onClose: () => void
  notify: (text: string, emotion?: SnezhaEmotion) => void
  fail: (text: string) => void
}) {
  const [title, setTitle] = useState('')
  const [target, setTarget] = useState('')
  const [products, setProducts] = useState<GoalProducts | null>(null)
  const [kind, setKind] = useState<'flex' | 'term'>('flex')
  const [months, setMonths] = useState(6)
  const [parent, setParent] = useState(false)
  // Нет целей — сразу конструктор; есть — список и кнопка «Новая цель»
  const [creating, setCreating] = useState(goals.length === 0)
  useEffect(() => {
    api.goalProducts().then(setProducts).catch(() => null)
  }, [])

  const run = async (fn: () => Promise<{ message: string }>, emotion?: SnezhaEmotion) => {
    try {
      notify((await fn()).message, emotion)
      await onChanged()
    } catch (e) {
      fail((e as Error).message)
    }
  }
  const put = (g: Goal, amount: number) => run(() => api.depositGoal(personaId, g.id, amount), emotionFor('goal_deposit'))
  const take = (g: Goal, amount: number) => run(() => api.withdrawGoal(personaId, g.id, amount))
  const confirm = (g: Goal) => run(() => api.confirmWithdraw(personaId, g.id))

  const create = async () => {
    if (!title.trim() || !(Number(target) > 0)) return
    try {
      await api.createGoal(personaId, title.trim(), Number(target), kind, kind === 'term' ? months : undefined, parent)
      setTitle('')
      setTarget('')
      setParent(false)
      await onChanged()
      setCreating(false)
    } catch (e) {
      fail((e as Error).message)
    }
  }

  const flexRate = products?.flex.rate ?? 8.3
  const termRate = products?.term.find((t) => t.months === months)?.rate ?? 12.9
  const maxTerm = Math.max(...(products?.term.map((t) => t.rate) ?? [12.9]))
  const sample = Number(target) > 0 ? Number(target) : 10000
  const preview = kind === 'flex' ? { v: (sample * flexRate) / 100, label: 'за год' } : { v: (sample * termRate * months) / 1200, label: `за ${months} мес` }

  return (
    <Modal
      onClose={onClose}
      onBack={creating && goals.length > 0 ? () => setCreating(false) : undefined}
      title={
        <span className="flex items-center justify-between gap-3">
          <Title icon="piggy">{creating ? 'Новая цель' : 'Копилка'}</Title>
          {!creating && (
            <button className="btn-primary px-4 py-2 text-sm" onClick={() => setCreating(true)}>
              + Новая цель
            </button>
          )}
        </span>
      }
    >
      {!creating && (
      <div className="space-y-3">
        {goals.map((g) => (
          <div key={g.id}>
            <GoalRow goal={g} />
            <div className="mt-2 flex flex-wrap gap-2">
              {[100, 500, 1000].map((a) => (
                <button key={a} className="chip bg-brand-soft text-brand hover:brightness-95" onClick={() => put(g, a)}>
                  +{rub(a)}
                </button>
              ))}
              {g.pending_withdraw ? (
                <button className="chip bg-story-butter/20 text-ink hover:brightness-95" onClick={() => confirm(g)}>
                  Ждёт родителя: {rub(g.pending_withdraw)} · «Родитель подтвердил» (демо)
                </button>
              ) : g.kind === 'flex' && g.saved > 0 && (
                <button className="chip border border-line text-ink hover:bg-page" onClick={() => take(g, Math.min(500, g.saved))}>
                  Снять {rub(Math.min(500, g.saved))}
                </button>
              )}
              {g.kind === 'term' && <span className="chip text-muted">Деньги вернутся на карту в конце срока</span>}
            </div>
          </div>
        ))}
      </div>
      )}

      {creating && (
      <>
      <div className="grid grid-cols-[1fr_120px] gap-2">
        <input className="field" placeholder="На что копим?" value={title} onChange={(e) => setTitle(e.target.value)} />
        <input className="field" placeholder="Сумма" inputMode="numeric" value={target} onChange={(e) => setTarget(e.target.value.replace(/\D/g, ''))} />
      </div>

      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        {([
          ['flex', 'Свободная копилка', `${fmtRate(flexRate)} годовых`, 'Снимайте деньги в любой момент'],
          ['term', 'Вклад на срок', `до ${fmtRate(maxTerm)} годовых`, 'Деньги лежат до конца срока — ставка выше'],
        ] as const).map(([k, name, rate, hint]) => (
          <button
            key={k}
            onClick={() => setKind(k)}
            aria-pressed={kind === k}
            className={`rounded-2xl border-2 p-3.5 text-left transition ${kind === k ? 'border-brand bg-brand-soft' : 'border-line hover:bg-page'}`}
          >
            <div className="font-bold">{name}</div>
            <div className="text-[18px] font-extrabold text-brand">{rate}</div>
            <div className="mt-0.5 text-[13px] leading-snug text-muted">{hint}</div>
          </button>
        ))}
      </div>
      {kind === 'term' && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <span className="text-sm text-muted">Срок:</span>
          {(products?.term ?? [{ months: 3, rate: 12.6 }, { months: 6, rate: 12.9 }, { months: 12, rate: 12.7 }]).map((t) => (
            <button
              key={t.months}
              onClick={() => setMonths(t.months)}
              aria-pressed={months === t.months}
              className={`chip border ${months === t.months ? 'border-brand bg-brand-soft text-brand' : 'border-line hover:bg-page'}`}
            >
              {t.months} мес. · {fmtRate(t.rate)}
            </button>
          ))}
        </div>
      )}
      <label className="mt-3 flex cursor-pointer items-start gap-3 rounded-2xl border border-line p-3">
        <input type="checkbox" checked={parent} onChange={(e) => setParent(e.target.checked)} className="mt-1 size-4 accent-[var(--color-brand)]" />
        <span>
          <span className="block font-semibold">Подтверждение родителя</span>
          <span className="block text-[13px] leading-snug text-muted">Снимать деньги можно только после подтверждения мамы или папы, как «вторая рука» в приложении банка. Необязательно.</span>
        </span>
      </label>
      <p className="mt-3 text-sm text-muted">
        С {rub(sample)} получится примерно <b className="text-ok">+{rub(preview.v)}</b> {preview.label}.
      </p>
      <button className="btn-primary mt-3 w-full" onClick={create}>Добавить цель</button>
      <p className="mt-3 text-xs text-muted">
        Ставки — по данным банков России на ноябрь 2026 (ключевая ставка Банка России 14%). С 14 лет вклад можно открыть самостоятельно, по паспорту.
      </p>
      </>
      )}
    </Modal>
  )
}
