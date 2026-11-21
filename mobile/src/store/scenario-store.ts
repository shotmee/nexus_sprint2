// Проигрывание сценария героя. Порт логики сайта (frontend/src/pages/Cabinet.tsx + ScenarioPanel.tsx):
// переписка приходит по сообщению в темпе чтения → уведомление банка → окно банка → ждём решения или «Дальше».
// Переписка видна прямо в панели сценария (scenario-dock.tsx); пуш «мессенджера» приходит, только когда её не
// видно — панель свёрнута или открыт другой экран. Окна банка — нативные шторки.
// Без сети зачисления и списания шага применяет движок на телефоне; на стенде — сервер (POST /api/demo/{id}/reset
// для шага 0 и /next для следующих, как на сайте), после чего счёт перечитывается. Переписка, окна и таймеры —
// здесь же в обоих режимах: шаги берутся из того же content/scenarios, что и на сервере.
import * as Haptics from 'expo-haptics'
import { router } from 'expo-router'
import { Platform } from 'react-native'
import { create } from 'zustand'

import { api, errorText } from '@/api/client'
import { refreshAccount } from '@/bank'
import * as bank from '@/engine/bank'
import { SCENARIOS } from '@/engine/content'
import { rub } from '@/engine/format'
import type { Account, AccountSnapshot, ChatMessage, DemoStep, ScenarioPopup } from '@/engine/types'

import { isStand, useApp } from './app-store'
import { useUi } from './ui-store'

// Темп чтения: перед следующим сообщением — время, чтобы дочитать предыдущее (~18 символов в секунду), вербовщик
// в это время «печатает». Та же формула на сайте — frontend/src/components/ScenarioPanel.tsx.
export const readMs = (text: string) => Math.min(7000, Math.max(1500, text.length * 55))
const FIRST_MS = 900 // первое сообщение шага — почти сразу: предыдущее уже прочитали, раз нажали «Дальше»
const AFTER_CHAT_MAX_MS = 2500 // после последнего сообщения шага — пауза перед окном банка
export const CHAT_TITLE: Record<string, string> = { artem: 'Работа | Подработка', dima: 'Куратор', lev: 'Куплю Пушкинскую' }

type Pending = { step: number } & ({ kind: 'popup'; popup: ScenarioPopup } | { kind: 'sos'; branch: string })

interface ScenarioState {
  scenarioId: string | null
  stepIndex: number
  stepsCount: number
  chat: ChatMessage[]
  shown: number
  typing: boolean
  waiting: string | null
  popup: ScenarioPopup | null
  pending: Pending | null
  chatOpen: boolean
  unread: number
  expanded: boolean
  /** С какого сообщения в chat начинается текущий шаг */
  stepFrom: number
  /** Шаг показан и действия не ждёт — сценарий ждёт «Дальше» */
  ready: boolean
}

export const useScenario = create<ScenarioState>()(() => ({
  scenarioId: null,
  stepIndex: 0,
  stepsCount: 0,
  chat: [],
  shown: 0,
  typing: false,
  waiting: null,
  popup: null,
  pending: null,
  chatOpen: false,
  unread: 0,
  expanded: true,
  stepFrom: 0,
  ready: false,
}))

const S = () => useScenario.getState()
const set = (patch: Partial<ScenarioState>) => useScenario.setState(patch)

// ---------- таймеры ----------
let timers: ReturnType<typeof setTimeout>[] = []
let handledStep = -1
const later = (ms: number, fn: () => void) => {
  const t = setTimeout(() => {
    timers = timers.filter((x) => x !== t)
    fn()
  }, ms)
  timers.push(t)
}
const clearTimers = () => {
  timers.forEach(clearTimeout)
  timers = []
}

const haptic = (kind: 'warn' | 'ok' | 'tap') => {
  if (Platform.OS === 'web') return
  if (kind === 'warn') Haptics.notificationAsync(Haptics.NotificationFeedbackType.Warning).catch(() => {})
  else if (kind === 'ok') Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {})
  else Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light).catch(() => {})
}

export const currentStep = (): DemoStep | null => {
  const s = S()
  return s.scenarioId ? SCENARIOS[s.scenarioId]?.steps[s.stepIndex] ?? null : null
}

