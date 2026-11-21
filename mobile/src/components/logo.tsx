// Знак раздела «Старт» — знак команды nexus «Сильный ветер» белым на градиенте «ультрамарин» (как в шапке сайта,
// frontend/src/components/Logo.tsx). Анимированная заставка при запуске — с иконкой приложения: та же картинка стоит
// на системной заставке (assets/images/splash-icon.png), поэтому запуск выглядит единым.
import { LinearGradient } from 'expo-linear-gradient'
import { useEffect, useId } from 'react'
import { StyleSheet, View } from 'react-native'
import Animated, { Easing, interpolate, useAnimatedProps, useAnimatedStyle, useReducedMotion, useSharedValue, withDelay, withSequence, withTiming } from 'react-native-reanimated'
import { scheduleOnRN } from 'react-native-worklets'
import Svg, { Circle, Defs, Path, RadialGradient, Rect, Stop, LinearGradient as SvgGradient } from 'react-native-svg'

import { fonts, gradients } from '@/theme/tokens'

import { T } from './ui/text'
import { EASE_OUT, EASE_EMPHASIS } from '@/theme/motion'

import { NEXUS_TAILS } from './nexus-mark'

// Три хвоста из одной точки; щели между ними вырезаны в форме. viewBox 100 × 75,9
const MARK = 'M30.9 26.0 29.7 25.1 28.4 24.2 25.9 22.6 23.0 21.1 20.0 19.8 16.8 18.7 13.2 17.5 0.0 14.0 1.1 16.3 2.4 18.8 4.0 21.5 8.8 29.6 10.2 32.2 11.3 34.4 12.2 36.7 13.0 39.1 13.4 40.7 13.8 43.3 14.2 45.2 14.7 47.2 15.4 49.3 16.2 51.3 17.0 53.3 18.0 55.3 19.2 57.4 20.7 59.6 22.4 61.9 24.4 64.1 26.5 66.2 28.7 68.1 31.1 69.8 33.6 71.4 36.1 72.7 34.2 70.3 32.4 67.5 30.9 64.8 29.5 61.9 28.4 58.9 27.5 56.0 26.9 52.9 26.4 49.9 26.2 46.8 26.2 43.8 26.4 40.7 26.8 37.7 27.5 34.7 28.4 31.8 29.4 29.2ZM42.0 74.6 50.3 75.4 56.5 75.8 59.5 75.9 62.2 75.9 64.8 75.8 67.1 75.6 69.3 75.3 71.5 75.0 73.7 74.5 75.7 73.9 77.7 73.2 79.3 72.5 80.9 71.7 82.4 70.8 83.8 69.7 85.4 68.3 86.8 66.9 88.0 65.5 89.3 63.9 90.4 62.2 91.5 60.4 92.4 58.6 93.3 56.7 94.1 54.7 95.0 52.4 95.7 50.1 97.2 45.2 100.0 34.7 97.6 35.8 95.2 37.1 92.4 38.7 84.3 43.5 81.8 44.9 79.6 46.0 77.3 46.9 74.9 47.7 73.2 48.1 70.7 48.5 68.7 48.9 66.8 49.4 64.7 50.1 62.6 50.9 60.4 51.9 58.4 52.8 56.5 54.0 55.3 57.1 53.9 60.1 52.2 63.1 50.6 65.7 48.7 68.2 46.8 70.3 44.5 72.6ZM39.6 74.3 41.2 73.2 42.7 72.0 44.1 70.7 45.4 69.4 46.7 68.1 47.8 66.7 48.9 65.2 50.1 63.5 51.0 62.0 52.0 60.2 53.0 58.3 53.8 56.4 54.6 54.5 55.4 52.3 56.0 50.3 56.6 48.0 57.6 43.7 58.5 38.8 59.3 32.5 59.6 28.3 59.7 25.1 59.7 21.4 59.5 17.7 59.0 6.9 58.9 3.4 58.9 0.0 55.7 2.2 52.8 4.3 50.0 6.4 47.4 8.7 45.0 10.8 42.7 12.9 40.6 15.1 38.8 17.2 37.0 19.4 35.4 21.5 34.0 23.8 32.6 26.1 31.5 28.4 30.5 30.6 29.7 32.9 29.0 35.1 28.5 37.4 28.1 40.0 27.8 42.7 27.7 45.3 27.8 47.9 28.1 50.6 28.5 53.2 29.1 55.8 29.9 58.4 30.9 61.0 32.0 63.5 33.2 65.7 34.7 68.1 36.1 70.1 37.9 72.4Z'
// Хвосты знака nexus появляются по очереди (левый, правый, центральный) — доли общего прогресса draw
const TAIL_WINDOWS = [
  [0, 0.45],
  [0.25, 0.7],
  [0.5, 0.95],
] as const

