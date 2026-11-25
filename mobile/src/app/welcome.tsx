// Выбор героя: тёмный экран как у заставки и карусель карточек с портретами героев.
// Активная карточка крупная и яркая, соседние уменьшены и приглушены — всё привязано к прокрутке.
// Карточка всегда помещается целиком: высота панели с портретом подстраивается под свободное место (маленький экран,
// крупный шрифт в настройках телефона), а если его совсем мало — сжимается заголовок, в крайнем случае прячется
// описание сценария.
import { LinearGradient } from 'expo-linear-gradient'
import { Redirect, router, useFocusEffect } from 'expo-router'
import { setStatusBarStyle } from 'expo-status-bar'
import { useCallback, useRef, useState, type ComponentRef } from 'react'
import { ActivityIndicator, Platform, Pressable, StyleSheet, useWindowDimensions, View } from 'react-native'
import Animated, { interpolate, useAnimatedScrollHandler, useAnimatedStyle, useSharedValue, type SharedValue } from 'react-native-reanimated'
import { useSafeAreaInsets } from 'react-native-safe-area-context'

import { apiBaseUrl, errorText } from '@/api/client'
import { ACCUSATIVE, PersonaAvatar } from '@/components/persona-avatar'
import { Glow } from '@/components/glow'
import { LogoMark } from '@/components/logo'
import { Icon } from '@/components/ui/icon'
import { PressableScale } from '@/components/ui/pressable-scale'
import { T } from '@/components/ui/text'
import { PERSONA_IDS, PERSONA_TAGS, RAW_PERSONAS, SCENARIOS } from '@/engine/content'
import { useApp } from '@/store/app-store'
import { enterAs, leaveMode } from '@/store/session'
import { useUi } from '@/store/ui-store'
import { stagger } from '@/theme/motion'
import { fonts, gradients, personaTint } from '@/theme/tokens'
import { alpha, useTheme } from '@/theme/use-theme'
import { Enter } from '@/components/ui/enter'
import { emotionFor, playFor, SnezhaMedal } from '@/components/snezha'

const GAP = 14
const PAD = 12 // поле карусели сверху и снизу — под тень карточки
const TOP_MAX = 220 // панель с портретом
const TOP_MIN = 120
const TOP_COMPACT = 150 // меньше — сжимаем заголовок экрана
const SEGMENT: Record<string, string> = { kids: '«Детский банк»', pushkin: 'Без карты «Старт»', start: 'Карта «Старт»' }

