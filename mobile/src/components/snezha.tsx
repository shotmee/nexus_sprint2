// Снежа — маскот и помощница «Старта». Один компонент на всё приложение; то же на сайте — frontend/src/components/Snezha.tsx.
// Эмоции, файлы и «какое событие → какая эмоция» — content/mascot.json (карта файлов snezha-assets.ts генерируется
// docs/brand/mascot/build_mascot.py). Анимированный WebP с прозрачностью показывает expo-image.
// Правила показа: анимация timing.show_ms (3,5 с), потом Снежа замирает на статичном кадре; кнопки не закрывает;
// одна эмоция за раз. «Уменьшить движение» в системе — всегда статичная картинка.
// Шапки, «Забота», чат и пуши — статичная иконка (components/mascot.tsx), не отсюда.
import { Image } from 'expo-image'
import { LinearGradient } from 'expo-linear-gradient'
import { useEffect, useState } from 'react'
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native'
import Animated, { Easing, useAnimatedStyle, useReducedMotion, useSharedValue, withTiming } from 'react-native-reanimated'

import { useTheme } from '@/theme/use-theme'

import { SNEZHA_ASPECT, SNEZHA_EMOTIONS, SNEZHA_EVENTS, SNEZHA_TIMING, type SnezhaEmotion, type SnezhaEvent } from './snezha-assets'
import { T } from './ui/text'

export type { SnezhaEmotion, SnezhaEvent }

/**
 * full — как в клипе (стоя во весь рост или сидя); bust — по пояс, крупнее, срез снизу надо спрятать за краем;
 * auto — по пояс, если вариант не шире своей высоты (у «радости» и «праздника» руки и шарф разлетаются — там рост целиком)
 */
export type SnezhaCrop = 'full' | 'bust' | 'auto'

/** Эмоция для события продукта — по content/mascot.json */
export const emotionFor = (event: SnezhaEvent): SnezhaEmotion => SNEZHA_EVENTS[event]

/** Сколько играть петлю, чтобы остановиться на её конце (≈ первом кадре — он же статичная картинка) */
export function playFor(emotion: SnezhaEmotion, atLeast: number = SNEZHA_TIMING.show_ms) {
  const loop = SNEZHA_EMOTIONS[emotion].ms
  return loop ? Math.ceil(atLeast / loop) * loop : 0
}

/** Какие файлы и пропорции у эмоции в нужном кадрировании */
export function snezhaFrame(emotion: SnezhaEmotion, crop: SnezhaCrop = 'full') {
  const em = SNEZHA_EMOTIONS[emotion]
  const bust = em.bust && (crop === 'bust' || (crop === 'auto' && em.bust.aspect <= 1)) ? em.bust : null
  return bust
    ? { anim: bust.anim, still: bust.still, aspect: bust.aspect, cx: bust.cx, bust: true }
    : { anim: em.anim, still: em.still, aspect: SNEZHA_ASPECT[em.crop], cx: 0.5, bust: false }
}

/** Одна эмоция: height — высота, ширина по пропорциям кадра. playMs — сколько играть, потом статичный кадр */
export function Snezha({
  emotion,
  crop = 'full',
  height,
  playMs,
  still = false,
  style,
}: {
  emotion: SnezhaEmotion
  crop?: SnezhaCrop
  height: number
  playMs?: number
  still?: boolean
  style?: StyleProp<ViewStyle>
}) {
  const reduce = useReducedMotion()
  const frame = snezhaFrame(emotion, crop)
  const [stopped, setStopped] = useState(false)
  useEffect(() => {
    setStopped(false)
    if (!playMs) return
    const t = setTimeout(() => setStopped(true), playMs)
    return () => clearTimeout(t)
  }, [emotion, playMs])

  const showStill = still || stopped || reduce || !frame.anim
  const width = Math.round(height * frame.aspect)
  return (
    <View style={[{ width, height }, style]} pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
      <Image source={showStill ? frame.still : frame.anim!} contentFit="contain" transition={0} style={StyleSheet.absoluteFill} />
    </View>
  )
}

/**
 * Снежа по пояс в круглом медальоне: срез спрятан кругом. bg — цвет круга.
 * По центру круга — голова (cx из карт), а не середина кадра: у «радости» и «праздника» кадр широкий — шарф и руки
 * улетают вбок, и по середине кадра Снежа оказывалась у левого края круга (последний шаг тура в приложении, 25.11)
 */
export function SnezhaMedal({ emotion, size, bg, playMs }: { emotion: SnezhaEmotion; size: number; bg: string; playMs?: number }) {
  const frame = snezhaFrame(emotion, 'bust')
  const height = Math.round(size * 1.02)
  const left = Math.round(size / 2 - frame.cx * Math.round(height * frame.aspect))
  return (
    <View style={{ width: size, height: size, borderRadius: size / 2, overflow: 'hidden', backgroundColor: bg, alignItems: 'flex-start', justifyContent: 'flex-end' }}>
      <Snezha emotion={emotion} crop="bust" height={height} playMs={playMs} style={{ marginBottom: -Math.round(size * 0.08), marginLeft: left }} />
    </View>
  )
}

/** Полоса загрузки: заполняется до 92 % и ждёт, пока экран появится (настоящего процента загрузки нет) */
function LoadBar() {
  const { c } = useTheme()
  const reduce = useReducedMotion()
  const p = useSharedValue(reduce ? 0.92 : 0.05)
  useEffect(() => {
    if (!reduce) p.set(withTiming(0.92, { duration: 2800, easing: Easing.out(Easing.cubic) }))
  }, [p, reduce])
  const fill = useAnimatedStyle(() => ({ width: `${p.get() * 100}%` }))
  return (
    <View style={{ width: 240, maxWidth: '70%', height: 8, borderRadius: 4, overflow: 'hidden', backgroundColor: c.line }}>
      <Animated.View style={[{ height: '100%', borderRadius: 4, overflow: 'hidden' }, fill]}>
        <LinearGradient colors={['#2b3cff', '#2ec5ff']} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }} style={StyleSheet.absoluteFill} />
      </Animated.View>
    </View>
  )
}

/** Загрузка: Снежа думает (по пояс в круге), полоса прогресса и что грузим */
export function SnezhaLoaderInline({ text }: { text: string }) {
  const { c } = useTheme()
  return (
    <View style={{ alignItems: 'center', gap: 16, paddingVertical: 24 }} accessibilityRole="progressbar" accessibilityLabel={text}>
      <SnezhaMedal emotion={emotionFor('loading')} size={160} bg={c.brandSoft} />
      <LoadBar />
      <T variant="bodyStrong" muted center>
        {text}
      </T>
    </View>
  )
}

/** Пустой экран: сидящая Снежа (статично) и подпись */
export function SnezhaEmpty({ text, style }: { text: string; style?: StyleProp<ViewStyle> }) {
  return (
    <View style={[{ alignItems: 'center', gap: 8, paddingVertical: 16 }, style]}>
      <Snezha emotion={emotionFor('empty')} height={116} still />
      <T variant="body" muted center>
        {text}
      </T>
    </View>
  )
}
