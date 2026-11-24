// Конструктор аватара (внутренний план команды, 1.8). Сначала пол, затем кожа и глаза — они открыты сразу; причёски,
// цвет волос и одежда открываются за уроки, квест, «Безопасный выход» и уровни. Сервер ещё раз проверяет, что предмет
// открыт и подходит полу (C66), — здесь только подсказки и превью.
import { useState, type ReactNode } from 'react'

import { api } from '../api/client'
import type { AvatarCategory, AvatarItem, AvatarState, Lesson } from '../api/types'
import Avatar from './Avatar'
import Icon from './Icon'
import Modal from './Modal'
import { defaultAvatar, isCustomAvatar } from './PersonaAvatar'

const QUESTS: Record<string, string> = { drop_job: 'А что было бы, если…' }
const ACTIONS: Record<string, string> = { safe_exit: '«Безопасный выход» до конца' }

/** «урок «Как узнать мошенника»», «уровень 3», «квест …» — чем открывается предмет. */
export function unlockHint(item: AvatarItem, stories: Lesson[]): string {
  const parts = (item.unlock ?? []).map((cond) => {
    const [kind, id] = cond.split(':')
    if (kind === 'xp') return Number(id) % 100 === 0 ? `уровень ${Number(id) / 100 + 1}` : `${id} XP`
    if (kind === 'lesson') return `урок «${stories.find((s) => s.id === id)?.short ?? id}»`
    if (kind === 'quest') return `квест «${QUESTS[id] ?? id}»`
    if (kind === 'action') return ACTIONS[id] ?? cond
    return cond
  })
  return parts.length ? `Откроется: ${parts.join(' и ')}` : ''
}

const fits = (item: AvatarItem, gender: string) => !item.gender || item.gender === gender

const press = 'transition-[scale,background-color,border-color,box-shadow] duration-150 ease-out enabled:active:scale-[0.96]'