function HeroCard({
  id,
  index,
  x,
  step,
  width,
  dark,
  topH,
  showQuote,
  onFocusCard,
  onBodyLayout,
}: {
  id: string
  index: number
  x: SharedValue<number>
  step: number
  width: number
  dark: boolean
  topH: number
  showQuote: boolean
  onFocusCard: (i: number) => void
  onBodyLayout: (id: string, height: number) => void
}) {
  const p = RAW_PERSONAS[id]
  const scenario = SCENARIOS[id]
  const [busy, setBusy] = useState(false)
  // Котик — в круглом медальоне целиком: под плашками сверху и с полем снизу
  const avatar = Math.max(72, Math.min(160, topH - 58))
  const ring = avatar + 8

  // На стенде вход за героя — сессия и загрузка его счёта с сервера, это сетевые запросы
  const play = async () => {
    if (busy) return
    setBusy(true)
    useUi.getState().set({ loading: `Открываем счёт: ${p.name}…` })
    try {
      await enterAs(id)
      router.replace('/')
    } catch (e) {
      useUi.getState().fail(errorText(e))
    } finally {
      setBusy(false)
      useUi.getState().set({ loading: null })
    }
  }

  const style = useAnimatedStyle(() => {
    const d = Math.abs(x.get() / step - index)
    return {
      opacity: interpolate(d, [0, 1], [1, 0.5], 'clamp'),
      transform: [{ scale: interpolate(d, [0, 1], [1, 0.9], 'clamp') }, { translateY: interpolate(d, [0, 1], [0, 18], 'clamp') }],
    }
  })

  return (
    <Animated.View style={[{ width, justifyContent: 'center' }, style]}>
      <Pressable onPress={() => onFocusCard(index)} style={[styles.card, { backgroundColor: dark ? '#1b1c27' : '#ffffff' }]}>
        <View style={[styles.cardTop, { height: topH, backgroundColor: personaTint[id].light }]}>
          <Glow color="#ffffff" size={280} opacity={0.9} style={styles.catGlow} />
          <View style={[styles.catRing, { width: ring, height: ring, borderRadius: ring / 2 }]}>
            <PersonaAvatar id={id} size={avatar} frame="circle" />
          </View>
          <View style={styles.pills}>
            <View style={styles.pill}>
              <T variant="caption" color="#16171d" style={{ fontFamily: fonts.bold }}>
                {SEGMENT[p.segment ?? 'start']}
              </T>
            </View>
            <View style={styles.pill}>
              <T variant="caption" color="#16171d" style={{ fontFamily: fonts.bold }}>
                {scenario.steps.length} шагов
              </T>
            </View>
          </View>
        </View>
        <View style={styles.cardBody} onLayout={(e) => onBodyLayout(id, e.nativeEvent.layout.height)}>
          <T style={[styles.name, { color: dark ? '#eceef5' : '#16171d' }]}>
            {p.name}, {p.age}
          </T>
          <T variant="small" color={dark ? '#a0a4b4' : '#6b6f7d'} style={{ fontFamily: fonts.semibold }}>
            {PERSONA_TAGS[id]}
          </T>
          {showQuote ? (
            <View style={[styles.quote, { backgroundColor: dark ? '#242533' : '#f3f4f7' }]}>
              <T variant="body" color={dark ? '#eceef5' : '#16171d'} numberOfLines={2}>
                {scenario.title}
              </T>
            </View>
          ) : null}
          <PressableScale
            haptic
            onPress={play}
            disabled={busy}
            style={styles.play}
          >
            <LinearGradient colors={gradients.brand} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={StyleSheet.absoluteFill} />
            {busy ? <ActivityIndicator color="#ffffff" /> : null}
            <T variant="title" color="#ffffff">
              {busy ? 'Открываем счёт…' : `Играть за ${ACCUSATIVE[id]}`}
            </T>
            {busy ? null : <Icon name="send" size={18} color="#ffffff" strokeWidth={2.3} />}
          </PressableScale>
        </View>
      </Pressable>
    </Animated.View>
  )
}

function Dot({ index, x, step }: { index: number; x: SharedValue<number>; step: number }) {
  const style = useAnimatedStyle(() => {
    const d = Math.abs(x.get() / step - index)
    return {
      width: interpolate(d, [0, 1], [24, 8], 'clamp'),
      opacity: interpolate(d, [0, 1], [1, 0.4], 'clamp'),
    }
  })
  return <Animated.View style={[styles.dot, style]} />
}

// Подгонка карточки под экран. Меряем место под карусель (area) и нижнюю часть карточек (bodies); панель с котиком
// получает остаток. Уровни сжатия: 1 — компактный заголовок, 2 — без описания сценария в карточке, 3 — заголовок
// ещё меньше и без подзаголовка (крошечный экран или очень крупный шрифт в настройках). Уровень только растёт —
// иначе раскладка мигала бы — и решается только по замерам, сделанным после того, как раскладка на этом уровне
// изменилась: место под карусель меняют уровни 1 и 3, карточку — уровень 2.
type Measure = { h: number; level: number }
type Fit = { level: number; area: Measure; bodies: Record<string, Measure> }
const AREA_FROM = [0, 1, 1, 3]
const BODY_FROM = [0, 0, 2, 2]
const LAST_LEVEL = 3

function advance(f: Fit): Fit {
  const fresh = Object.values(f.bodies).filter((b) => b.level >= BODY_FROM[f.level])
  const bodyH = Math.max(0, ...fresh.map((b) => b.h))
  if (f.level >= LAST_LEVEL || f.area.h === 0 || f.area.level < AREA_FROM[f.level] || bodyH === 0) return f
  const free = f.area.h - 2 * PAD - bodyH
  return free < (f.level === 0 ? TOP_COMPACT : TOP_MIN) ? { ...f, level: f.level + 1 } : f
}

export default function Welcome() {
  const { width, height, fontScale } = useWindowDimensions()
  const mode = useApp((s) => s.mode)
  if (!mode) return <Redirect href="/login" />
  // Сменился экран (окно браузера, размер шрифта) — подгонка заново, с чистыми замерами
  return <HeroPicker key={`${width}x${height}x${fontScale}`} />
}