const AnimatedPath = Animated.createAnimatedComponent(Path)

/** Статичный знак */
export function LogoMark({ size = 36 }: { size?: number }) {
  const id = `logo-${useId().replace(/[^a-zA-Z0-9]/g, '')}`
  return (
    <Svg width={size} height={size} viewBox="0 0 36 36">
      <Defs>
        <SvgGradient id={id} x1="0" y1="0" x2="1" y2="1">
          <Stop offset="0" stopColor={gradients.nexus[0]} />
          <Stop offset="1" stopColor={gradients.nexus[1]} />
        </SvgGradient>
      </Defs>
      <Rect width="36" height="36" rx="12" fill={`url(#${id})`} />
      <Path d={MARK} transform={`translate(5.76 8.71) scale(${24.48 / 100})`} fill="#fff" />
    </Svg>
  )
}

export function Logo({ size = 34, color }: { size?: number; color?: string }) {
  return (
    <View style={styles.row}>
      <LogoMark size={size} />
      <T variant="h3" color={color} style={{ fontFamily: fonts.extrabold, fontSize: size * 0.58 }}>
        Старт
      </T>
    </View>
  )
}

const LETTERS = ['С', 'т', 'а', 'р', 'т']

function Letter({ ch, index, progress }: { ch: string; index: number; progress: { get: () => number } }) {
  const style = useAnimatedStyle(() => {
    const p = interpolate(progress.get(), [index * 0.12, index * 0.12 + 0.4], [0, 1], 'clamp')
    return { opacity: p, transform: [{ translateY: (1 - p) * 12 }] }
  })
  return (
    <Animated.Text style={[styles.letter, style]} allowFontScaling={false}>
      {ch}
    </Animated.Text>
  )
}

/** Заставка при запуске: иконка nexus влетает с пружиной, хвосты знака появляются по одному и качаются на ветру,
 * буквы «Старт» появляются по одной */
