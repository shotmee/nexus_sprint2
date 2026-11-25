import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, Navigate, useParams } from 'react-router-dom'

import { api, openSession } from '../api/client'
import type {
  AvatarState,
  DemoState,
  Goal,
  InterceptAction,
  Lesson,
  LiveRisk,
  OperationResponse,
  Persona,
  Progress,
  Quest,
  ScenarioPopup,
  SosBranch,
  Transaction,
  TransferResponse,
} from '../api/types'
import { PayModal, TopUpModal, TransferModal } from '../components/ActionModals'
import AccountSwitcher from '../components/AccountSwitcher'
import Avatar from '../components/Avatar'
import AvatarModal from '../components/AvatarModal'
import PersonaAvatar, { isCustomAvatar } from '../components/PersonaAvatar'
import Assistant, { type Ask, type Nudge } from '../components/Assistant'
import { emotionFor, playFor, Snezha, SnezhaLoader, type SnezhaEmotion } from '../components/Snezha'
import BankSees from '../components/BankSees'
import DemoMetrics from '../components/DemoMetrics'
import { BirthdayWindow, BridgeWindow, GoalsModal, GoalWindow, PushkinWindow } from '../components/ChannelWindows'
import Icon from '../components/Icon'
import Logo from '../components/Logo'
import ProfileModal from '../components/ProfileModal'
import QuestModal from '../components/QuestModal'
import { AfterCancelModal, InterceptModal, ShieldModal, SosModal } from '../components/SafetyModals'
import ScenarioPanel from '../components/ScenarioPanel'
import { Push, type PushData, ScenarioWindow } from '../components/ScenarioPopups'
import Spending from '../components/Spending'
import FrequentRecipients from '../components/FrequentRecipients'
import Tour, { markTourSeen, tourSeen } from '../components/Tour'
import { CardDesignModal, findCardDesign, loadCardDesign, saveCardDesign } from '../components/CardDesigns'
import { STORY_INK } from '../components/StoryArt'
import ThemeToggle from '../components/ThemeToggle'
import { StoriesRow, StoryViewer } from '../components/Stories'
import { CARD_GRADIENT, greeting, heroCards, rub } from '../lib'

// Мягкие «сияния» поверх градиента карты в герой-зоне
const HERO_GLOW =
  'radial-gradient(45% 80% at 5% 100%, rgb(255 255 255 / 0.14) 0%, transparent 70%), radial-gradient(35% 60% at 55% 70%, rgb(46 197 255 / 0.22) 0%, transparent 70%)'

type ModalState =
  | { kind: 'topup' }
  | { kind: 'pay' }
  | { kind: 'transfer'; prefill?: { to?: string; amount?: number } }
  | { kind: 'intercept'; result: TransferResponse; to: string; amount: number }
  | { kind: 'after_cancel'; amount: number; from: string }
  | { kind: 'sos'; branch?: SosBranch['id'] }
  | { kind: 'shield'; text?: string }
  | { kind: 'profile' }
  | { kind: 'avatar' }
  | { kind: 'quest' }
  | { kind: 'goals' }
  | null

// Что сценарий покажет, как только экран освободится (закроются окна и сторис)
// step — номер шага: если сценарий ушёл дальше, устаревшее окно не показываем
type Pending = { step: number } & ({ kind: 'popup'; popup: ScenarioPopup } | { kind: 'sos'; branch: SosBranch['id'] })

const PERSONA_IDS = ['artem', 'dima', 'katya', 'sonya', 'lev']

