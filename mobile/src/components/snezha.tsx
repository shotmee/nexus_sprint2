// Снежа — маскот и помощница «Старта». Один компонент на всё приложение; то же на сайте — frontend/src/components/Snezha.tsx.
// Эмоции, файлы и «какое событие → какая эмоция» — content/mascot.json (карта файлов snezha-assets.ts генерируется
// docs/brand/mascot/build_mascot.py). Анимированный WebP с прозрачностью показывает expo-image.
// Правила показа: анимация timing.show_ms (3,5 с), потом Снежа замирает на статичном кадре; кнопки не закрывает;
// одна эмоция за раз. «Уменьшить движение» в системе — всегда статичная картинка.
import { Image } from 'expo-image'
import { useEffect, useState } from 'react'
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native'
import { useReducedMotion } from 'react-native-reanimated'

import { useTheme } from '@/theme/use-theme'

import {
  SNEZHA_ASPECT,
  SNEZHA_EMOTIONS,
  SNEZHA_EVENTS,
  SNEZHA_STILL_BELOW,
  SNEZHA_TIMING,
  type SnezhaEmotion,
  type SnezhaEvent,
} from './snezha-assets'
import { T } from './ui/text'

export type { SnezhaEmotion, SnezhaEvent }

/** Эмоция для события продукта — по content/mascot.json */
export const emotionFor = (event: SnezhaEvent): SnezhaEmotion => SNEZHA_EVENTS[event]

/** Сколько играть петлю, чтобы остановиться на её конце (≈ первом кадре — он же статичная картинка) */
export function playFor(emotion: SnezhaEmotion, atLeast: number = SNEZHA_TIMING.show_ms) {
  const loop = SNEZHA_EMOTIONS[emotion].ms
  return loop ? Math.ceil(atLeast / loop) * loop : 0
}

/** Одна эмоция: height — высота, ширина по пропорциям холста. playMs — сколько играть, потом статичный кадр */
export function Snezha({
  emotion,
  height,
  playMs,
  still = false,
  style,
}: {
  emotion: SnezhaEmotion
  height: number
  playMs?: number
  still?: boolean
  style?: StyleProp<ViewStyle>
}) {
  const reduce = useReducedMotion()
  const em = SNEZHA_EMOTIONS[emotion]
  const [stopped, setStopped] = useState(false)
  useEffect(() => {
    setStopped(false)
    if (!playMs) return
    const t = setTimeout(() => setStopped(true), playMs)
    return () => clearTimeout(t)
  }, [emotion, playMs])

  const showStill = still || stopped || reduce || !em.anim || height < SNEZHA_STILL_BELOW
  const width = Math.round(height * SNEZHA_ASPECT[em.crop])
  return (
    <View style={[{ width, height }, style]} pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
      <Image source={showStill ? em.still : em.anim!} contentFit="contain" transition={0} style={StyleSheet.absoluteFill} />
    </View>
  )
}

/** Голова Снежи в круге — шапки, вкладка «Забота», чат, уведомления. alert — красное кольцо (тревога) */
export function SnezhaHead({ size = 44, alert = false }: { size?: number; alert?: boolean }) {
  const { c } = useTheme()
  return (
    <View
      style={{ width: size, height: size, borderRadius: size / 2, overflow: 'hidden', backgroundColor: '#d4defe' }}
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants"
    >
      <Snezha emotion={emotionFor('assistant')} height={size} />
      <View
        pointerEvents="none"
        style={[StyleSheet.absoluteFill, { borderRadius: size / 2, borderWidth: alert ? 2 : 1, borderColor: alert ? c.riskHigh : c.line }]}
      />
    </View>
  )
}

/** Пустой экран: сидящая Снежа (статично) и подпись */
export function SnezhaEmpty({ text, style }: { text: string; style?: StyleProp<ViewStyle> }) {
  return (
    <View style={[{ alignItems: 'center', gap: 8, paddingVertical: 16 }, style]}>
      <Snezha emotion={emotionFor('empty')} height={84} still />
      <T variant="body" muted center>
        {text}
      </T>
    </View>
  )
}
