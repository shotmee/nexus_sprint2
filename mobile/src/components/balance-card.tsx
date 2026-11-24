// Карта «Старт» на главной: градиент, плавающие пятна, блик пробегает по карте, баланс «досчитывается».
// Если герой выбрал дизайн карты с барсом (профиль → «Дизайн карты»), лицевая сторона — картинка, сумма — на плашке.
// Если у героя карт две (Лев после «Открыть карту „Старт“» — ещё и «Пушкинская»), вторая — полосой под основной.
import { LinearGradient } from 'expo-linear-gradient'
import { useEffect, useRef, useState } from 'react'
import { Image, StyleSheet, View } from 'react-native'
import Animated, { Easing, useAnimatedStyle, useReducedMotion, useSharedValue, withDelay, withRepeat, withSequence, withTiming } from 'react-native-reanimated'

import { heroCards, type CardKind, type HeroCard } from '@/engine/cards'
import { rub } from '@/engine/format'
import type { Persona } from '@/engine/types'
import { useApp } from '@/store/app-store'
import { fonts, gradients } from '@/theme/tokens'

import { findCardDesign } from './card-designs'

import { LogoMark } from './logo'
import { Icon } from './ui/icon'
import { PressableScale } from './ui/pressable-scale'
import { T } from './ui/text'
import { Enter } from '@/components/ui/enter'

type Colors = readonly [string, string, ...string[]]

/** Цвета карт: «Старт» — фирменный градиент, «Детский банк» — голубой, «Пушкинская» — оранжево-розовый */
export const CARD_COLORS: Record<CardKind, Colors> = {
  start: gradients.brand, // «Глубокий»: #1b25b5 → #2b3cff → #2ec5ff
  kids: ['#3cc3f0', '#5b3df5', '#ff9f43'],
  pushkin: ['#ff9f43', '#ff5fa2', '#8b3df5'],
}