export const expects = (action: string) => currentStep()?.expect?.action === action

// ---------- шаги ----------
// Запросы шагов на стенд идут строго по очереди: «Пропустить» и «к финалу» могут запросить несколько шагов подряд
let serverQueue: Promise<void> = Promise.resolve()

function serverStep(scenarioId: string, personaId: string, index: number): Promise<void> {
  const run = async () => {
    if (index === 0) await api.demoReset(scenarioId)
    else await api.demoNext(scenarioId)
    await refreshAccount(personaId)
  }
  serverQueue = serverQueue.then(run, run).catch((e) => useUi.getState().notify(errorText(e)))
  return serverQueue
}

/** Переписка шага — сразу, деньги шага — движком на телефоне или сервером. Промис — когда счёт обновлён. */
function applyStep(index: number): Promise<void> {
  const s = S()
  if (!s.scenarioId) return Promise.resolve()
  const step = SCENARIOS[s.scenarioId].steps[index]
  set({ chat: [...s.chat, ...(step.chat ?? [])], stepFrom: s.chat.length, ready: false })
  const personaId = SCENARIOS[s.scenarioId].persona_id
  if (isStand()) return serverStep(s.scenarioId, personaId, index)
  useApp.getState().mutate((acc) => {
    for (const ev of step.bank_events ?? []) {
      if (ev.type === 'incoming' && ev.amount)
        bank.incoming(acc, ev.amount, ev.counterparty ?? 'Неизвестный', ev.is_new_counterparty ?? true, undefined, ev.channel ?? 'sbp')
      else if (ev.type === 'outgoing' && ev.amount)
        bank.outgoing(
          acc,
          ev.amount,
          ev.counterparty ?? 'Неизвестный',
          ev.channel ?? 'sbp',
          ev.category ?? bank.guessCategory(ev.counterparty ?? '', ev.channel ?? 'sbp'),
        )
    }
  }, personaId)
  return Promise.resolve()
}

// Пришло сообщение вербовщика. Видно в панели сценария или в открытом чате — только лёгкая вибрация; не видно —
// счётчик непрочитанных и пуш мессенджера (поверх открытого окна пуш не показываем — хватит счётчика)
function announce(text: string) {
  const cur = S()
  const ui = useUi.getState()
  const visible = cur.chatOpen || (cur.expanded && !ui.routeBusy)
  haptic('tap')
  if (visible) return
  set({ unread: cur.unread + 1 })
  if (!ui.routeBusy) ui.showPush({ app: 'chat', icon: 'chat', title: CHAT_TITLE[cur.scenarioId ?? ''] ?? 'Мессенджер', text, href: '/chat' })
}

// Сообщения появляются по одному в темпе чтения; перед сообщением вербовщика — «печатает…»
function reveal() {
  const s = S()
  if (!s.scenarioId) return
  if (s.shown < s.chat.length) {
    const msg = s.chat[s.shown]
    const prev = s.shown > s.stepFrom ? s.chat[s.shown - 1] : null
    set({ typing: msg.sender === 'recruiter' })
    later(prev ? readMs(prev.text) : FIRST_MS, () => {
      set({ shown: S().shown + 1, typing: false })
      if (msg.sender === 'recruiter') announce(msg.text)
      reveal()
    })
    return
  }
  const step = s.stepIndex
  const last = s.shown > s.stepFrom ? s.chat[s.shown - 1] : null
  later(last ? Math.min(readMs(last.text), AFTER_CHAT_MAX_MS) : 400, () => onChatShown(step))
}

/** «Показать сразу»: все сообщения шага без ожидания — для тех, кто читает быстрее */
export function revealAll() {
  const s = S()
  if (!s.scenarioId || s.shown >= s.chat.length) return
  clearTimers()
  set({ shown: s.chat.length, typing: false })
  const step = s.stepIndex
  later(300, () => onChatShown(step))
}

