import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { api, openSession } from '../api/client'
import type { PersonaCard } from '../api/types'
import { PERSONA_TAGS } from '../lib'
import PersonaAvatar from './PersonaAvatar'
import Icon from './Icon'
import Modal from './Modal'

// Смена героя из кабинета (аватар со стрелкой в шапке): список героев, профиль текущего, выход со стенда.
// Прогресс героя сохраняется, как и с главной
export default function AccountSwitcher({ currentId, onClose, onProfile }: { currentId: string; onClose: () => void; onProfile?: () => void }) {
  const navigate = useNavigate()
  const [personas, setPersonas] = useState<PersonaCard[]>([])
  const [busy, setBusy] = useState<string | null>(null)
  const [authUser, setAuthUser] = useState<string | null>(null)

  useEffect(() => {
    api.personas().then(setPersonas).catch(() => setPersonas([]))
    api.authStatus().then((s) => setAuthUser(s.enabled ? s.user : null)).catch(() => setAuthUser(null))
  }, [])

  const open = async (id: string) => {
    if (id === currentId) return onClose()
    setBusy(id)
    // Новый герой — своя сессия (Б5); счёт и прогресс героя остаются с прошлого раза
    await openSession(id).catch(() => null)
    onClose()
    navigate(`/u/${id}`)
  }

  const logout = async () => {
    await api.logout().catch(() => null)
    window.location.assign('/login.html')
  }

  return (
    <Modal title="Сменить героя" onClose={onClose}>
      <ul className="grid gap-2">
        {personas.map((p) => {
          const current = p.id === currentId
          return (
            <li key={p.id}>
              <button
                onClick={() => open(p.id)}
                disabled={busy !== null}
                className={`flex w-full items-center gap-4 rounded-2xl border-2 p-3.5 text-left transition ${current ? 'border-brand bg-brand-soft' : 'border-line hover:border-brand/40 hover:bg-page'}`}
                aria-current={current}
              >
                <PersonaAvatar id={p.id} name={p.name} className="size-12 rounded-2xl text-xl" />
                <span className="min-w-0 flex-1">
                  <span className="block font-bold">{p.name}, {p.age}</span>
                  <span className="block truncate text-sm text-muted">{PERSONA_TAGS[p.id] ?? p.description}</span>
                </span>
                {current ? (
                  <span className="chip shrink-0 bg-surface px-2.5 py-1 text-xs font-semibold text-brand">Сейчас</span>
                ) : busy === p.id ? (
                  <span className="shrink-0 text-sm text-muted">Входим…</span>
                ) : (
                  <Icon name="chevron" className="shrink-0 text-muted" />
                )}
              </button>
            </li>
          )
        })}
      </ul>
      {onProfile && (
        <button onClick={onProfile} className="btn-ghost mt-4 w-full">
          <Icon name="user" size={17} /> Профиль героя
        </button>
      )}
      <button onClick={() => { onClose(); navigate('/') }} className={`btn-ghost w-full ${onProfile ? 'mt-2' : 'mt-4'}`}>
        <Icon name="back" size={17} /> На главную
      </button>
      {authUser && (
        <button onClick={logout} className="btn-ghost mt-2 w-full text-muted">
          Выйти со стенда ({authUser})
        </button>
      )}
    </Modal>
  )
}
