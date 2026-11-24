import { useLayoutEffect, useRef, useState } from 'react'

import Icon from './Icon'
import OperationsModal from './Operations'
import { SnezhaEmpty } from './Snezha'

import type { Transaction } from '../api/types'
import { CATEGORIES, categoryOf, formatDate, rub, signedRub } from '../lib'

const INCOME_COLORS = ['#5b3df5', '#3cc3f0', '#22b07d', '#ff9f43', '#ff5fa2', '#b7bccb']
const SUSPICIOUS = 'От незнакомого человека'

// Операции за месяц: кольцо и чипы по категориям (как в веб-кабинетах банков).
export default function Spending({ txs, compact = false }: { txs: Transaction[]; compact?: boolean }) {
  const [tab, setTab] = useState<'out' | 'in'>('out')
  const [history, setHistory] = useState(false)
  // Сколько последних операций влезает до низа левой колонки (на широком экране карточка тянется по сетке).
  // На узком экране колонка одна — показываем 3.
  const box = useRef<HTMLDivElement>(null)
  const [fit, setFit] = useState(3)
  useLayoutEffect(() => {
    const el = box.current
    if (!el) return
    const wide = window.matchMedia('(min-width: 1024px)')
    const measure = () => {
      if (!wide.matches) return setFit(3)
      const head = el.querySelector<HTMLElement>('[data-head]')
      const row = el.querySelector<HTMLElement>('li')
      const free = el.clientHeight - (head?.offsetHeight ?? 24) - 25
      setFit(Math.max(0, Math.min(8, Math.floor(free / (row?.offsetHeight ?? 38)))))
    }
    measure()
    const ro = new ResizeObserver(measure)
    ro.observe(el)
    wide.addEventListener('change', measure)
    return () => {
      ro.disconnect()
      wide.removeEventListener('change', measure)
    }
  }, [])
  const monthAgo = Date.now() - 31 * 86_400_000
  const list = txs.filter((t) => t.direction === tab && new Date(t.ts).getTime() >= monthAgo)

  const groups = new Map<string, number>()
  for (const t of list) {
    const key = tab === 'out' ? categoryOf(t) : t.flagged ? SUSPICIOUS : t.counterparty
    groups.set(key, (groups.get(key) ?? 0) + t.amount)
  }
  const items = [...groups.entries()]
    .sort((a, b) => b[1] - a[1])
    .map(([key, value], i) => ({
      key,
      value,
      label: tab === 'out' ? CATEGORIES[key].label : key,
      color:
        tab === 'out'
          ? CATEGORIES[key].color
          : key === SUSPICIOUS
            ? 'var(--color-risk-high)'
            : INCOME_COLORS[i % INCOME_COLORS.length],
    }))
  const total = items.reduce((s, x) => s + x.value, 0)
  const recent = [...list].sort((a, b) => b.ts.localeCompare(a.ts)).slice(0, 8)

  const R = 70
  const C = 2 * Math.PI * R
  let offset = 0

  return (
    <div className={`card flex flex-col ${compact ? 'p-5 sm:p-6' : 'p-6 sm:p-7'}`}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-[22px] font-bold">Операции за месяц</h3>
        <button onClick={() => setHistory(true)} className="chip border border-line font-semibold hover:bg-page">
          <Icon name="book" size={16} /> История операций
        </button>
      </div>
      <div className={`${compact ? 'mt-3' : 'mt-4'} flex gap-2`}>
        {(['out', 'in'] as const).map((k) => (
          <button
            key={k}
            onClick={() => setTab(k)}
            className={`chip border ${tab === k ? 'border-brand bg-brand-soft text-brand' : 'border-line text-ink hover:bg-page'}`}
          >
            {k === 'out' ? 'Траты' : 'Пополнения'}
          </button>
        ))}
      </div>
      <div className={`${compact ? 'mt-2' : 'mt-5'} flex flex-col-reverse items-center gap-6 sm:flex-row sm:items-center`}>
        <ul className="w-full flex-1 space-y-1">
          {items.length === 0 && <li><SnezhaEmpty text="Операций пока нет" className={compact ? 'py-1' : ''} /></li>}
          {items.map((x) => (
            <li key={x.key} className={`flex items-center gap-3 rounded-xl px-2 text-[15px] ${compact ? 'py-1' : 'py-1.5'}`}>
              <span className="size-2.5 shrink-0 rounded-full" style={{ background: x.color }} />
              <span className="min-w-0 flex-1 truncate">{x.label}</span>
              <span className="text-sm text-muted">{total ? Math.round((x.value / total) * 100) : 0}%</span>
              <span className="w-[96px] text-right font-semibold tabular-nums">{rub(x.value)}</span>
            </li>
          ))}
        </ul>
        <div className={`relative shrink-0 ${compact ? 'size-[130px]' : 'size-[210px] sm:size-[230px]'}`}>
          <svg viewBox="0 0 170 170" className="-rotate-90">
            <circle cx="85" cy="85" r={R} fill="none" stroke="var(--color-page)" strokeWidth="16" />
            {items.map((x) => {
              const len = total ? (x.value / total) * C : 0
              const el = (
                <circle
                  key={x.key}
                  cx="85"
                  cy="85"
                  r={R}
                  fill="none"
                  stroke={x.color}
                  strokeWidth="16"
                  strokeDasharray={`${Math.max(len - 3, 0.1)} ${C}`}
                  strokeDashoffset={-offset}
                  className="transition-all duration-500"
                />
              )
              offset += len
              return el
            })}
          </svg>
          <div className="absolute inset-0 grid place-items-center text-center">
            <div>
              <div className={compact ? 'text-lg font-bold' : 'text-2xl font-bold'}>{rub(total)}</div>
              <div className="text-sm text-muted">{tab === 'out' ? 'Траты' : 'Пополнения'}</div>
            </div>
          </div>
        </div>
      </div>
      {/* Последние операции занимают остаток карточки; на широком экране свой размер не влияет на высоту сетки */}
      <div ref={box} className={compact ? 'hidden' : 'min-h-0 flex-1 lg:[contain:size]'}>
        {recent.length > 0 && fit > 0 && (
          <div className="mt-3 border-t border-line pt-3">
            <div data-head className="flex items-center justify-between">
              <h4 className="font-bold">Последние операции</h4>
              <button onClick={() => setHistory(true)} className="text-sm font-semibold text-brand hover:underline">Все</button>
            </div>
            <ul className="mt-1 divide-y divide-line">
              {recent.slice(0, fit).map((t) => (
                <li key={t.id} className="flex items-center gap-3 py-2 text-[15px]">
                  <span
                    className="size-2.5 shrink-0 rounded-full"
                    style={{ background: t.flagged && !t.frozen ? 'var(--color-risk-high)' : t.direction === 'in' ? 'var(--color-brand)' : CATEGORIES[categoryOf(t)].color }}
                  />
                  <span className="min-w-0 flex-1 truncate font-medium">{t.counterparty}</span>
                  <span className="shrink-0 text-sm text-muted">{formatDate(t.ts)}</span>
                  <span className={`w-[96px] shrink-0 text-right font-semibold tabular-nums ${t.direction === 'in' ? 'text-risk-low' : ''} ${t.frozen ? 'text-muted line-through' : ''}`}>
                    {signedRub(t)}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
      {history && <OperationsModal txs={txs} onClose={() => setHistory(false)} />}
    </div>
  )
}