export default function Cabinet() {
  const { personaId = '' } = useParams()
  const [persona, setPersona] = useState<Persona | null>(null)
  const [txs, setTxs] = useState<Transaction[]>([])
  const [goals, setGoals] = useState<Goal[]>([])
  const [live, setLive] = useState<LiveRisk | null>(null)
  const [modal, setModal] = useState<ModalState>(null)
  const [switching, setSwitching] = useState(false)
  // Тур по ЛК: при первом входе героя в этом браузере предлагаем показать, что где; флаг — в браузере, на сервер не уходит
  const [tourAsk, setTourAsk] = useState(false)
  const [tourOn, setTourOn] = useState(false)
  useEffect(() => {
    if (!personaId || tourSeen(personaId)) return
    const t = window.setTimeout(() => setTourAsk(true), 900)
    return () => window.clearTimeout(t)
  }, [personaId])
  const closeTour = () => {
    setTourAsk(false)
    setTourOn(false)
    markTourSeen(personaId)
  }
  // Шапка прилипает к верху: в самом верху — прозрачная на градиенте, как только страницу сдвинули — светлая
  const heroRef = useRef<HTMLElement>(null)
  // Дизайн карты «Старт» (id из CARD_DESIGNS): выбирается кнопкой «Дизайн карты», хранится в браузере у каждого героя
  const [cardDesign, setCardDesign] = useState<string | null>(null)
  const [designOpen, setDesignOpen] = useState(false)
  useEffect(() => setCardDesign(loadCardDesign(personaId ?? '')), [personaId])
  const [pastHero, setPastHero] = useState(false)
  useEffect(() => {
    const onScroll = () => setPastHero(window.scrollY > 8)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])
  const [scenario, setScenario] = useState<DemoState | null>(null)
  // Реплика Снежи и вопрос к ней помнят, для какого героя они: при смене героя чужие не показываем
  const [nudge, setNudge] = useState<(Nudge & { pid: string }) | null>(null)
  const [assistantRun, setAssistantRun] = useState(0)
  // Тост; emotion — Снежа рядом (новый предмет аватара — радость)
  const [toast, setToast] = useState<{ text: string; emotion?: SnezhaEmotion } | null>(null)
  const [stories, setStories] = useState<Lesson[]>([])
  const [story, setStory] = useState<number | null>(null)
  const [progress, setProgress] = useState<Progress>({ xp: 0, level: 1, done: [], gained: 0 })
  const progressSeen = useRef<{ pid: string; xp: number; level: number } | null>(null) // последний показанный прогресс
  const goalsSeen = useRef<{ pid: string; saved: Record<string, number> } | null>(null) // для «Цель собрана!»
  const [queued, setQueued] = useState<{ text: string; emotion: SnezhaEmotion } | null>(null)
  const [avatar, setAvatar] = useState<AvatarState | null>(null)
  const avatarSeen = useRef<{ personaId: string; unlocked: string[] } | null>(null) // что уже было открыто — для «новый предмет»
  const seenFlagged = useRef<Set<string> | null>(null)
  const [quest, setQuest] = useState<Quest | null>(null)
  const [ask, setAsk] = useState<(Ask & { pid: string }) | null>(null)
  // ---- проигрывание сценария ----
  const [popup, setPopup] = useState<ScenarioPopup | null>(null)
  const [pending, setPending] = useState<Pending | null>(null)
  const [push, setPush] = useState<PushData | null>(null)
  const [waiting, setWaiting] = useState<string | null>(null)
  // Шаг показан и действия не ждёт — сценарий ждёт «Дальше» (раньше сам шёл дальше через 1,6 с — не успевали читать)
  const [ready, setReady] = useState(false)
  const handledStep = useRef(-1) // шаг, для которого уже показали уведомления и окно
  const scenarioOn = useRef(false)

  // Аватар (внутренний план команды, 1.8): после урока, квеста или нового XP открываются предметы — сообщаем о новых
  const doneKey = progress.done.join(',')
  useEffect(() => {
    let alive = true
    openSession(personaId)
      .then(() => api.avatar(personaId))
      .then((a) => {
        if (!alive) return
        const seen = avatarSeen.current
        if (seen && seen.personaId === personaId) {
          const gender = a.selected.gender
          const fresh = a.categories.flatMap((c) => c.items)
            .filter((i) => a.unlocked.includes(i.id) && !seen.unlocked.includes(i.id) && (!i.gender || i.gender === gender))
          if (fresh.length) {
            const item = { text: `Для аватара открыто — ${fresh.map((i) => `«${i.title}»`).join(', ')}`, emotion: emotionFor('avatar_item') }
            setToast(item)
            window.setTimeout(() => setToast((t) => (t === item ? null : t)), 4500)
          }
        }
        avatarSeen.current = { personaId, unlocked: a.unlocked }
        setAvatar(a)
      })
      .catch(() => {})
    return () => {
      alive = false
    }
  }, [personaId, doneKey, progress.xp])

  const say = useCallback((text: string, suggestions?: string[]) => {
    setNudge({ id: Date.now() + Math.random(), text, suggestions, pid: personaId })
  }, [personaId])

  // Тост; emotion — Снежа рядом. Ошибки — грустная Снежа (fail)
  const notify = (text: string, emotion?: SnezhaEmotion) => {
    const item = { text, emotion }
    setToast(item)
    window.setTimeout(() => setToast((t) => (t === item ? null : t)), emotion ? 4500 : 3500)
  }
  const fail = (text: string) => notify(text, emotionFor('error'))

  const refresh = useCallback(async () => {
    await openSession(personaId) // данные героя — только с его сессией (Б5); в той же вкладке запрос не повторяется
    const [p, t, l, pr, g] = await Promise.all([
      api.persona(personaId).catch(() => null),
      api.transactions(personaId),
      api.liveRisk(personaId),
      api.getProgress(personaId).catch(() => ({ xp: 0, level: 1, done: [], gained: 0 })),
      api.goals(personaId).catch(() => [] as Goal[]),
    ])
    // Первая загрузка героя — точка отсчёта: награды показываем только за то, что случилось при нас
    if (progressSeen.current?.pid !== personaId) progressSeen.current = { pid: personaId, xp: pr.xp, level: pr.level }
    if (goalsSeen.current?.pid !== personaId) goalsSeen.current = { pid: personaId, saved: Object.fromEntries(g.map((x) => [x.id, x.saved])) }
    setProgress(pr)
    setGoals(g)
    setPersona(p)
    setTxs(t)
    setLive(l)

    // Этап 1 алгоритма: новое подозрительное зачисление — ассистент пишет сам
    const flagged = t.filter((x) => x.flagged && !x.frozen)
    if (seenFlagged.current && !scenarioOn.current) {
      const fresh = flagged.find((x) => !seenFlagged.current!.has(x.id))
      if (fresh) {
        say(
          `Вам пришло ${rub(fresh.amount)} от «${fresh.counterparty}». Это необычно для вашего счёта:\n— ` +
            l.signals.slice(0, 3).join('\n— ') +
            '\n\nПожалуйста, не переводите эти деньги дальше — даже «обратно», если попросят. Если вам предложили за это процент, это вербовка в дропы.',
          ['Мне пришли чужие деньги', 'Почему нельзя вернуть самому?', 'Что такое дроп?'],
        )
      }
    }
    seenFlagged.current = new Set(flagged.map((x) => x.id))
  }, [personaId, say])

  useEffect(() => {
    seenFlagged.current = null
    setScenario(null)
    refresh()
  }, [refresh])

  useEffect(() => {
    scenarioOn.current = scenario !== null
  }, [scenario])

  // Награды: новый уровень — праздник (события level_up), XP вне истории и квеста — радость (xp_gained);
  // собранная цель копилки — праздник (goal_reached). В истории и квесте свои экраны наград — тост ждёт, пока их закроют
  useEffect(() => {
    const seen = progressSeen.current
    if (!seen || seen.pid !== personaId) return
    if (progress.level > seen.level) setQueued({ text: `Новый уровень — ${progress.level}!`, emotion: emotionFor('level_up') })
    else if (progress.xp > seen.xp) setQueued({ text: `+${progress.xp - seen.xp} XP`, emotion: emotionFor('xp_gained') })
    progressSeen.current = { pid: personaId, xp: progress.xp, level: progress.level }
  }, [progress.xp, progress.level, personaId])
  useEffect(() => {
    const seen = goalsSeen.current
    if (!seen || seen.pid !== personaId) return
    const done = goals.find((g) => g.saved >= g.target && (seen.saved[g.id] ?? 0) < g.target)
    if (done) setQueued({ text: `Цель «${done.title}» собрана!`, emotion: emotionFor('goal_reached') })
    goalsSeen.current = { pid: personaId, saved: Object.fromEntries(goals.map((x) => [x.id, x.saved])) }
  }, [goals, personaId])
  const viewerOpen = story !== null || modal?.kind === 'quest'
  useEffect(() => {
    if (!queued || viewerOpen) return
    notify(queued.text, queued.emotion)
    setQueued(null)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [queued, viewerOpen])

  // Открытие «Безопасного выхода» — знаменатель конверсии «Я влип» → действие (docs/business/metrics.md)
  const sosOpen = modal?.kind === 'sos'
  useEffect(() => {
    if (sosOpen) api.metricEvent(personaId, 'safe_exit_opened').catch(() => {})
  }, [sosOpen, personaId])

  // Пока идёт сценарий, «Что видит банк» получает риск с сервера потоком (SSE) — в том числе после
  // действий в другой вкладке. Пропал поток — панель всё равно обновится после каждого действия.
  const streaming = scenario !== null
  useEffect(() => {
    if (!streaming || typeof EventSource === 'undefined') return
    const es = new EventSource(`/api/demo/${personaId}/stream`)
    es.onmessage = (e) => {
      try {
        setLive((JSON.parse(e.data) as DemoState).risk)
      } catch {
        // повреждённое событие пропускаем — следующее придёт целиком
      }
    }
    return () => es.close()
  }, [streaming, personaId])

  // Окно сценария ждёт, пока пользователь закроет текущее окно или сторис
  useEffect(() => {
    if (!pending || modal || story !== null || popup) return
    if (pending.step !== scenario?.step_index) return setPending(null)
    if (pending.kind === 'popup') setPopup(pending.popup)
    else setModal({ kind: 'sos', branch: pending.branch })
    setPending(null)
  }, [pending, modal, story, popup, scenario?.step_index])

  useEffect(() => {
    api.quest('drop_job').then(setQuest).catch(() => null)
  }, [])

  useEffect(() => {
    api.lessons().then((list) => {
      setStories(list)
      // Прямая ссылка на историю: /u/artem?story=2
      const k = Number(new URLSearchParams(window.location.search).get('story'))
      if (new URLSearchParams(window.location.search).has('story') && list[k]) setStory(k)
    })
  }, [])

  if (!PERSONA_IDS.includes(personaId)) return <Navigate to="/" replace />

  // ---------- Операции ----------
  const onTopUp = async (r: OperationResponse) => {
    setModal(null)
    notify(r.status === 'flagged' ? `Зачислено ${rub(r.transaction!.amount)} — от незнакомого человека, не тратьте и не переводите` : `Зачислено ${rub(r.transaction!.amount)}`)
    await refresh()
  }

  const onPay = async (r: OperationResponse) => {
    setModal(null)
    notify(`Оплачено: ${r.transaction!.counterparty}, ${rub(r.transaction!.amount)}`)
    await refresh()
  }

  const onTransfer = async (r: TransferResponse, to: string, amount: number) => {
    if (r.status === 'intercepted') {
      setModal({ kind: 'intercept', result: r, to, amount })
      if (scenarioOn.current && scenario?.step.expect?.action === 'transfer') advance()
      say(
        'Банк остановил этот перевод, а я объясню, что происходит. Похоже, вам пришли чужие деньги, и их просят переслать дальше — это классическая схема с дропами. Ничего страшного ещё не произошло: можно отменить перевод и спокойно вернуть деньги через банк.',
        ['Открыть «Безопасный выход»', 'Что мне грозит?', 'Как устроен алгоритм?'],
      )
    } else {
      setModal(null)
      notify(`Переведено ${rub(amount)} → ${to}`)
    }
    await refresh()
  }

  const lastRecruiterMessage = () =>
    [...(scenario?.chat_history ?? [])].reverse().find((m) => m.sender === 'recruiter')?.text ?? ''

  const onIntercept = async (action: InterceptAction) => {
    if (modal?.kind !== 'intercept') return
    // Перевод не ушёл — это отмена после перехвата (метрика docs/business/metrics.md)
    if (action === 'cancel' || action === 'call_bank' || action === 'offered_job') {
      api.metricEvent(personaId, 'intercept_cancelled', action).catch(() => {})
    }
    if (action === 'cancel') {
      // Новый экран: после отмены — статус чужих денег и одно главное действие. ?intercept=v1 — прежнее поведение
      const legacy = new URLSearchParams(window.location.search).get('intercept') === 'v1'
      if (!legacy && incomingTx) {
        setModal({ kind: 'after_cancel', amount: incomingTx.amount, from: incomingTx.counterparty })
      } else {
        setModal(null)
        notify('Перевод отменён')
      }
    } else if (action === 'offered_job') {
      setModal({ kind: 'sos', branch: 'A' })
    } else if (action === 'call_bank') {
      // 19% в опросе предпочли бы звонок банка (n = 231). В реальном приложении — звонок в поддержку с контекстом перехвата.
      setModal(null)
      notify('Перевод не отправлен. Соединяем с банком — в демо звонок не совершается')
    } else if (action === 'check_message') {
      setModal({ kind: 'shield', text: lastRecruiterMessage() })
    } else {
      const { to, amount } = modal
      try {
        await api.transfer(personaId, to, amount, true)
        notify(`Переведено ${rub(amount)} → ${to}`)
      } catch (e) {
        fail((e as Error).message)
      }
      setModal(null)
    }
    await refresh()
  }

  // ---------- Сценарий ----------
  const clearFlow = () => {
    setPopup(null)
    setPending(null)
    setWaiting(null)
    setReady(false)
    setPush(null)
  }

  const startScenario = async () => {
    seenFlagged.current = null
    handledStep.current = -1
    clearFlow()
    setModal(null)
    setNudge(null)
    setAssistantRun((n) => n + 1) // «Сначала»: реплики ассистента из прошлого прохода не остаются на экране
    setScenario(await api.demoReset(personaId))
    await refresh()
  }

  const advance = async () => {
    setWaiting(null)
    setPending(null)
    setReady(false)
    setScenario(await api.demoNext(personaId))
    await refresh()
  }

  // Правильное решение раньше времени (вернули деньги, прошли «Безопасный выход») — сразу к финалу
  const finishScenario = async () => {
    if (!scenario) return
    setPending(null)
    setPopup(null)
    let s = scenario
    while (s.step_index < s.steps_count - 1) s = await api.demoNext(personaId)
    setWaiting(null)
    setReady(false)
    setScenario(s)
    await refresh()
  }

  const waitFor = (expect: Record<string, unknown>) => {
    if (expect.action === 'transfer') setWaiting('Откройте перевод — посмотрите, что сделает банк')
    else if (expect.action === 'sos') setWaiting('Пройдите шаги «Безопасного выхода»')
    else if (expect.action === 'event') setWaiting('Посмотрите историю до конца')
    else if (expect.action === 'bridge') setWaiting('Перейдите в «Старт» — мама подтвердит в своём приложении')
    else if (expect.action === 'pushkin') setWaiting('Откройте карту «Старт» из витрины')
    else if (expect.action === 'goal') setWaiting('Отложите деньги в копилку')
  }

  // Переписка шага показана → уведомление банка → окно → ждём решения, действия или «Дальше»
  const onChatShown = (stepIndex: number) => {
    if (!scenario || handledStep.current === stepIndex || scenario.step_index !== stepIndex) return
    handledStep.current = stepIndex
    const step = scenario.step
    const last = scenario.step_index >= scenario.steps_count - 1

    const ev = step.bank_events.find((e) => e.amount)
    if (ev) {
      const incoming = ev.type === 'incoming'
      const flagged = incoming && txs.some((t) => t.flagged && !t.frozen && t.amount === ev.amount)
      setPush({
        id: Date.now(),
        icon: incoming ? 'plus' : 'bag',
        title: (incoming ? '+' : '−') + rub(ev.amount!),
        text: incoming
          ? 'Пополнение от «' + ev.counterparty + '»' + (flagged ? ' · отправитель вам незнаком' : '')
          : 'Оплата: ' + ev.counterparty,
        tone: flagged ? 'danger' : 'default',
      })
    }

    window.setTimeout(() => {
      if (step.popup) {
        setPending({ step: stepIndex, kind: 'popup', popup: step.popup })
        if (step.popup.type !== 'done') setWaiting('Решение — в окне банка')
      } else if (step.expect?.action === 'sos') {
        setPending({ step: stepIndex, kind: 'sos', branch: (step.expect.branch as SosBranch['id']) ?? 'A' })
        waitFor(step.expect)
      } else if (step.expect) {
        waitFor(step.expect)
      } else if (!last) {
        setReady(true)
      }
    }, ev ? 1400 : 300)
  }

  const closePopup = () => {
    const step = scenario?.step
    const wasDone = popup?.type === 'done'
    setPopup(null)
    if (!step || wasDone) return setWaiting(null)
    if (step.expect?.action === 'sos')
      setPending({ step: scenario!.step_index, kind: 'sos', branch: (step.expect.branch as SosBranch['id']) ?? 'A' })
    if (step.expect) waitFor(step.expect)
    else window.setTimeout(() => scenarioOn.current && advance(), 600)
  }

  const nextStep = async () => {
    clearFlow()
    await advance()
  }

  const openLesson = async (type: string) => {
    const { lesson } = await api.event(personaId, type)
    const index = stories.findIndex((s) => s.id === lesson?.id)
    if (index >= 0) setStory(index)
  }

  const finishStory = async (lesson: Lesson) => {
    const r = await api.progress(personaId, { lesson_id: lesson.id })
    setProgress(r)
    if (scenarioOn.current && scenario?.step.expect?.action === 'event') advance()
    return r.gained
  }

  const finishQuest = async (good: boolean) => {
    if (!good) return 0
    const r = await api.progress(personaId, { quest_id: 'drop_job' })
    setProgress(r)
    return r.gained
  }

  const incomingTx =
    [...txs].reverse().find((t) => t.direction === 'in' && (t.flagged || t.is_new_counterparty) && !t.frozen) ?? null

  const popupActions = {
    returnFunds: async () => {
      setPopup(null)
      if (incomingTx) {
        const r = await api.returnFunds(personaId, incomingTx.id)
        notify('Заморожено ' + rub(r.frozen_amount) + ' — банк вернёт деньги отправителю')
        setProgress(await api.progress(personaId, { action: 'safe_exit' }))
      }
      await finishScenario()
    },
    openTransfer: () => {
      setPopup(null)
      const e = scenario?.step.expect
      setModal({
        kind: 'transfer',
        prefill: e?.action === 'transfer' ? { to: String(e.to), amount: Number(e.amount) } : undefined,
      })
    },
    openShield: () => {
      setPopup(null)
      setModal({ kind: 'shield', text: lastRecruiterMessage() })
    },
    openSos: (branch?: 'A' | 'B') => {
      setPopup(null)
      setModal({ kind: 'sos', branch })
    },
    askBit: (question: string) => {
      closePopup()
      setAsk({ id: Date.now(), text: question, pid: personaId })
    },
    openLesson: () => {
      setPopup(null)
      const e = scenario?.step.expect
      if (e?.action === 'event') openLesson(String(e.type))
    },
    openQuest: () => {
      setPopup(null)
      setWaiting(null)
      setModal({ kind: 'quest' })
    },
    close: closePopup,
  }

  // ---------- Каналы роста: мост, «Пушкинская карта», копилка ----------
  const stepExpects = (action: string) => scenarioOn.current && scenario?.step.expect?.action === action

  const migrateBridge = async () => {
    const r = await api.bridge(personaId, true)
    setPopup(null)
    notify(r.message)
    await refresh()
    if (stepExpects('bridge')) await advance()
  }

  const activatePushkin = async () => {
    const r = await api.pushkinActivate(personaId)
    setPopup(null)
    notify(r.message)
    await refresh()
    if (stepExpects('pushkin')) await advance()
  }

  const goalPlan = () => {
    const e = scenario?.step.expect
    const title = e?.action === 'goal' ? String(e.goal) : goals[0]?.title ?? 'Моя цель'
    return {
      title,
      target: e?.action === 'goal' ? Number(e.target) : goals[0]?.target ?? 5000,
      amount: e?.action === 'goal' ? Number(e.amount) : 500,
      goal: goals.find((g) => g.title === title) ?? null,
    }
  }

  const depositToGoal = async () => {
    const plan = goalPlan()
    try {
      const goal = plan.goal ?? (await api.createGoal(personaId, plan.title, plan.target))
      const r = await api.depositGoal(personaId, goal.id, plan.amount)
      setPopup(null)
      notify(r.message, emotionFor('goal_deposit'))
      await refresh()
      if (stepExpects('goal')) await advance()
    } catch (e) {
      fail((e as Error).message)
    }
  }

  const onAssistantAction = (action: string) => {
    if (action === 'open_sos') setModal({ kind: 'sos' })
    if (action === 'open_shield') setModal({ kind: 'shield', text: lastRecruiterMessage() })
    if (action === 'open_quest') setModal({ kind: 'quest' })
  }

  const resetAccount = async () => {
    // Прогресс героя сохраняется между входами — сброс стирает его, поэтому спрашиваем
    if (!window.confirm('Сбросить аккаунт? Счёт, опыт, пройденные истории и сценарий вернутся к началу.')) return
    await api.resetPersona(personaId)
    clearFlow()
    setScenario(null)
    seenFlagged.current = null
    notify('Аккаунт сброшен к исходному состоянию')
    await refresh()
  }

  if (!persona) {
    return <SnezhaLoader text="Загружаем кабинет…" />
  }

  const frozen = txs.filter((t) => t.frozen).reduce((s, t) => s + t.amount, 0)
  const suspicious = txs.filter((t) => t.flagged && !t.frozen).reduce((s, t) => s + t.amount, 0)
  const xp = progress.xp
  const done = new Set(progress.done)
  const storiesDone = stories.filter((s) => done.has(`lesson:${s.id}`)).length

  const tiles = [
    { icon: 'plus', title: 'Пополнить', sub: 'От родителей или друга', onClick: () => setModal({ kind: 'topup' }) },
    { icon: 'send', title: 'Перевести', sub: 'Своим или по номеру', onClick: () => setModal({ kind: 'transfer' }) },
    { icon: 'bag', title: 'Оплатить', sub: 'Одежда, еда, кино', onClick: () => setModal({ kind: 'pay' }) },
    { icon: 'lifebuoy', title: 'Я влип — что делать?', sub: 'Безопасный выход, шаги', onClick: () => setModal({ kind: 'sos' }), accent: true },
  ]
  // Карты героя: основная крупно, остальные полосой под ней (у Льва после «Открыть карту „Старт“» — ещё «Пушкинская»)
  const [mainCard, ...moreCards] = heroCards(persona)
  // Дизайны с барсом — у карты «Старт»; у «Детского банка» и «Пушкинской» остаётся их градиент
  const design = mainCard.kind === 'start' ? findCardDesign(cardDesign) : null
  const heroBg = design?.hero ?? CARD_GRADIENT[mainCard.kind]
  const mainGoal = goals[0]

  return (
    <div className={`min-h-screen transition-[padding] ${scenario ? 'sm:pr-[420px]' : ''}`}>
      {/* ---------- Шапка: прилипает к верху. Над герой-зоной — прозрачная, ниже — светлая с размытием ---------- */}
      <header className={`sticky top-0 z-20 transition-colors duration-300 ${pastHero ? 'border-b border-line bg-page/85 text-ink backdrop-blur' : 'border-b border-white/15 bg-white/10 text-white backdrop-blur'}`}>
          <div className="mx-auto flex max-w-[1180px] items-center gap-2 px-3 py-3.5 sm:gap-3 sm:px-8">
            {/* На телефоне — только знак: шапка должна помещаться в 320 px, иначе страница шире экрана и окна обрезаются */}
            <Link to="/" aria-label="Старт — на главную"><Logo size={34} wordmarkClassName="hidden sm:inline" /></Link>
            <ThemeToggle className={pastHero ? 'text-muted' : 'bg-white/15 text-white hover:bg-white/25'} />
            <button className={`hidden size-10 place-items-center rounded-full transition sm:grid ${pastHero ? 'text-muted hover:bg-line' : 'bg-white/15 text-white hover:bg-white/25'}`} onClick={() => { setTourAsk(false); setTourOn(true) }} title="Как тут всё устроено" aria-label="Показать тур по кабинету">
              <Icon name="help" size={17} />
            </button>
            <button className={`hidden size-10 place-items-center rounded-full transition sm:grid ${pastHero ? 'text-muted hover:bg-line' : 'bg-white/15 text-white hover:bg-white/25'}`} onClick={resetAccount} title="Сбросить аккаунт: счёт, опыт и сценарий — к началу" aria-label="Сбросить аккаунт">
              <Icon name="reset" size={16} />
            </button>
            <div className="ml-auto flex min-w-0 items-center gap-1.5 sm:gap-3">
              {!scenario && (
                <button className={`btn px-3 py-2.5 text-sm sm:px-4 ${pastHero ? 'btn-primary' : 'bg-white text-brand hover:bg-white/90'}`} onClick={startScenario} aria-label="Проиграть сценарий">
                  <Icon name="play" size={16} />{' '}
                  <span className="hidden sm:inline">{done.has(`scenario:${persona.id}`) ? 'Пройти сценарий заново' : 'Проиграть сценарий'}</span>
                </button>
              )}
              {/* Аватар с карандашом — «Мой аватар»; имя со стрелкой — смена героя (как в приложении); плашка уровня — профиль */}
              <div className={`flex items-center rounded-full ${pastHero ? 'hover:bg-surface' : 'hover:bg-white/15'}`}>
                <button
                  onClick={() => avatar && setModal({ kind: 'avatar' })}
                  disabled={!avatar}
                  className="relative shrink-0 rounded-full p-1"
                  title="Изменить аватар"
                  aria-label="Изменить аватар"
                >
                  {isCustomAvatar(avatar) ? (
                    <Avatar selected={avatar.selected} className="size-9 rounded-full" />
                  ) : (
                    <PersonaAvatar id={persona.id} name={persona.name} className="size-9 rounded-full" />
                  )}
                  <span className={`absolute -bottom-0.5 -right-0.5 grid size-[18px] place-items-center rounded-full bg-brand text-white ring-2 ${pastHero ? 'ring-page' : 'ring-white'}`} aria-hidden>
                    <Icon name="pencil" size={11} strokeWidth={2.6} />
                  </span>
                </button>
                <button
                  onClick={() => setSwitching(true)}
                  className="flex items-center gap-1.5 self-stretch rounded-full py-1 pl-1 pr-2 sm:gap-2 sm:pr-3"
                  title="Сменить героя"
                  aria-label={`Сменить героя: сейчас ${persona.name}`}
                >
                  <span className="hidden text-[15px] font-semibold sm:inline">{persona.name}</span>
                  <Icon name="chevron" size={14} className="rotate-90 opacity-70" />
                </button>
              </div>
              <button
                data-tour="level"
                onClick={() => setModal({ kind: 'profile' })}
                className={`flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1.5 text-sm transition sm:gap-2 sm:px-3 ${pastHero ? 'bg-surface' : 'bg-white/15 backdrop-blur hover:bg-white/25'}`}
                style={pastHero ? { boxShadow: 'var(--shadow-card)' } : undefined}
                title={`Уровень ${progress.level}: ${xp % 100} из 100 XP. Историй пройдено: ${storiesDone} из ${stories.length}`}
                aria-label={`Профиль: уровень ${progress.level}`}
              >
                <Icon name="star" size={15} />
                <span className="font-bold"><span className="hidden min-[400px]:inline">Ур. </span>{progress.level}</span>
                <span className={`hidden h-1.5 w-16 overflow-hidden rounded-full sm:block ${pastHero ? 'bg-page' : 'bg-white/25'}`}>
                  <span className={`block h-full rounded-full transition-all duration-700 ${pastHero ? 'bg-gradient-to-r from-logo-a to-logo-b' : 'bg-white'}`} style={{ width: `${xp % 100}%` }} />
                </span>
                <span className={`hidden text-xs sm:inline ${pastHero ? 'text-muted' : 'text-white/75'}`}>{xp % 100}/100</span>
              </button>
            </div>
          </div>
      </header>

      {/* ---------- Герой-зона: баланс и действия на градиенте карты (как главный экран приложения банка) ---------- */}
      <section ref={heroRef} className="relative -mt-[69px] overflow-hidden pt-[69px] text-white transition-[background] duration-500" style={{ background: heroBg }}>
        <div className="pointer-events-none absolute inset-0" style={{ background: HERO_GLOW }} />
        <div className="relative mx-auto max-w-[1180px] px-4 pb-10 pt-6 sm:px-8">
          {/* Приветствие слева, «Дизайн карты» — в правом верхнем углу, правый край ровно под кнопкой выхода */}
          <div className="flex items-start justify-between gap-4">
            <div className="text-[26px] font-bold leading-tight sm:text-[32px]">{greeting()}, {persona.name}</div>
            {mainCard.kind === 'start' && (
              <button
                data-tour="design"
                onClick={() => setDesignOpen(true)}
                className="flex shrink-0 items-center gap-2.5 rounded-2xl border border-white/25 bg-white/15 py-2 pl-2 pr-3.5 text-sm font-semibold backdrop-blur transition hover:bg-white/25"
              >
                {design ? (
                  <img src={design.image} alt="" className="h-7 w-11 rounded-md border border-white/70 object-cover" style={{ boxShadow: '0 2px 6px rgb(0 0 0 / 0.2)' }} />
                ) : (
                  <span className="h-7 w-11 rounded-md border border-white/70" style={{ background: heroBg, boxShadow: '0 2px 6px rgb(0 0 0 / 0.2)' }} />
                )}
                <span className="hidden sm:inline">Дизайн карты</span>
              </button>
            )}
          </div>
          {/* Баланс слева; выбранный дизайн карты — справа, как карта в приложении банка (на широком экране) */}
          <div className="flex items-start justify-between gap-8">
            <div className="min-w-0">
              <div className="mt-5 text-sm text-white/75">{mainCard.title}</div>
              <div data-tour="balance" className="mt-1 inline-block text-[44px] font-extrabold leading-none tracking-tight sm:text-[56px]">{rub(mainCard.amount)}</div>
              {mainCard.note && <div className="mt-2 text-sm text-white/75">{mainCard.note}</div>}

              {(moreCards.length > 0 || suspicious > 0 || frozen > 0) && (
                <div className="mt-4 flex flex-wrap gap-2 text-sm">
                  {moreCards.map((card) => (
                    <span key={card.kind} className="flex items-center gap-2 rounded-2xl border border-white/20 bg-white/15 px-3.5 py-2 backdrop-blur">
                      <Icon name="card" size={16} /> {card.title} · <b>{rub(card.amount)}</b>
                    </span>
                  ))}
                  {suspicious > 0 && (
                    // Снежа удивлена: деньги от незнакомца (событие incoming_stranger); 3,5 с анимации, потом замирает
                    <span className="flex items-end gap-2.5 overflow-hidden rounded-2xl bg-white/20 pl-2 pr-4 pt-1.5">
                      <Snezha emotion={emotionFor('incoming_stranger')} crop="bust" height={70} playMs={playFor(emotionFor('incoming_stranger'))} />
                      <span className="self-center py-2">{rub(suspicious)} от незнакомого человека — не переводите</span>
                    </span>
                  )}
                  {frozen > 0 && (
                    <span className="flex items-center gap-2 rounded-2xl bg-white/20 px-3.5 py-2">
                      <Icon name="lock" size={16} /> {rub(frozen)} заморожено, вернётся отправителю
                    </span>
                  )}
                </div>
              )}
            </div>
            {design && (
              <img
                src={design.image}
                alt={`Карта «Старт», дизайн «${design.title}»`}
                className="mt-4 hidden w-[300px] shrink-0 -rotate-3 rounded-[18px] outline outline-1 -outline-offset-1 outline-black/10 lg:block"
                style={{ boxShadow: '0 18px 40px rgb(0 0 0 / 0.35)' }}
              />
            )}
          </div>

          {/* Действия — «стеклянные» плитки прямо на градиенте */}
          <div data-tour="actions" className="mt-12 grid grid-cols-2 gap-3 xl:grid-cols-4">
            {tiles.map((t) => (
              <button
                key={t.title}
                data-tour={t.accent ? 'sos' : undefined}
                onClick={t.onClick}
                className={`group flex items-center gap-2 rounded-[22px] border px-3 py-3.5 text-left sm:gap-3 sm:px-4 sm:py-4 backdrop-blur transition hover:-translate-y-0.5 ${
                  t.accent ? 'glow-danger border-[#ff3b3b] bg-story-coral/85 hover:bg-story-coral' : 'border-white/20 bg-white/15 hover:bg-white/25'
                }`}
              >
                <span className="grid size-9 shrink-0 place-items-center rounded-2xl bg-white/20 transition group-hover:scale-110 sm:size-10">
                  <Icon name={t.icon} size={19} />
                </span>
                {/* @container: подпись показываем, только если кнопке хватает ширины; без обрезки «…» */}
                <span className="@container min-w-0 flex-1">
                  <span className="block break-words text-[14px] font-bold leading-tight sm:text-[15px]">{t.title}</span>
                  <span className="mt-0.5 hidden text-[12px] leading-snug text-white/80 @[8.5rem]:block">{t.sub}</span>
                </span>
              </button>
            ))}
          </div>
        </div>
      </section>

      <main className="mx-auto max-w-[1180px] px-4 pb-28 pt-7 sm:px-8">
        {stories.length > 0 && (
          <section data-tour="stories">
            <h2 className="mb-3 text-[20px] font-bold">Истории</h2>
            <StoriesRow
              stories={stories}
              done={done}
              onOpen={setStory}
              onOpenQuest={() => setModal({ kind: 'quest' })}
              questDone={done.has('quest:drop_job')}
            />
          </section>
        )}

        <div className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-[380px_1fr]">
          {/* ---------- Левая колонка: демо-слой, защита, свои люди ---------- */}
          {/* Колонки — стопки; низ на одной высоте: тянутся «Частые получатели» слева и «Операции» справа (они дополняются последними операциями) */}
          <div className="flex flex-col gap-4">
            {persona.segment !== 'start' && (
              <button
                onClick={() =>
                  setPopup(
                    persona.segment === 'kids'
                      ? { type: 'bridge', title: 'Переход в «Старт»', text: 'Вам исполнилось 14? Перейдите в раздел для 14–22 лет — цели, копилка и опыт сохранятся.' }
                      : { type: 'pushkin', title: '«Старт» для держателей «Пушкинской карты»', text: 'Своя карта, копилка, «Молодёжь Плюс» и защита от мошенников — в одном разделе.' },
                  )
                }
                className="card flex w-full items-center gap-4 p-5 text-left ring-2 ring-brand/30 transition hover:-translate-y-0.5"
              >
                <span className="grid size-12 place-items-center rounded-2xl bg-brand text-white">
                  <Icon name="spark" size={22} />
                </span>
                <span className="flex-1">
                  <span className="block font-bold">{persona.segment === 'kids' ? 'Скоро 14 — переход в «Старт»' : 'Открыть карту «Старт»'}</span>
                  <span className="block text-sm text-muted">{persona.segment === 'kids' ? 'Без новой заявки, всё сохранится' : 'Бесплатно, за минуту'}</span>
                </span>
                <Icon name="chevron" className="text-muted" />
              </button>
            )}

            <div data-tour="bank">
              <BankSees live={live} />
            </div>
            <DemoMetrics personaId={personaId} tick={live} />

            <button
              onClick={() => setModal({ kind: 'shield', text: lastRecruiterMessage() })}
              className="card flex w-full items-center gap-4 p-5 text-left transition hover:-translate-y-0.5"
            >
              <span className="grid size-11 place-items-center rounded-2xl bg-story-mint/15 text-story-mint">
                <Icon name="shield" size={21} />
              </span>
              <span className="flex-1">
                <span className="block font-bold">Предлагают «лёгкую подработку»?</span>
                <span className="block text-sm text-muted">Проверьте сообщение — покажем признаки мошенничества</span>
              </span>
              <Icon name="chevron" className="text-muted" />
            </button>

            <div className="flex-1 [&>.card]:h-full">
              <FrequentRecipients
                names={[...new Set(['Мама', 'Папа', ...(live?.profile?.known_recipients ?? [])])]}
                onPick={(to) => setModal({ kind: 'transfer', prefill: { to } })}
                onNew={() => setModal({ kind: 'transfer' })}
              />
            </div>
          </div>

          {/* ---------- Правая колонка: копилка и операции ---------- */}
          <div className="flex flex-col gap-4">
            {/* Копилка — акцентный баннер */}
            <button
              data-tour="goal"
              onClick={() => setModal({ kind: 'goals' })}
              className="relative overflow-hidden rounded-[28px] px-6 py-5 text-left transition hover:-translate-y-0.5"
              style={{ background: 'linear-gradient(120deg, #eef1ff 0%, #dfe5ff 60%, #d3f0fd 100%)', boxShadow: 'var(--shadow-card)', color: STORY_INK }}
            >
              {mainGoal ? (
                <>
                  <div className="text-sm font-semibold opacity-70">Копилка: {mainGoal.title}</div>
                  <div className="mt-1 text-[24px] font-extrabold leading-tight">
                    {mainGoal.saved >= mainGoal.target ? 'Цель собрана!' : `До цели осталось ${rub(mainGoal.target - mainGoal.saved)}`}
                  </div>
                  <div className="mt-3 h-2 overflow-hidden rounded-full bg-white/80">
                    <div className="h-full rounded-full bg-story-sky transition-all duration-700" style={{ width: `${Math.min(100, (mainGoal.saved / mainGoal.target) * 100)}%` }} />
                  </div>
                  <div className="mt-3 flex items-center justify-between gap-3">
                    <span className="text-sm opacity-70">{rub(mainGoal.saved)} из {rub(mainGoal.target)} · {String(mainGoal.rate).replace('.', ',')}% годовых</span>
                    <span className="btn-primary inline-flex px-4 py-2 text-sm">Пополнить копилку</span>
                  </div>
                </>
              ) : (
                <>
                  <div className="text-sm font-semibold opacity-70">Копилка</div>
                  <div className="mt-1 text-[24px] font-extrabold leading-tight">Поставьте первую цель</div>
                  <span className="btn-primary mt-4 inline-flex px-4 py-2 text-sm">Создать цель</span>
                </>
              )}
            </button>

            <div data-tour="spending" className="flex-1 [&>.card]:h-full">
              <Spending txs={txs} />
            </div>

          </div>
        </div>
      </main>

      {tourAsk && !tourOn && !modal && !story && !designOpen && !scenario && (
        <div className="animate-rise fixed bottom-6 left-1/2 z-[65] flex w-[min(440px,calc(100vw-24px))] -translate-x-1/2 items-center gap-3 rounded-3xl bg-surface p-4 text-ink" style={{ boxShadow: 'var(--shadow-pop)' }}>
          {/* Первый вход: Снежа машет (событие first_visit) — стоит у края карточки и выглядывает над ней */}
          <span className="relative w-[88px] shrink-0 self-stretch">
            <Snezha emotion={emotionFor('first_visit')} crop="bust" height={108} playMs={playFor(emotionFor('first_visit'))} className="absolute -bottom-4 -left-1" />
          </span>
          <div className="min-w-0 flex-1">
            <div className="font-bold leading-tight">Привет! Я Снежа</div>
            <div className="text-[13px] leading-snug text-muted">Показать, как тут всё устроено? Около минуты.</div>
          </div>
          <button onClick={closeTour} className="btn-ghost px-3 py-2 text-sm">Позже</button>
          <button onClick={() => { setTourAsk(false); setTourOn(true) }} className="btn-primary px-4 py-2 text-sm">Показать</button>
        </div>
      )}
      {tourOn && <Tour onClose={closeTour} />}

      {designOpen && (
        <CardDesignModal
          base={CARD_GRADIENT[mainCard.kind]}
          current={design?.id ?? null}
          onPick={(d) => {
            setCardDesign(d)
            saveCardDesign(persona.id, d)
            setDesignOpen(false)
          }}
          onClose={() => setDesignOpen(false)}
        />
      )}

      {/* ---------- Сценарий ---------- */}
      {scenario && (
        <ScenarioPanel
          state={scenario}
          live={live}
          waiting={waiting}
          ready={ready}
          onNext={nextStep}
          onRestart={startScenario}
          onClose={() => {
            clearFlow()
            setScenario(null)
          }}
          onChatShown={onChatShown}
        />
      )}

      {/* ---------- Модальные окна ---------- */}
      {modal?.kind === 'topup' && <TopUpModal persona={persona} onClose={() => setModal(null)} onDone={onTopUp} />}
      {modal?.kind === 'pay' && <PayModal persona={persona} onClose={() => setModal(null)} onDone={onPay} />}
      {modal?.kind === 'transfer' && (
        <TransferModal persona={persona} profile={live?.profile ?? null} prefill={modal.prefill} onClose={() => setModal(null)} onDone={onTransfer} />
      )}
      {modal?.kind === 'intercept' && (
        <InterceptModal result={modal.result} to={modal.to} amount={modal.amount} onAction={onIntercept} onClose={() => setModal(null)} />
      )}
      {modal?.kind === 'after_cancel' && (
        <AfterCancelModal
          amount={modal.amount}
          from={modal.from}
          onReturn={() => setModal({ kind: 'sos', branch: 'A' })}
          onLater={() => {
            setModal(null)
            notify('Перевод отменён. «Безопасный выход» — в меню, когда будете готовы')
          }}
        />
      )}
      {modal?.kind === 'sos' && (
        <SosModal
          persona={persona}
          txs={txs}
          initialBranch={modal.branch}
          onClose={() => setModal(null)}
          onChanged={refresh}
          onKeyAction={() => {
            // В сценарии жюри не обязано проходить все шаги ветки: деньги вернули — шаг «Безопасный выход» засчитан
            if (scenarioOn.current && scenario?.step.expect?.action === 'sos') finishScenario()
          }}
          onComplete={() => {
            api.progress(personaId, { action: 'safe_exit' }).then(setProgress)
            if (scenarioOn.current) finishScenario()
            say('Вы всё сделали правильно. Деньги вернутся владельцу через банк, а переписка сохранена как доказательство. Если вам снова напишут — не отвечайте и сразу сообщите банку.', ['Что такое дроп?', 'Как устроен алгоритм?'])
          }}
        />
      )}
      {modal?.kind === 'shield' && (
        <ShieldModal initialText={modal.text} personaId={personaId} onClose={() => setModal(null)} onOpenSos={() => setModal({ kind: 'sos' })} />
      )}
      {modal?.kind === 'profile' && (
        <ProfileModal
          persona={persona}
          progress={progress}
          stories={stories}
          avatar={avatar}
          startDesign={design}
          onEditAvatar={() => setModal({ kind: 'avatar' })}
          onClose={() => setModal(null)}
          onOpenStory={(i) => {
            setModal(null)
            setStory(i)
          }}
          onOpenQuest={() => setModal({ kind: 'quest' })}
        />
      )}
      {modal?.kind === 'quest' && quest && <QuestModal quest={quest} onClose={() => setModal(null)} onFinish={finishQuest} />}
      {modal?.kind === 'avatar' && avatar && (
        <AvatarModal
          personaId={personaId}
          state={avatar}
          stories={stories}
          onClose={() => setModal({ kind: 'profile' })}
          onSaved={(a) => {
            avatarSeen.current = { personaId, unlocked: a.unlocked }
            setAvatar(a)
          }}
        />
      )}
      {switching && (
        <AccountSwitcher
          currentId={personaId}
          onClose={() => setSwitching(false)}
          onProfile={() => {
            setSwitching(false)
            setModal({ kind: 'profile' })
          }}
        />
      )}
      {modal?.kind === 'goals' && (
        <GoalsModal personaId={personaId} goals={goals} onChanged={refresh} onClose={() => setModal(null)} notify={notify} fail={fail} />
      )}
      {popup?.type === 'birthday' && <BirthdayWindow popup={popup} onClose={closePopup} />}
      {popup?.type === 'bridge' && (
        <BridgeWindow popup={popup} goals={goals} xp={progress.xp} onMigrate={migrateBridge} onClose={closePopup} />
      )}
      {popup?.type === 'pushkin' && <PushkinWindow popup={popup} onActivate={activatePushkin} onClose={closePopup} />}
      {popup?.type === 'goal' && (
        <GoalWindow popup={popup} goal={goalPlan().goal} amount={goalPlan().amount} onDeposit={depositToGoal} onClose={closePopup} />
      )}
      {popup && !['birthday', 'bridge', 'pushkin', 'goal'].includes(popup.type) && (
        <ScenarioWindow
          popup={popup}
          personaName={persona.name}
          incoming={incomingTx}
          live={live}
          lastMessage={lastRecruiterMessage()}
          xp={progress.xp}
          actions={popupActions}
        />
      )}
      {push && <Push push={push} onDone={() => setPush(null)} />}
      {story !== null && stories[story] && (
        <StoryViewer
          stories={stories}
          start={story}
          done={done}
          onClose={() => setStory(null)}
          onFinish={finishStory}
          onAction={onAssistantAction}
        />
      )}

      {toast && (
        <div
          key={toast.text}
          className={`animate-rise fixed bottom-6 left-1/2 z-50 flex w-max max-w-[calc(100vw-24px)] -translate-x-1/2 items-center gap-3 rounded-2xl bg-night py-3 pr-5 text-[15px] font-medium text-white ${toast.emotion ? 'min-h-[60px] pl-[124px]' : 'pl-5'}`}
          style={{ boxShadow: 'var(--shadow-pop)' }}
        >
          {/* Снежа по пояс стоит у левого края тоста (срез — по его нижнему краю) и выглядывает над ним */}
          {toast.emotion && (
            <Snezha emotion={toast.emotion} crop="bust" height={88} playMs={playFor(toast.emotion)} className="pointer-events-none absolute bottom-0 left-2" />
          )}
          {toast.text}
        </div>
      )}

      {persona.id === personaId && (
        <Assistant
          key={`${personaId}-${assistantRun}`}
          personaId={personaId}
          personaName={persona.name}
          nudge={nudge?.pid === personaId ? nudge : null}
          ask={ask?.pid === personaId ? ask : null}
          onAction={onAssistantAction}
          shifted={Boolean(scenario)}
        />
      )}
    </div>
  )
}