/** Число плавно «досчитывается» до нового значения */
export function useCountUp(value: number, duration = 900): number {
  const [shown, setShown] = useState(value)
  const from = useRef(value)
  useEffect(() => {
    const start = Date.now()
    const a = from.current
    let raf = 0
    const tick = () => {
      const k = Math.min(1, (Date.now() - start) / duration)
      const eased = 1 - (1 - k) ** 3
      setShown(a + (value - a) * eased)
      if (k < 1) raf = requestAnimationFrame(tick)
      else from.current = value
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [value, duration])
  return shown
}

export function BalanceCard({
  persona,
  suspicious,
  frozen,
  onPress,
}: {
  persona: Persona
  suspicious: number
  frozen: number
  onPress?: () => void
}) {
  const reduce = useReducedMotion()
  const [main, ...more] = heroCards(persona)
  const shown = useCountUp(main.amount)
  // Размер карты по замеру: картинке дизайна задаём точные пиксели. С width/height '100%' внутри карты с отступами
  // Android растягивал её не на всю карту — сквозь непокрытый край проступала тень (чёрный прямоугольник)
  const [box, setBox] = useState({ w: 340, h: 214 })
  const width = box.w
  const designId = useApp((s) => s.cardDesign[persona.id])
  const design = main.kind === 'start' ? findCardDesign(designId) : null

  const shine = useSharedValue(0)
  const blob = useSharedValue(0)
  useEffect(() => {
    if (reduce) return
    shine.set(withRepeat(withSequence(withDelay(2600, withTiming(1, { duration: 1100, easing: Easing.inOut(Easing.quad) })), withTiming(0, { duration: 0 })), -1))
    blob.set(withRepeat(withTiming(1, { duration: 5200, easing: Easing.inOut(Easing.sin) }), -1, true))
  }, [blob, reduce, shine])

  const shineStyle = useAnimatedStyle(() => ({ transform: [{ translateX: -160 + shine.get() * (width + 320) }, { rotate: '20deg' }] }))
  const blobA = useAnimatedStyle(() => ({ transform: [{ translateX: blob.get() * -18 }, { translateY: blob.get() * 12 }, { scale: 1 + blob.get() * 0.08 }] }))
  const blobB = useAnimatedStyle(() => ({ transform: [{ translateX: blob.get() * 14 }, { translateY: blob.get() * -10 }] }))

  return (
    <View style={styles.stack}>
      <PressableScale onPress={onPress} style={styles.shadow}>
        <View
          style={[styles.card, design && { minHeight: width / 1.586, justifyContent: 'flex-end' }]}
          onLayout={(e) => setBox({ w: e.nativeEvent.layout.width, h: e.nativeEvent.layout.height })}
        >
          {design ? (
            <Image
              source={design.image}
              style={{ position: 'absolute', top: 0, left: 0, width: box.w, height: box.h }}
              resizeMode="cover"
              accessibilityLabel={`Карта «Старт», дизайн «${design.title}»`}
            />
          ) : (
            <>
              <LinearGradient colors={CARD_COLORS[main.kind]} start={{ x: 0, y: 0 }} end={{ x: 1.1, y: 1.2 }} style={StyleSheet.absoluteFill} />
              <Animated.View style={[styles.blob, styles.blobA, blobA]} />
              <Animated.View style={[styles.blob, styles.blobB, blobB]} />
            </>
          )}
          <Animated.View style={[styles.shine, shineStyle]} pointerEvents="none">
            <LinearGradient
              colors={['rgba(255,255,255,0)', 'rgba(255,255,255,0.28)', 'rgba(255,255,255,0)']}
              start={{ x: 0, y: 0 }}
              end={{ x: 1, y: 0 }}
              style={StyleSheet.absoluteFill}
            />
          </Animated.View>

          {design ? (
            // На картинке уже есть «Старт» и чип — поверх только сумма на плашке, чтобы читалась на любом рисунке
            <View style={styles.plate}>
              <T variant="caption" color="rgba(255,255,255,0.85)" numberOfLines={1}>
                {main.title}
              </T>
              <T style={[styles.amount, styles.plateAmount]}>{rub(shown)}</T>
            </View>
          ) : (
            <>
              <View style={styles.top}>
                <T variant="small" color="rgba(255,255,255,0.8)" style={{ flex: 1 }} numberOfLines={1}>
                  {main.title}
                </T>
                <LogoMark size={30} />
              </View>
              <T style={styles.amount}>{rub(shown)}</T>
            </>
          )}
          {main.note && !design ? (
            <T variant="small" color="rgba(255,255,255,0.8)">
              {main.note}
            </T>
          ) : null}

          {suspicious > 0 || frozen > 0 ? (
            <View style={styles.flags}>
              {suspicious > 0 ? (
                <Enter kind="fade" style={[styles.flag, design && styles.flagOnArt]}>
                  <Icon name="alert" size={16} color="#fff" />
                  <T variant="small" color="#fff" style={{ fontFamily: fonts.semibold, flex: 1 }}>
                    {rub(suspicious)} от незнакомого человека — не переводите
                  </T>
                </Enter>
              ) : null}
              {frozen > 0 ? (
                <Enter kind="fade" style={[styles.flag, design && styles.flagOnArt]}>
                  <Icon name="lock" size={16} color="#fff" />
                  <T variant="small" color="#fff" style={{ fontFamily: fonts.semibold, flex: 1 }}>
                    {rub(frozen)} заморожено, вернётся отправителю
                  </T>
                </Enter>
              ) : null}
            </View>
          ) : design ? null : (
            <View style={styles.chipRow}>
              <View style={styles.cardChip}>
                <View style={styles.chipLine} />
                <View style={[styles.chipLine, { width: 14 }]} />
              </View>
              <T variant="caption" color="rgba(255,255,255,0.7)" style={{ fontFamily: fonts.semibold, letterSpacing: 2 }}>
                {persona.name.toUpperCase()}
              </T>
            </View>
          )}
        </View>
      </PressableScale>
      {more.map((card) => (
        <MiniCard key={card.kind} card={card} />
      ))}
    </View>
  )
}

/** Вторая карта героя — полоса под основной: название, подпись и остаток */
export function MiniCard({ card }: { card: HeroCard }) {
  return (
    <View style={styles.mini}>
      <LinearGradient colors={CARD_COLORS[card.kind]} start={{ x: 0, y: 0 }} end={{ x: 1.1, y: 1.2 }} style={StyleSheet.absoluteFill} />
      <View style={{ flex: 1 }}>
        <T variant="small" color="rgba(255,255,255,0.85)" style={{ fontFamily: fonts.semibold }} numberOfLines={1}>
          {card.title}
        </T>
        {card.note ? (
          <T variant="caption" color="rgba(255,255,255,0.75)" numberOfLines={1}>
            {card.note}
          </T>
        ) : null}
      </View>
      <T style={styles.miniAmount}>{rub(card.amount)}</T>
    </View>
  )
}

const styles = StyleSheet.create({
  stack: { gap: 12 },
  shadow: {
    borderRadius: 28,
    backgroundColor: '#1b25b5',
    shadowColor: '#5b3df5',
    shadowOpacity: 0.35,
    shadowRadius: 24,
    shadowOffset: { width: 0, height: 14 },
    elevation: 10,
  },
  card: { borderRadius: 28, padding: 22, overflow: 'hidden', minHeight: 196, backgroundColor: '#1b25b5' },
  blob: { position: 'absolute', borderRadius: 999 },
  blobA: { width: 190, height: 190, right: -50, top: -70, backgroundColor: 'rgba(255,255,255,0.12)' },
  blobB: { width: 150, height: 150, right: 40, bottom: -80, backgroundColor: 'rgba(200,241,53,0.22)' },
  shine: { position: 'absolute', top: -60, bottom: -60, width: 110 },
  top: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  amount: { fontFamily: fonts.extrabold, fontSize: 40, lineHeight: 48, letterSpacing: -1.2, color: '#fff', marginTop: 14, fontVariant: ['tabular-nums'] },
  flags: { marginTop: 14, gap: 8 },
  flagOnArt: { backgroundColor: 'rgba(10,14,48,0.6)' },
  plate: { alignSelf: 'flex-start', backgroundColor: 'rgba(10,14,48,0.55)', borderRadius: 16, paddingHorizontal: 14, paddingVertical: 8 },
  plateAmount: { fontSize: 32, lineHeight: 38, marginTop: 0 },
  flag: { flexDirection: 'row', alignItems: 'center', gap: 8, backgroundColor: 'rgba(255,255,255,0.16)', borderRadius: 14, paddingHorizontal: 12, paddingVertical: 9 },
  chipRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: 26 },
  cardChip: { width: 42, height: 30, borderRadius: 7, backgroundColor: 'rgba(255,228,138,0.85)', justifyContent: 'center', paddingHorizontal: 6, gap: 4 },
  chipLine: { height: 2, width: 22, borderRadius: 1, backgroundColor: 'rgba(120,80,0,0.45)' },
  mini: { borderRadius: 20, overflow: 'hidden', paddingHorizontal: 18, paddingVertical: 14, flexDirection: 'row', alignItems: 'center', gap: 12 },
  miniAmount: { fontFamily: fonts.extrabold, fontSize: 22, lineHeight: 28, color: '#fff', fontVariant: ['tabular-nums'] },
})
