// Панель сценария поверх приложения — как «живая активность». Развёрнута: шаги, подсказка для жюри, переписка героя
// целиком (пузыри с полным текстом, «печатает…») и кнопки. Свёрнута — пилюля со статусом и «Дальше».
// Темп задаёт scenario-store: сообщения идут в темпе чтения, шаг без действия ждёт «Дальше».
// Высоту панели меряем (onLayout) — главная и вкладки отступают под неё сверху (useDockInset), а не на угаданные пиксели.
import { router } from 'expo-router'
import { type ComponentRef, useEffect, useRef } from 'react'
import { Pressable, ScrollView, StyleSheet, useWindowDimensions, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'

import { SCENARIOS } from '@/engine/content'
import type { ChatMessage } from '@/engine/types'
import {
  advance,
  CHAT_TITLE,
  revealAll,
  setExpanded,
  skipStep,
  startScenario,
  stopScenario,
  useScenario,
} from '@/store/scenario-store'
import { useUi } from '@/store/ui-store'
import { fonts } from '@/theme/tokens'
import { alpha, useTheme } from '@/theme/use-theme'

import { Icon } from './ui/icon'
import { Pulse } from './ui/kit'
import { PressableScale } from './ui/pressable-scale'
import { T } from './ui/text'
import { Enter } from '@/components/ui/enter'

const LIME = '#c8f135'
const INK = '#16171d'

/** Отступ сверху для экранов под панелью сценария: панель стоит на insets.top + 6 */
export function useDockInset(base: number) {
  const insets = useSafeAreaInsets()
  const on = useScenario((s) => s.scenarioId !== null)
  const height = useUi((u) => u.dockHeight)
  return insets.top + (on ? 6 + (height || 64) + 12 : base)
}

export function ScenarioDock() {
  const s = useScenario()
  const busy = useUi((u) => u.routeBusy)
  const insets = useSafeAreaInsets()
  const { height: screenH } = useWindowDimensions()
  const { c } = useTheme()
  const scroll = useRef<ComponentRef<typeof ScrollView>>(null)

  // Новое сообщение или «печатает…» — листаем переписку к концу
  useEffect(() => {
    const t = setTimeout(() => scroll.current?.scrollToEnd({ animated: true }), 60)
    return () => clearTimeout(t)
  }, [s.shown, s.typing, s.expanded])

  if (!s.scenarioId || busy) return null

  const scenario = SCENARIOS[s.scenarioId]
  const step = scenario.steps[s.stepIndex]
  const last = s.stepIndex >= s.stepsCount - 1
  const revealing = s.shown < s.chat.length
  // Шаг без действия: как только сообщения показаны — сразу «Дальше», не дожидаясь паузы перед окном банка
  const canGoOn = s.ready || (!revealing && !step.expect && !step.popup && !last)
  const status = canGoOn ? 'Прочитали? Нажмите «Дальше»' : (s.waiting ?? (s.typing ? 'Вам пишут…' : step.title))
  const messages = s.chat.slice(0, s.shown)
  const chatTitle = CHAT_TITLE[s.scenarioId] ?? 'Мессенджер'

  // Главная кнопка: показать оставшиеся сообщения → «Дальше». «Дальше» и для шага, который ждёт действия, —
  // так понятнее, чем «Пропустить шаг» (как на сайте)
  const primary = revealing
    ? { label: 'Показать сразу', icon: 'next', onPress: revealAll, disabled: false }
    : canGoOn
      ? { label: 'Дальше', icon: 'send', onPress: advance, disabled: false }
      : last
        ? { label: 'Сценарий пройден', icon: 'check', onPress: () => {}, disabled: true }
        : { label: 'Дальше', icon: 'next', onPress: skipStep, disabled: false }

  return (
    <Enter style={[styles.wrap, { top: insets.top + 6 }]}>
      <View
        style={[styles.card, { backgroundColor: c.night, shadowColor: c.shadow }]}
        onLayout={(e) => {
          const h = Math.round(e.nativeEvent.layout.height)
          if (h !== useUi.getState().dockHeight) useUi.getState().set({ dockHeight: h })
        }}
      >
        <Pressable
          onPress={() => setExpanded(!s.expanded)}
          style={styles.pill}
          accessibilityRole="button"
          accessibilityLabel={s.expanded ? 'Свернуть панель сценария' : 'Развернуть панель сценария'}
        >
          {s.waiting || canGoOn ? <Pulse color={c.lime} /> : <View style={[styles.dot, { backgroundColor: c.lime }]} />}
          <View style={{ flex: 1, minWidth: 0 }}>
            <T variant="caption" color={alpha('#ffffff', 0.6)} style={{ fontFamily: fonts.bold }}>
              СЦЕНАРИЙ · {s.stepIndex + 1}/{s.stepsCount}
            </T>
            <T variant="small" color="#fff" numberOfLines={1} style={{ fontFamily: fonts.semibold }}>
              {status}
            </T>
          </View>
          {s.chat.length > 0 ? (
            <PressableScale
              onPress={() => router.push('/chat')}
              style={[styles.round, { backgroundColor: alpha('#ffffff', 0.12) }]}
              accessibilityLabel="Открыть переписку"
            >
              <Icon name="chat" size={18} color="#fff" />
              {s.unread > 0 ? (
                <View style={[styles.badge, { backgroundColor: c.coral }]}>
                  <T variant="caption" color="#fff" style={{ fontFamily: fonts.bold, fontSize: 11 }}>
                    {s.unread}
                  </T>
                </View>
              ) : null}
            </PressableScale>
          ) : null}
          {!s.expanded && canGoOn ? (
            <PressableScale onPress={advance} style={[styles.round, { backgroundColor: LIME }]} accessibilityLabel="Дальше">
              <Icon name="send" size={18} color={INK} strokeWidth={2.4} />
            </PressableScale>
          ) : null}
          <Icon name={s.expanded ? 'chevronDown' : 'chevron'} size={18} color={alpha('#ffffff', 0.6)} />
        </Pressable>

        {s.expanded ? (
          <Enter kind="fade" style={styles.body}>
            <View style={styles.bars}>
              {Array.from({ length: s.stepsCount }).map((_, i) => (
                <View key={i} style={[styles.bar, { backgroundColor: i <= s.stepIndex ? c.lime : alpha('#ffffff', 0.18) }]} />
              ))}
            </View>
            <T variant="title" color="#fff">
              {step.title}
            </T>
            {step.hint ? (
              <T variant="small" color={alpha('#ffffff', 0.72)} style={{ marginTop: 2 }}>
                {step.hint.replace('следите за панелью справа', 'следите за «Что видит банк»')}
              </T>
            ) : null}

            {s.chat.length > 0 ? (
              <View style={[styles.chat, { backgroundColor: alpha('#000000', 0.22) }]}>
                <View style={styles.chatHead}>
                  <View style={styles.chatAvatar}>
                    <Icon name="chat" size={13} color="#fff" strokeWidth={2.4} />
                  </View>
                  <T variant="caption" color={alpha('#ffffff', 0.85)} style={{ fontFamily: fonts.bold, flex: 1 }} numberOfLines={1}>
                    {chatTitle}
                    {s.typing ? <T variant="caption" color={LIME}> · печатает…</T> : null}
                  </T>
                  <PressableScale onPress={() => router.push('/chat')} style={styles.chatOpen} accessibilityLabel="Открыть переписку целиком">
                    <T variant="caption" color={alpha('#ffffff', 0.7)} style={{ fontFamily: fonts.semibold }}>
                      Весь чат
                    </T>
                    <Icon name="chevron" size={13} color={alpha('#ffffff', 0.7)} />
                  </PressableScale>
                </View>
                <ScrollView
                  ref={scroll}
                  style={{ maxHeight: Math.min(280, Math.max(150, screenH * 0.28)) }}
                  contentContainerStyle={styles.chatList}
                  showsVerticalScrollIndicator={false}
                  nestedScrollEnabled
                >
                  {messages.map((m, i) => (
                    <DockMessage key={i} m={m} />
                  ))}
                  {s.typing ? <DockTyping /> : null}
                </ScrollView>
              </View>
            ) : null}

            {s.waiting ? (
              <View style={[styles.note, { backgroundColor: alpha(c.lime, 0.12) }]}>
                <Pulse color={c.lime} />
                <T variant="small" color={LIME} style={{ fontFamily: fonts.semibold, flex: 1 }}>
                  {s.waiting}
                </T>
              </View>
            ) : null}

            <View style={styles.actions}>
              <RoundButton icon="reset" label="Начать сценарий сначала" onPress={startScenario} />
              <RoundButton icon="close" label="Выйти из сценария" onPress={stopScenario} />
              <PressableScale
                onPress={primary.onPress}
                disabled={primary.disabled}
                style={[styles.primary, { backgroundColor: primary.disabled ? alpha('#ffffff', 0.12) : LIME }]}
              >
                <T variant="title" color={primary.disabled ? alpha('#ffffff', 0.6) : INK} numberOfLines={1}>
                  {primary.label}
                </T>
                <Icon name={primary.icon} size={17} color={primary.disabled ? alpha('#ffffff', 0.6) : INK} strokeWidth={2.4} />
              </PressableScale>
            </View>
          </Enter>
        ) : null}
      </View>
    </Enter>
  )
}

function DockMessage({ m }: { m: ChatMessage }) {
  if (m.sender === 'system') {
    return (
      <T variant="caption" color={alpha('#ffffff', 0.55)} center style={{ fontFamily: fonts.semibold, marginVertical: 2 }}>
        {m.text}
      </T>
    )
  }
  const mine = m.sender === 'user'
  return (
    <Enter kind="fade" style={[styles.msgRow, mine ? styles.msgRowMine : null]}>
      <View style={[styles.msg, mine ? styles.msgMine : styles.msgTheirs]}>
        <T variant="small" color={mine ? INK : '#fff'} style={styles.msgText}>
          {m.text}
        </T>
      </View>
    </Enter>
  )
}

function DockTyping() {
  return (
    <View style={[styles.msg, styles.msgTheirs, styles.typing]}>
      <Pulse color="#fff" />
      <T variant="caption" color={alpha('#ffffff', 0.75)}>
        печатает…
      </T>
    </View>
  )
}

function RoundButton({ icon, label, onPress }: { icon: string; label: string; onPress: () => void }) {
  return (
    <PressableScale onPress={onPress} style={[styles.roundBig, { backgroundColor: alpha('#ffffff', 0.12) }]} accessibilityLabel={label}>
      <Icon name={icon} size={18} color="#fff" strokeWidth={2.2} />
    </PressableScale>
  )
}

const styles = StyleSheet.create({
  wrap: { position: 'absolute', left: 12, right: 12, zIndex: 700, alignItems: 'center' },
  card: {
    width: '100%',
    maxWidth: 460,
    borderRadius: 26,
    overflow: 'hidden',
    shadowOpacity: 0.3,
    shadowRadius: 24,
    shadowOffset: { width: 0, height: 12 },
    elevation: 10,
  },
  pill: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: 14, paddingVertical: 10 },
  dot: { width: 8, height: 8, borderRadius: 4 },
  round: { width: 36, height: 36, borderRadius: 18, alignItems: 'center', justifyContent: 'center' },
  badge: { position: 'absolute', top: -3, right: -3, minWidth: 18, height: 18, borderRadius: 9, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 4 },
  body: { paddingHorizontal: 14, paddingBottom: 14 },
  bars: { flexDirection: 'row', gap: 5, marginBottom: 10 },
  bar: { flex: 1, height: 4, borderRadius: 2 },
  chat: { marginTop: 12, borderRadius: 18, overflow: 'hidden' },
  chatHead: { flexDirection: 'row', alignItems: 'center', gap: 8, paddingHorizontal: 12, paddingTop: 10, paddingBottom: 4 },
  chatAvatar: { width: 22, height: 22, borderRadius: 11, backgroundColor: '#2aabee', alignItems: 'center', justifyContent: 'center' },
  chatOpen: { flexDirection: 'row', alignItems: 'center', gap: 2, paddingVertical: 4, paddingLeft: 6 },
  chatList: { paddingHorizontal: 10, paddingTop: 6, paddingBottom: 10, gap: 6 },
  msgRow: { flexDirection: 'row' },
  msgRowMine: { justifyContent: 'flex-end' },
  msg: { maxWidth: '88%', borderRadius: 16, paddingHorizontal: 12, paddingVertical: 8 },
  msgTheirs: { backgroundColor: 'rgba(255,255,255,0.12)', borderBottomLeftRadius: 5 },
  msgMine: { backgroundColor: LIME, borderBottomRightRadius: 5 },
  msgText: { fontSize: 14.5, lineHeight: 20 },
  typing: { flexDirection: 'row', alignItems: 'center', gap: 8, alignSelf: 'flex-start' },
  note: { flexDirection: 'row', alignItems: 'center', gap: 10, borderRadius: 14, paddingHorizontal: 12, paddingVertical: 10, marginTop: 10 },
  actions: { flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 12 },
  roundBig: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center' },
  primary: { flex: 1, minWidth: 0, height: 44, borderRadius: 22, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8, paddingHorizontal: 14 },
})
