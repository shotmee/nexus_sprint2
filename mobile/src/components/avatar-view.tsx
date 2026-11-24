// Аватар героя из слоёв (docs/brand/avatar/build_avatar.py): тело нужного оттенка → глаза → одежда → причёска в цвете.
// Коды предметов из content/avatar.json задают слой; то же на сайте — frontend/src/components/Avatar.tsx.
import { Image } from 'expo-image'
import { memo } from 'react'
import { View, type StyleProp, type ViewStyle } from 'react-native'

import type { AvatarSelection } from '@/engine/avatar'
import { useTheme } from '@/theme/use-theme'

import { BUST, CANVAS, FILES, RECTS } from './avatar-layers'

/** Ключи слоёв для выбора, снизу вверх. Нет такого слоя — пропускаем. */
export function avatarLayers(sel: AvatarSelection): string[] {
  const g = sel.gender === 'male' ? 'm' : 'f'
  const skin = (sel.skin ?? 'skin_s2').replace('skin_', '')
  const eyes = (sel.eyes ?? 'eyes_brown').replace('eyes_', '')
  const outfit = /^outfit_[fm](\d)$/.exec(sel.outfit ?? '')?.[1]
  const hair = /^hair_[fm](\d)$/.exec(sel.hair ?? '')?.[1]
  const color = (sel.hair_color ?? 'hc_natural').replace('hc_', '')
  const keys = [`${g}_body_${skin}`, `${g}_eyes_${eyes}`]
  if (outfit) keys.push(`${g}_outfit${outfit}`)
  if (hair) keys.push(`${g}_hair${hair}_${color}`)
  return keys.filter((k) => RECTS[k] && FILES[k])
}

/** view: bust — голова и плечи, size — сторона квадрата; full — в полный рост, size — высота. */
export const AvatarView = memo(function AvatarView({
  selected,
  size,
  view = 'bust',
  radius = 0,
  dim = false,
  style,
}: {
  selected: AvatarSelection
  size: number
  view?: 'bust' | 'full'
  radius?: number
  dim?: boolean
  style?: StyleProp<ViewStyle>
}) {
  const { c } = useTheme()
  const win = view === 'bust' ? BUST : { x: 0, y: 0, w: CANVAS.w, h: CANVAS.h }
  const height = size
  const width = view === 'bust' ? size : (size * CANVAS.w) / CANVAS.h
  const k = width / win.w
  return (
    <View
      style={[{ width, height, borderRadius: radius, overflow: 'hidden', backgroundColor: c.brandSoft, opacity: dim ? 0.5 : 1 }, style]}
      accessibilityRole="image"
      accessibilityLabel="Аватар"
    >
      {avatarLayers(selected).map((key) => {
        const [x, y, w, h] = RECTS[key]
        return (
          <Image
            key={key}
            source={FILES[key]}
            contentFit="fill"
            transition={0}
            cachePolicy="memory"
            style={{ position: 'absolute', left: (x - win.x) * k, top: (y - win.y) * k, width: w * k, height: h * k }}
          />
        )
      })}
    </View>
  )
})
