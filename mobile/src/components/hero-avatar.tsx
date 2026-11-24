// Аватар героя в шапке и профиле: собранный в конструкторе — если его настраивали, иначе портрет героя.
import { useEffect } from 'react'

import { getAvatar } from '@/bank'
import { isCustomAvatar } from '@/engine/avatar'
import { useUi } from '@/store/ui-store'

import { AvatarView } from './avatar-view'
import { PersonaAvatar } from './persona-avatar'

export function HeroAvatar({ id, size, frame = 'circle' }: { id: string; size: number; frame?: 'circle' | 'squircle' }) {
  const state = useUi((s) => s.avatars[id])
  useEffect(() => {
    getAvatar().catch(() => {}) // нет связи со стендом — остаётся портрет
  }, [id])
  const radius = frame === 'circle' ? size / 2 : size * 0.3
  return isCustomAvatar(state) ? <AvatarView selected={state.selected} size={size} radius={radius} /> : <PersonaAvatar id={id} size={size} frame={frame} />
}
