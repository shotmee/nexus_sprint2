// Аватар героя в шапке и профиле: собранный в конструкторе — если его настраивали, иначе портрет героя.
import { useEffect } from 'react'
import { View } from 'react-native'

import { useTheme } from '@/theme/use-theme'

import { getAvatar } from '@/bank'
import { isCustomAvatar } from '@/engine/avatar'
import { useUi } from '@/store/ui-store'

import { AvatarView } from './avatar-view'
import { PersonaAvatar } from './persona-avatar'
import { Icon } from './ui/icon'

export function HeroAvatar({ id, size, frame = 'circle' }: { id: string; size: number; frame?: 'circle' | 'squircle' }) {
  const state = useUi((s) => s.avatars[id])
  useEffect(() => {
    getAvatar().catch(() => {}) // нет связи со стендом — остаётся портрет
  }, [id])
  const radius = frame === 'circle' ? size / 2 : size * 0.3
  return isCustomAvatar(state) ? <AvatarView selected={state.selected} size={size} radius={radius} /> : <PersonaAvatar id={id} size={size} frame={frame} />
}

/** Значок-карандаш в углу аватара: аватар можно изменить (нажатие ведёт в «Мой аватар»). Родитель — обёртка аватара */
export function AvatarEditBadge({ size }: { size: number }) {
  const { c } = useTheme()
  const d = Math.max(20, Math.round(size * 0.46))
  return (
    <View
      pointerEvents="none"
      style={{ position: 'absolute', right: -3, bottom: -3, width: d, height: d, borderRadius: d / 2, borderWidth: 2, borderColor: c.page, backgroundColor: c.brand, alignItems: 'center', justifyContent: 'center' }}
    >
      <Icon name="pencil" size={Math.round(d * 0.58)} color="#fff" strokeWidth={2.4} />
    </View>
  )
}