const WAIT_TEXT: Record<string, string> = {
  transfer: 'Откройте перевод — посмотрите, что сделает банк',
  sos: 'Пройдите шаги «Безопасного выхода»',
  event: 'Посмотрите историю до конца',
  bridge: 'Перейдите в «Старт» — мама подтвердит в своём приложении',
  pushkin: 'Откройте карту «Старт» из витрины',
  goal: 'Отложите деньги в копилку',
}
const waitFor = (expect: Record<string, unknown>) => set({ waiting: WAIT_TEXT[String(expect.action)] ?? null })

// Переписка шага показана → уведомление банка → окно → ждём решения, действия или «Дальше»
function onChatShown(stepIndex: number) {
  const s = S()
  if (!s.scenarioId || handledStep === stepIndex || s.stepIndex !== stepIndex) return
  handledStep = stepIndex
  const step = SCENARIOS[s.scenarioId].steps[stepIndex]
  const last = stepIndex >= s.stepsCount - 1

  const ev = (step.bank_events ?? []).find((e) => e.amount)
  if (ev?.amount && !useUi.getState().routeBusy) {
    const incoming = ev.type === 'incoming'
    const acc = useApp.getState().accounts[SCENARIOS[s.scenarioId].persona_id]
    const flagged = incoming && acc.transactions.some((t) => t.flagged && !t.frozen && t.amount === ev.amount)
    useUi.getState().showPush({
      app: 'bank',
      icon: incoming ? 'plus' : 'bag',
      title: (incoming ? '+' : '−') + rub(ev.amount),
      text: incoming
        ? `Пополнение от «${ev.counterparty}»${flagged ? ' · отправитель вам незнаком' : ''}`
        : `Оплата: ${ev.counterparty}`,
      tone: flagged ? 'danger' : 'default',
    })
    haptic(flagged ? 'warn' : 'tap')
  }

  later(ev ? 1400 : 300, () => {
    if (step.popup) {
      set({ pending: { step: stepIndex, kind: 'popup', popup: step.popup } })
      if (step.popup.type !== 'done') set({ waiting: 'Решение — в окне банка' })
    } else if (step.expect?.action === 'sos') {
      set({ pending: { step: stepIndex, kind: 'sos', branch: String(step.expect.branch ?? 'A') } })
      waitFor(step.expect)
    } else if (step.expect) {
      waitFor(step.expect)
    } else if (!last) {
      set({ ready: true }) // сам дальше не идём: «Дальше» — когда прочитали
    }
    flush()
  })
}

/** Окно сценария ждёт, пока закроются другие окна и сторис */
export function flush() {
  const s = S()
  if (!s.pending || useUi.getState().routeBusy || s.popup) return
  const p = s.pending
  set({ pending: null })
  if (p.step !== s.stepIndex) return
  useUi.getState().hidePush() // окно банка важнее уведомления
  if (p.kind === 'popup') {
    set({ popup: p.popup })
    router.push('/window')
  } else {
    router.push({ pathname: '/sos', params: { branch: p.branch } })
  }
}

// ---------- прогресс прохода (без сети; на стенде то же делает сервер, services/demo.py) ----------
const clone = <T,>(v: T): T => JSON.parse(JSON.stringify(v))
const snapshot = (acc: Account): AccountSnapshot =>
  clone({
    persona: acc.persona,
    transactions: acc.transactions,
    outgoingPausedUntil: acc.outgoingPausedUntil,
    lastIntercept: acc.lastIntercept,
    goals: acc.goals,
    evidence: acc.evidence,
  })

/** «Пройти заново»: счёт — к снимку перед прошлым проходом, опыт и пройденные истории остаются; новый снимок. */
function beginLocalRun(scenarioId: string, personaId: string) {
  useApp.getState().mutate((acc) => {
    const prev = acc.scenarios?.[scenarioId]
    if (prev?.before) Object.assign(acc, clone(prev.before))
    acc.scenarios = { ...(acc.scenarios ?? {}), [scenarioId]: { before: snapshot(acc), completed: false } }
  }, personaId)
}

/** Сценарий дошёл до финала: отметка «пройден» остаётся в счёте героя. */
function markCompleted(scenarioId: string, personaId: string) {
  if (isStand()) return // на стенде отметку ставит сервер, счёт перечитывается после шага
  useApp.getState().mutate((acc) => {
    const run = acc.scenarios?.[scenarioId]
    if (run) run.completed = true
    const key = `scenario:${scenarioId}`
    if (!acc.done.includes(key)) acc.done.push(key)
  }, personaId)
}

