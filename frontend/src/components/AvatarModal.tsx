// Конструктор аватара (plan_extra.md, 1.8): часть предметов доступна сразу, остальные открываются за уроки и XP.
// Сервер ещё раз проверяет, что предмет открыт (C66), — здесь только подсказки и превью.
import { useState } from 'react'

import { api } from '../api/client'
import type { AvatarItem, AvatarState, Lesson } from '../api/types'
import Avatar from './Avatar'
import Icon from './Icon'
import Modal from './Modal'

/** «Урок «Цель и копилка»», «150 XP» — чем открывается предмет. */
export function unlockHint(item: AvatarItem, stories: Lesson[]): string {
  const parts = (item.unlock ?? []).map((cond) => {
    if (cond.startsWith('xp:')) return `${cond.slice(3)} XP`
    const [kind, id] = cond.split(':')
    const lesson = kind === 'lesson' ? stories.find((s) => s.id === id) : undefined
    return lesson ? `урок «${lesson.short}»` : cond
  })
  return parts.length ? `Откроется: ${parts.join(' и ')}` : ''
}

export default function AvatarModal({ personaId, state, stories, onClose, onSaved }: {
  personaId: string
  state: AvatarState
  stories: Lesson[]
  onClose: () => void
  onSaved: (state: AvatarState) => void
}) {
  const [draft, setDraft] = useState(state.selected)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const unlocked = new Set(state.unlocked)
  const total = state.categories.reduce((n, c) => n + c.items.length, 0)
  const changed = Object.keys(draft).some((k) => draft[k] !== state.selected[k])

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

  return (
    <Modal onClose={onClose} width="max-w-[720px]" title="Мой аватар">
      <div className="grid gap-6 sm:grid-cols-[220px_1fr]">
        <div className="sm:sticky sm:top-0 sm:self-start">
          <Avatar selected={draft} uid="editor" className="mx-auto size-[200px] rounded-[28px]" />
          <div className="mt-3 rounded-2xl bg-brand-soft p-3 text-[13px] leading-snug">
            <span className="font-bold">Бит:</span> открыто {unlocked.size} из {total}. Остальное откроется за уроки — загляни в «Истории».
          </div>
          <p className="mt-2 text-xs leading-snug text-muted">
            Аватар рисованный: без фото и распознавания лица. Храним только выбранные варианты.
          </p>
        </div>

        <div className="space-y-5">
          {state.categories.map((cat) => (
            <div key={cat.id}>
              <div className="text-[15px] font-bold">{cat.title}</div>
              <div className="mt-2 grid grid-cols-2 gap-2.5">
                {cat.items.map((item) => {
                  const open = unlocked.has(item.id)
                  const active = draft[cat.id] === item.id
                  return (
                    <button
                      key={item.id}
                      type="button"
                      disabled={!open}
                      onClick={() => setDraft({ ...draft, [cat.id]: item.id })}
                      aria-pressed={active}
                      className={`flex items-center gap-3 rounded-2xl border p-2.5 text-left transition ${
                        active ? 'border-brand bg-brand-soft' : 'border-line hover:bg-page'
                      } ${open ? '' : 'cursor-not-allowed opacity-60'}`}
                    >
                      <span className="relative shrink-0">
                        <Avatar selected={{ ...draft, [cat.id]: item.id }} uid={`tile-${item.id}`} className={`size-12 rounded-xl ${open ? '' : 'grayscale'}`} />
                        {!open && (
                          <span className="absolute -right-1 -top-1 grid size-5 place-items-center rounded-full bg-ink text-white">
                            <Icon name="lock" size={12} />
                          </span>
                        )}
                      </span>
                      <span className="min-w-0">
                        <span className="block text-[14px] font-semibold leading-tight">{item.title}</span>
                        {!open && <span className="mt-0.5 block text-xs leading-snug text-muted">{unlockHint(item, stories)}</span>}
                      </span>
                    </button>
                  )
                })}
              </div>
            </div>
          ))}
        </div>
      </div>

      {error && <div className="mt-4 rounded-2xl bg-risk-high/10 p-3 text-sm text-risk-high">{error}</div>}
      <div className="mt-6 flex gap-3">
        <button className="btn-ghost flex-1" onClick={onClose}>Отмена</button>
        <button className="btn-primary flex-1" disabled={!changed || saving} onClick={save}>
          {saving ? 'Сохраняем…' : 'Сохранить'}
        </button>
      </div>
    </Modal>
  )
}