export default function AvatarModal({ personaId, state, stories, onClose, onSaved }: {
  personaId: string
  state: AvatarState
  stories: Lesson[]
  onClose: () => void
  onSaved: (state: AvatarState) => void
}) {
  const [draft, setDraft] = useState(state.selected)
  // Пол выбирают первым: пока аватар не настраивали, конструктор начинается с вопроса «кто ты?»
  const [step, setStep] = useState<'gender' | 'edit'>(isCustomAvatar(state) ? 'edit' : 'gender')
  const [hints, setHints] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const unlocked = new Set(state.unlocked)
  const gender = draft.gender ?? 'female'
  const cat = (id: string) => state.categories.find((c) => c.id === id)
  const own = state.categories.flatMap((c) => c.items).filter((i) => fits(i, gender))
  const openCount = own.filter((i) => unlocked.has(i.id)).length
  const changed = Object.keys(draft).some((k) => draft[k] !== state.selected[k])

  // Сменили пол — причёска и одежда этого пола: прежняя, если открыта, иначе первая открытая
  const withGender = (g: string) => {
    const next: Record<string, string> = { ...draft, gender: g }
    for (const c of state.categories) {
      const current = c.items.find((i) => i.id === next[c.id])
      if (current && fits(current, g)) continue
      const first = c.items.find((i) => fits(i, g) && unlocked.has(i.id))
      if (first) next[c.id] = first.id
    }
    return next
  }

  const pick = (c: AvatarCategory, item: AvatarItem) => {
    if (!unlocked.has(item.id)) {
      setHints({ ...hints, [c.id]: `«${item.title}». ${unlockHint(item, stories)}` })
      return
    }
    setHints({ ...hints, [c.id]: '' })
    setDraft(c.id === 'gender' ? withGender(item.id) : { ...draft, [c.id]: item.id })
  }

  const save = async () => {
    setSaving(true)
    setError(null)
    try {
      onSaved(await api.saveAvatar(personaId, draft))
      onClose()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не получилось сохранить')
    } finally {
      setSaving(false)
    }
  }

  if (step === 'gender') {
    return (
      <Modal onClose={onClose} width="max-w-[560px]" title="Мой аватар">
        <p className="text-[15px] text-muted">Сначала выбери, кто ты. Цвет кожи и глаз можно поменять сразу, причёски и одежда откроются за уроки, квест и уровни.</p>
        <div className="mt-5 grid grid-cols-2 gap-4">
          {(cat('gender')?.items ?? []).map((g) => (
            <button
              key={g.id}
              type="button"
              onClick={() => {
                setDraft({ ...defaultAvatar(state, g.id), skin: draft.skin, eyes: draft.eyes })
                setStep('edit')
              }}
              className={`rounded-[28px] border-2 border-line p-3 text-center hover:border-brand ${press}`}
            >
              <Avatar selected={{ ...defaultAvatar(state, g.id), skin: draft.skin, eyes: draft.eyes }} className="w-full rounded-[18px]" view="full" label={g.title} />
              <span className="mt-3 block text-[17px] font-bold">{g.title}</span>
            </button>
          ))}
        </div>
      </Modal>
    )
  }

  const swatches = (id: string) => {
    const c = cat(id)
    if (!c) return null
    return (
      <Section title={c.title} hint={hints[id]}>
        <div className="flex flex-wrap gap-2.5">
          {c.items.map((item) => {
            const open = unlocked.has(item.id)
            const active = draft[id] === item.id
            return (
              <button
                key={item.id}
                type="button"
                title={open ? item.title : `${item.title}. ${unlockHint(item, stories)}`}
                aria-label={item.title}
                aria-pressed={active}
                onClick={() => pick(c, item)}
                className={`relative grid size-10 place-items-center rounded-full ${press} ${active ? 'ring-2 ring-brand ring-offset-2 ring-offset-surface' : ''}`}
                style={{ background: item.swatch ?? 'linear-gradient(135deg, #6b3a1f 0%, #b2481c 50%, #d6b06a 100%)', boxShadow: 'inset 0 0 0 1px rgb(0 0 0 / 0.1)' }}
              >
                {!open && (
                  <span className="grid size-5 place-items-center rounded-full bg-black/65 text-white">
                    <Icon name="lock" size={11} />
                  </span>
                )}
              </button>
            )
          })}
        </div>
      </Section>
    )
  }

  const tiles = (id: string, view: 'bust' | 'full') => {
    const c = cat(id)
    if (!c) return null
    return (
      <Section title={c.title} hint={hints[id]}>
        <div className="grid grid-cols-4 gap-2.5">
          {c.items.filter((i) => fits(i, gender)).map((item) => {
            const open = unlocked.has(item.id)
            const active = draft[id] === item.id
            return (
              <button
                key={item.id}
                type="button"
                aria-pressed={active}
                onClick={() => pick(c, item)}
                className={`rounded-2xl border p-1.5 text-left ${press} ${active ? 'border-brand bg-brand-soft' : 'border-line hover:bg-page'}`}
              >
                <span className="relative block">
                  <Avatar
                    selected={{ ...draft, [id]: item.id }}
                    view={view}
                    label={item.title}
                    className={`rounded-xl ${view === 'bust' ? 'aspect-square w-full' : 'mx-auto h-28'} ${open ? '' : 'opacity-50 grayscale'}`}
                  />
                  {!open && (
                    <span className="absolute right-1 top-1 grid size-5 place-items-center rounded-full bg-black/75 text-white">
                      <Icon name="lock" size={11} />
                    </span>
                  )}
                </span>
                <span className="mt-1 block text-[12px] font-semibold leading-tight">{item.title}</span>
              </button>
            )
          })}
        </div>
      </Section>
    )
  }

  return (
    <Modal onClose={onClose} width="max-w-[760px]" title="Мой аватар">
      <div className="grid gap-6 sm:grid-cols-[230px_1fr]">
        <div className="sm:sticky sm:top-0 sm:self-start">
          <Avatar selected={draft} view="full" className="mx-auto h-[340px] rounded-[28px]" label="Мой аватар" />
          <div className="mt-3 rounded-2xl bg-brand-soft p-3 text-[13px] leading-snug">
            <span className="font-bold">Снежа:</span> открыто {openCount} из {own.length}. Причёски, цвета волос и одежда открываются за уроки, квест и уровни.
          </div>
          {/* Кнопки — под превью: колонка закреплена, листать до низа не нужно */}
          <div className="mt-3 flex gap-2.5">
            <button className="btn-ghost flex-1" onClick={onClose}>Отмена</button>
            <button className="btn-primary flex-1" disabled={!changed || saving} onClick={save}>
              {saving ? 'Сохраняем…' : 'Сохранить'}
            </button>
          </div>
          {error && <div className="mt-3 rounded-2xl bg-risk-high/10 p-3 text-sm text-risk-high">{error}</div>}
        </div>

        <div className="space-y-5">
          <Section title="Пол">
            <div className="inline-flex rounded-2xl bg-page p-1">
              {(cat('gender')?.items ?? []).map((g) => (
                <button
                  key={g.id}
                  type="button"
                  aria-pressed={gender === g.id}
                  onClick={() => pick(cat('gender')!, g)}
                  className={`rounded-xl px-4 py-2 text-sm font-semibold ${press} ${gender === g.id ? 'bg-surface shadow-sm' : 'text-muted'}`}
                >
                  {g.title}
                </button>
              ))}
            </div>
          </Section>
          {swatches('skin')}
          {swatches('eyes')}
          {tiles('hair', 'bust')}
          {swatches('hair_color')}
          {tiles('outfit', 'full')}
        </div>
      </div>
    </Modal>
  )
}

function Section({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <div>
      <div className="text-[15px] font-bold">{title}</div>
      <div className="mt-2">{children}</div>
      {hint ? (
        <div className="mt-2 flex items-start gap-1.5 text-xs leading-snug text-muted">
          <Icon name="lock" size={12} /> <span>{hint}</span>
        </div>
      ) : null}
    </div>
  )
}