// ---------- управление ----------
export function startScenario() {
  const personaId = useApp.getState().personaId
  if (!personaId || !SCENARIOS[personaId]) return
  clearTimers()
  handledStep = -1
  // Деньги прошлого прохода откатываются, опыт и уровни остаются. На стенде — /api/demo/{id}/reset
  if (!isStand()) beginLocalRun(personaId, personaId)
  set({
    scenarioId: personaId,
    stepIndex: 0,
    stepsCount: SCENARIOS[personaId].steps.length,
    chat: [],
    shown: 0,
    typing: false,
    waiting: null,
    popup: null,
    pending: null,
    unread: 0,
    expanded: true,
    stepFrom: 0,
    ready: false,
  })
  applyStep(0).then(() => S().scenarioId === personaId && reveal())
}

export function advance() {
  const s = S()
  if (!s.scenarioId) return
  set({ waiting: null, pending: null, ready: false })
  if (s.stepIndex >= s.stepsCount - 1) return
  const id = s.scenarioId
  const next = s.stepIndex + 1
  set({ stepIndex: next })
  applyStep(next).then(() => S().scenarioId === id && reveal())
  if (next >= s.stepsCount - 1) markCompleted(id, SCENARIOS[id].persona_id)
}

/** «Пропустить шаг» */
export function skipStep() {
  set({ popup: null, pending: null, waiting: null })
  useUi.getState().hidePush()
  advance()
}

/** Правильное решение раньше времени — сразу к финалу */
export function finishScenario() {
  const s = S()
  if (!s.scenarioId) return
  set({ pending: null, popup: null })
  let i = s.stepIndex
  let applied: Promise<void> = Promise.resolve()
  while (i < s.stepsCount - 1) {
    i += 1
    set({ stepIndex: i })
    applied = applyStep(i)
  }
  set({ waiting: null })
  const id = s.scenarioId
  applied.then(() => S().scenarioId === id && reveal())
  markCompleted(id, SCENARIOS[id].persona_id) // дошли до финала раньше — сценарий тоже пройден
}

export function stopScenario() {
  clearTimers()
  handledStep = -1
  set({ scenarioId: null, chat: [], shown: 0, typing: false, waiting: null, popup: null, pending: null, unread: 0, stepFrom: 0, ready: false })
}

/** Окно банка закрыли без решения */
export function closePopup() {
  const s = S()
  const step = currentStep()
  const wasDone = s.popup?.type === 'done'
  set({ popup: null })
  if (!step || wasDone) return set({ waiting: null })
  if (step.expect?.action === 'sos') set({ pending: { step: s.stepIndex, kind: 'sos', branch: String(step.expect.branch ?? 'A') } })
  if (step.expect) waitFor(step.expect)
  else later(600, () => S().scenarioId && advance())
}

/** Открыть окно банка вне сценария (переход в «Старт», витрина «Пушкинской карты») */
export function openWindow(popup: ScenarioPopup) {
  set({ popup })
  router.push('/window')
}

/** Окно банка закрыто действием (переход в перевод, «Безопасный выход» и т. п.) */
export const consumePopup = () => set({ popup: null })

export const setChatOpen = (open: boolean) => set(open ? { chatOpen: true, unread: 0 } : { chatOpen: false })
// Развернули панель — переписка снова на виду, непрочитанных нет
export const setExpanded = (expanded: boolean) => set(expanded ? { expanded, unread: 0 } : { expanded })

// ---------- события из экранов ----------
export function onTransferIntercepted() {
  if (S().scenarioId && expects('transfer')) advance()
}
export function onSafeExitComplete() {
  if (S().scenarioId) finishScenario()
}
export function onStoryFinished() {
  if (S().scenarioId && expects('event')) advance()
}
export function onChannelAction(action: 'bridge' | 'pushkin' | 'goal') {
  if (S().scenarioId && expects(action)) advance()
}
export const lastRecruiterMessage = () =>
  [...S().chat.slice(0, S().shown)].reverse().find((m) => m.sender === 'recruiter')?.text ?? ''