export function AnimatedSplash({ onDone }: { onDone: () => void }) {
  const reduce = useReducedMotion()
  const mark = useSharedValue(0)
  const draw = useSharedValue(0)
  const lift = useSharedValue(0)
  const word = useSharedValue(0)
  const out = useSharedValue(0)

  useEffect(() => {
    if (reduce) {
      mark.set(1)
      draw.set(1)
      word.set(1)
      out.set(withDelay(500, withTiming(1, { duration: 300 }, (f) => f && scheduleOnRN(onDone))))
      return
    }
    mark.set(withTiming(1, { duration: 700, easing: EASE_EMPHASIS }))
    draw.set(withDelay(250, withTiming(1, { duration: 650, easing: Easing.out(Easing.cubic) })))
    lift.set(withDelay(900, withSequence(withTiming(1, { duration: 220, easing: EASE_OUT }), withTiming(0, { duration: 320, easing: EASE_EMPHASIS }))))
    word.set(withDelay(700, withTiming(1, { duration: 900, easing: Easing.out(Easing.cubic) })))
    out.set(withDelay(2100, withTiming(1, { duration: 420, easing: Easing.in(Easing.cubic) }, (f) => f && scheduleOnRN(onDone))))
  }, [draw, lift, mark, onDone, out, reduce, word])

  const markStyle = useAnimatedStyle(() => ({
    opacity: interpolate(mark.get(), [0, 0.3], [0, 1], 'clamp'),
    transform: [
      { scale: interpolate(mark.get(), [0, 1], [0.35, 1]) },
      { rotate: `${interpolate(mark.get(), [0, 1], [-8, 0])}deg` },
    ],
  }))
  // Наклон по ветру: знак коротко клонится и возвращается
  const signStyle = useAnimatedStyle(() => ({ transform: [{ rotate: `${-lift.get() * 6}deg` }] }))
  const tailLeft = useAnimatedProps(() => ({ opacity: interpolate(draw.get(), TAIL_WINDOWS[0], [0, 1], 'clamp') }))
  const tailRight = useAnimatedProps(() => ({ opacity: interpolate(draw.get(), TAIL_WINDOWS[1], [0, 1], 'clamp') }))
  const tailCenter = useAnimatedProps(() => ({ opacity: interpolate(draw.get(), TAIL_WINDOWS[2], [0, 1], 'clamp') }))
  const tails = [tailLeft, tailRight, tailCenter]
  const glowStyle = useAnimatedStyle(() => ({
    opacity: interpolate(draw.get(), [0.6, 1], [0, 0.55], 'clamp') * (1 - out.get()),
    transform: [{ scale: interpolate(word.get(), [0, 1], [0.6, 1.25]) }],
  }))
  const tagStyle = useAnimatedStyle(() => ({ opacity: interpolate(word.get(), [0.6, 1], [0, 1], 'clamp') }))
  const rootStyle = useAnimatedStyle(() => ({
    opacity: 1 - out.get(),
    transform: [{ scale: 1 + out.get() * 0.08 }],
  }))

  return (
    <Animated.View style={[StyleSheet.absoluteFill, styles.splash, rootStyle]} pointerEvents="none">
      <LinearGradient colors={['#120b2e', '#2b1a6b', '#5b3df5']} start={{ x: 0.1, y: 0 }} end={{ x: 0.9, y: 1 }} style={StyleSheet.absoluteFill} />
      <Animated.View style={[styles.glow, glowStyle]}>
        <Svg width="100%" height="100%" viewBox="0 0 100 100">
          <Defs>
            <RadialGradient id="splash-glow" cx="50%" cy="50%" r="50%">
              <Stop offset="0" stopColor="#2ec5ff" stopOpacity="0.85" />
              <Stop offset="0.45" stopColor="#2b3cff" stopOpacity="0.45" />
              <Stop offset="1" stopColor="#5b3df5" stopOpacity="0" />
            </RadialGradient>
          </Defs>
          <Circle cx="50" cy="50" r="50" fill="url(#splash-glow)" />
        </Svg>
      </Animated.View>
      <Animated.View style={[styles.mark, markStyle]}>
        <LinearGradient colors={gradients.nexus} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={StyleSheet.absoluteFill} />
        <Animated.View style={signStyle}>
          <Svg width={SPLASH_MARK} height={SPLASH_MARK} viewBox="0 0 1024 1024">
            {NEXUS_TAILS.map((d, i) => (
              <AnimatedPath key={i} d={d} fill="#ffffff" animatedProps={tails[i]} />
            ))}
          </Svg>
        </Animated.View>
      </Animated.View>
      <View style={styles.word}>
        {LETTERS.map((ch, i) => (
          <Letter key={i} ch={ch} index={i} progress={word} />
        ))}
      </View>
      <Animated.View style={tagStyle}>
        <T variant="bodyStrong" color="rgba(255,255,255,0.75)" center>
          Раздел для 14–22 лет
        </T>
      </Animated.View>
    </Animated.View>
  )
}

const SPLASH_MARK = 120 // как imageWidth системной заставки в app.json

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  splash: { alignItems: 'center', justifyContent: 'center', zIndex: 1000 },
  glow: { position: 'absolute', width: 420, height: 420 },
  mark: {
    width: SPLASH_MARK,
    height: SPLASH_MARK,
    borderRadius: SPLASH_MARK * 0.23, // скругление 23 %, как у иконки приложения
    overflow: 'hidden',
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: '#2b80ff',
    shadowOpacity: 0.5,
    shadowRadius: 30,
    shadowOffset: { width: 0, height: 12 },
  },
  word: { flexDirection: 'row', marginTop: 28, marginBottom: 8 },
  letter: { fontFamily: fonts.display, fontSize: 46, color: '#ffffff', letterSpacing: 1 },
})