function HeroPicker() {
  const insets = useSafeAreaInsets()
  const { width } = useWindowDimensions()
  const { isDark } = useTheme()
  const cardW = Math.min(width - 72, 340)
  const step = cardW + GAP
  const side = (width - cardW) / 2
  const x = useSharedValue(0)
  const scroller = useRef<ComponentRef<typeof Animated.ScrollView>>(null)
  const [index, setIndex] = useState(0)
  const mode = useApp((s) => s.mode)
  const standUser = useApp((s) => s.standUser)

  const [fit, setFit] = useState<Fit>({ level: 0, area: { h: 0, level: -1 }, bodies: {} })
  const { level } = fit
  // Для размера панели берём самую высокую карточку из всех замеров: устаревший замер только уменьшит котика
  const bodyH = Math.max(0, ...Object.values(fit.bodies).map((b) => b.h))
  const free = fit.area.h > 0 && bodyH > 0 ? Math.floor(fit.area.h - 2 * PAD - bodyH) : TOP_MAX
  const topH = Math.max(TOP_MIN, Math.min(TOP_MAX, free))
  const onAreaLayout = (h: number) => setFit((f) => advance({ ...f, area: { h, level: f.level } }))
  const onBodyLayout = useCallback(
    (id: string, h: number) =>
      setFit((f) => (f.bodies[id]?.h === h ? f : advance({ ...f, bodies: { ...f.bodies, [id]: { h, level: f.level } } }))),
    [],
  )

  // Экран тёмный в любой теме — значит, статус-бар светлый
  useFocusEffect(
    useCallback(() => {
      setStatusBarStyle('light')
      return () => setStatusBarStyle('auto')
    }, []),
  )

  const onScroll = useAnimatedScrollHandler({
    onScroll: (e) => {
      x.set(e.contentOffset.x)
    },
  })

  const focusCard = (i: number) => {
    scroller.current?.scrollTo({ x: i * step, animated: true })
    setIndex(i)
  }

  const changeMode = async () => {
    await leaveMode()
    router.replace('/login')
  }

  return (
    <View style={styles.root}>
      <LinearGradient colors={['#120b2e', '#241562', '#4a2ee0']} start={{ x: 0.2, y: 0 }} end={{ x: 0.8, y: 1 }} style={StyleSheet.absoluteFill} />
      <Glow color="#ff5fa2" size={520} opacity={0.32} style={{ position: 'absolute', top: -200, right: -220 }} />
      <Glow color="#3cc3f0" size={460} opacity={0.22} style={{ position: 'absolute', bottom: -160, left: -200 }} />

      <View style={[styles.header, { paddingTop: insets.top + 14 }]}>
        <View style={styles.brand}>
          <LogoMark size={32} />
          <T variant="h3" color="#ffffff" style={{ fontFamily: fonts.extrabold }}>
            Старт
          </T>
        </View>
        <T variant="caption" color={alpha('#ffffff', 0.6)} style={{ fontFamily: fonts.semibold }}>
          Раздел ВТБ Онлайн · 14–22
        </T>
      </View>

      <Enter delay={stagger(0)} style={[styles.intro, level > 0 && styles.introCompact]}>
        {level === 0 ? <SnezhaMedal emotion={emotionFor('hero_select')} size={96} bg="rgba(255,255,255,0.14)" playMs={playFor(emotionFor('hero_select'), 5000)} /> : null}
        <T style={[styles.title, level > 0 && styles.titleCompact, level >= LAST_LEVEL && styles.titleTiny]}>Выберите героя</T>
        {level < LAST_LEVEL ? (
          <T variant={level > 0 ? 'small' : 'body'} color={alpha('#ffffff', 0.72)} center>
            В 14 детский банк заканчивается. Вербовщики — нет. Пройдите историю одного из пятерых.
          </T>
        ) : null}
      </Enter>

      <Enter delay={stagger(1)} style={styles.carousel}>
        <Animated.ScrollView
          ref={scroller}
          horizontal
          showsHorizontalScrollIndicator={false}
          snapToInterval={step}
          decelerationRate="fast"
          disableIntervalMomentum
          onScroll={onScroll}
          scrollEventThrottle={16}
          onMomentumScrollEnd={(e) => setIndex(Math.round(e.nativeEvent.contentOffset.x / step))}
          onLayout={(e) => onAreaLayout(e.nativeEvent.layout.height)}
          contentContainerStyle={{ paddingHorizontal: side, gap: GAP, paddingVertical: PAD }}
        >
          {PERSONA_IDS.map((id, i) => (
            <HeroCard
              key={id}
              id={id}
              index={i}
              x={x}
              step={step}
              width={cardW}
              dark={isDark}
              topH={topH}
              showQuote={level < 2}
              onFocusCard={focusCard}
              onBodyLayout={onBodyLayout}
            />
          ))}
        </Animated.ScrollView>
      </Enter>

      <Enter delay={stagger(2)} style={[styles.bottom, { paddingBottom: insets.bottom + 18 }]}>
        <View style={styles.dotsRow}>
          {Platform.OS === 'web' ? (
            <PressableScale onPress={() => focusCard(Math.max(0, index - 1))} style={styles.arrow} accessibilityLabel="Предыдущий герой">
              <Icon name="back" size={18} color="#ffffff" />
            </PressableScale>
          ) : null}
          <View style={styles.dots}>
            {PERSONA_IDS.map((id, i) => (
              <Dot key={id} index={i} x={x} step={step} />
            ))}
          </View>
          {Platform.OS === 'web' ? (
            <PressableScale
              onPress={() => focusCard(Math.min(PERSONA_IDS.length - 1, index + 1))}
              style={styles.arrow}
              accessibilityLabel="Следующий герой"
            >
              <Icon name="chevron" size={18} color="#ffffff" />
            </PressableScale>
          ) : null}
        </View>
        <T variant="caption" color={alpha('#ffffff', 0.55)} center style={{ marginTop: 12, paddingHorizontal: 28 }}>
          {mode === 'stand'
            ? `Стенд ${apiBaseUrl().replace(/^https?:\/\//, '')}${standUser ? ` · ${standUser}` : ''}. Счёт и проверки — на сервере, Щит — на телефоне. Данные синтетические.`
            : 'Концепт команды nexus. Данные синтетические, всё считается на телефоне. Это не юридическая консультация.'}
        </T>
        <PressableScale onPress={changeMode} style={styles.modeLink}>
          <T variant="caption" color={alpha('#ffffff', 0.8)} center style={{ fontFamily: fonts.bold }}>
            {mode === 'stand' ? 'Выйти со стенда' : 'Сменить режим'}
          </T>
        </PressableScale>
      </Enter>
    </View>
  )
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#120b2e' },
  header: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 22 },
  brand: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  intro: { paddingHorizontal: 28, marginTop: 26, alignItems: 'center', gap: 8 },
  introCompact: { marginTop: 14, gap: 6 },
  title: { fontFamily: fonts.display, fontSize: 32, lineHeight: 38, color: '#ffffff', textAlign: 'center' },
  titleCompact: { fontSize: 26, lineHeight: 31 },
  titleTiny: { fontSize: 22, lineHeight: 27 },
  carousel: { flex: 1, justifyContent: 'center' },
  card: {
    borderRadius: 32,
    overflow: 'hidden',
    shadowColor: '#000000',
    shadowOpacity: 0.35,
    shadowRadius: 30,
    shadowOffset: { width: 0, height: 18 },
    elevation: 12,
  },
  cardTop: { alignItems: 'center', justifyContent: 'flex-end', paddingBottom: 14, overflow: 'hidden' },
  catGlow: { position: 'absolute', top: -50 },
  catRing: { alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(255,255,255,0.75)' },
  pills: { position: 'absolute', top: 14, left: 14, right: 14, flexDirection: 'row', justifyContent: 'space-between' },
  pill: { backgroundColor: 'rgba(255,255,255,0.85)', borderRadius: 999, paddingHorizontal: 10, paddingVertical: 5 },
  cardBody: { padding: 20, gap: 4 },
  name: { fontFamily: fonts.display, fontSize: 24, lineHeight: 30 },
  quote: { borderRadius: 16, padding: 12, marginTop: 10, minHeight: 68, justifyContent: 'center' },
  play: {
    marginTop: 14,
    height: 54,
    borderRadius: 18,
    overflow: 'hidden',
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
  },
  bottom: { paddingTop: 8 },
  dotsRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 18 },
  dots: { flexDirection: 'row', gap: 6, alignItems: 'center' },
  dot: { height: 8, borderRadius: 4, backgroundColor: '#ffffff' },
  modeLink: { alignSelf: 'center', paddingHorizontal: 14, paddingVertical: 8, marginTop: 2 },
  arrow: { width: 36, height: 36, borderRadius: 18, backgroundColor: 'rgba(255,255,255,0.12)', alignItems: 'center', justifyContent: 'center' },
})
