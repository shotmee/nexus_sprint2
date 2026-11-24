// Операции банка для экранов. Один интерфейс, две реализации:
//  - «Демо без сети» — движок на телефоне (engine/services) меняет копию счёта в сторе;
//  - «Стенд» — тот же API, что у сайта (src/api): деньги меняет только сервер, после операции счёт перечитывается.
// Один счёт никогда не меняется в двух местах сразу — иначе балансы на телефоне и на стенде разойдутся.
// Щит сюда не входит: он всегда на телефоне (engine/shield), текст переписки не покидает устройство.
import { fetchAccount } from '@/api/account'
import { api, ApiError } from '@/api/client'
import { reply } from '@/engine/assistant'
import { avatarState, saveAvatarLocal, type AvatarSelection, type AvatarState } from '@/engine/avatar'
import { suspiciousIncoming } from '@/engine/bank'
import { QUEST } from '@/engine/content'
import type { DepositKind } from '@/engine/deposits'
import { liveRisk as localLiveRisk } from '@/engine/risk'
import * as svc from '@/engine/services'
import type { Account, AssistantReply, Goal, Lesson, LiveRisk, OperationResult, TransferResult } from '@/engine/types'
import { getAccount, useApp } from '@/store/app-store'
import { useUi, type BitMessage } from '@/store/ui-store'

const isStand = () => useApp.getState().mode === 'stand'

function personaId(): string {
  const id = useApp.getState().personaId
  if (!id) throw new Error('Герой не выбран')
  return id
}

const local = <T>(fn: (acc: Account) => T): T => useApp.getState().mutate(fn)

/** Перечитать счёт героя со стенда (после операции или шага сценария). */
export async function refreshAccount(id = personaId()): Promise<Account> {
  const prev = useApp.getState().accounts[id]
  const account = await fetchAccount(id, prev)
  useApp.getState().setAccount(id, account)
  return account
}

/** Меняет поля копии счёта, которых нет в API (последний перехват, пауза, пакеты скриншотов). */
function patchLocal(fn: (acc: Account) => void) {
  const id = personaId()
  const acc = useApp.getState().accounts[id]
  if (!acc) return
  const copy: Account = JSON.parse(JSON.stringify(acc))
  fn(copy)
  useApp.getState().setAccount(id, copy)
}

/** Операция на стенде + перечитывание счёта. gained — сколько XP начислил сервер. */
async function remote<T>(fn: (id: string) => Promise<T>): Promise<{ r: T; gained: number }> {
  const id = personaId()
  const before = useApp.getState().accounts[id]?.xp ?? 0
  const r = await fn(id)
  const after = await refreshAccount(id)
  return { r, gained: Math.max(0, after.xp - before) }
}

const EMPTY_RISK = { score: 0, level: 'low' as const, reasons: [] }

// ---------- Платежи ----------
export async function topup(sender: string, amount: number): Promise<{ result: OperationResult; live: LiveRisk }> {
  if (!isStand()) {
    return local((acc) => ({ result: svc.topup(acc, sender, amount), live: localLiveRisk(acc) }))
  }
  const { r } = await remote((id) => api.topup(id, sender, amount))
  const live = await api.liveRisk(personaId())
  return { result: { status: r.status, transaction: r.transaction, risk: r.risk, message: r.message }, live }
}

export async function pay(merchant: string, category: string, amount: number): Promise<OperationResult> {
  if (!isStand()) return local((acc) => svc.pay(acc, merchant, category, amount))
  try {
    const { r } = await remote((id) => api.pay(id, merchant, category, amount))
    return { status: r.status, transaction: r.transaction, risk: r.risk, message: r.message }
  } catch (e) {
    if (e instanceof ApiError && e.status !== 0 && e.status < 500) {
      return { status: 'rejected', transaction: null, risk: EMPTY_RISK, message: e.message }
    }
    throw e
  }
}

/** Перевод: этап 2 алгоритма. На стенде решает модель сервера (CatBoost + причины SHAP), пауза исходящих — 423. */
export async function transfer(to: string, amount: number, confirmed = false): Promise<TransferResult> {
  if (!isStand()) return local((acc) => svc.transfer(acc, to, amount, confirmed))
  try {
    const { r } = await remote((id) => api.transfer(id, to, amount, confirmed))
    // «Что видит банк» показывает последний перехват — в API его нет, запоминаем ответ
    patchLocal((acc) => {
      acc.lastIntercept = r.status === 'intercepted' ? r.risk : null
    })
    return { status: r.status, risk: r.risk, intercept: r.intercept }
  } catch (e) {
    if (e instanceof ApiError && e.status !== 0 && e.status < 500 && e.code !== 'auth_required') {
      return { status: 'error', risk: EMPTY_RISK, intercept: null, message: e.message }
    }
    throw e
  }
}

// ---------- «Безопасный выход» ----------
export async function returnFunds(): Promise<{ claimId: string; frozen: number } | null> {
  if (!isStand()) return local((acc) => svc.returnFunds(acc))
  const acc = getAccount()
  const inc = acc ? suspiciousIncoming(acc) : null
  if (!inc) return null
  const { r } = await remote((id) => api.returnFunds(id, inc.id))
  return r.status === 'frozen' ? { claimId: r.claim_id, frozen: r.frozen_amount } : null
}

/**
 * Скриншоты к обращению. В демо картинки не хранятся — ни на телефоне, ни на стенде (C03): сервер только проверяет,
 * что это картинки, и считает их. Без сети картинки не нужны вовсе — только их число.
 */
export async function addEvidence(images: { base64?: string | null; mimeType?: string | null }[]): Promise<string> {
  if (!isStand()) return local((acc) => svc.addEvidence(acc, images.length))
  const payload = images.map((x) => {
    if (!x.base64) throw new Error('Не удалось прочитать картинку — выберите другую')
    return `data:${x.mimeType ?? 'image/jpeg'};base64,${x.base64}`
  })
  const { r } = await remote((id) => api.evidence(id, payload))
  patchLocal((acc) => {
    acc.evidence[r.evidence_id] = r.count
  })
  return r.evidence_id
}

export async function pauseOutgoing(): Promise<void> {
  if (!isStand()) return local((acc) => svc.pauseOutgoing(acc))
  const { r } = await remote((id) => api.pauseOutgoing(id))
  patchLocal((acc) => {
    acc.outgoingPausedUntil = new Date(r.paused_until).toISOString()
  })
}

/** Остальные действия «Безопасного выхода»: результат и черновик обращения (для report_bank / report_police). */
export async function sosAction(action: string, branch: string): Promise<{ text: string; draft: string | null }> {
  const wantsDraft = action === 'report_bank' || action === 'report_police'
  if (!isStand()) {
    const draft = wantsDraft ? local((acc) => svc.draft(acc, action, branch)) : null
    return { text: svc.ACTION_RESULTS[action] ?? 'Готово', draft }
  }
  const { r } = await remote((id) => api.sosAction(id, action, branch))
  return { text: r.result, draft: r.draft ?? null }
}

// ---------- XP ----------
export async function awardLesson(lesson: Lesson): Promise<number> {
  if (!isStand()) return local((acc) => svc.awardLesson(acc, lesson))
  return (await remote((id) => api.progress(id, { lesson_id: lesson.id }))).gained
}

export async function awardQuest(): Promise<number> {
  if (!isStand()) return local((acc) => svc.awardQuest(acc))
  return (await remote((id) => api.progress(id, { quest_id: QUEST.id }))).gained
}

export async function awardAction(action: string): Promise<number> {
  if (!isStand()) return local((acc) => svc.awardAction(acc, action))
  return (await remote((id) => api.progress(id, { action }))).gained
}

// ---------- Аватар ----------
/** Аватар героя: без сети — из копии счёта на телефоне, на стенде — GET /api/avatar (сервер решает, что открыто). */
export async function getAvatar(): Promise<AvatarState> {
  const id = personaId()
  const state = isStand() ? await api.avatar(id) : avatarState(getAccount() ?? { xp: 0, done: [] })
  useUi.getState().setAvatar(id, state)
  return state
}

/** Сохранить выбор: без сети — те же проверки на телефоне, на стенде — PUT /api/avatar (сервер проверяет ещё раз). */
export async function saveAvatar(selected: AvatarSelection): Promise<AvatarState> {
  const id = personaId()
  const state = isStand() ? await api.saveAvatar(id, selected) : local((acc) => saveAvatarLocal(acc, selected))
  useUi.getState().setAvatar(id, state)
  return state
}

// ---------- Копилка ----------
export async function createGoal(title: string, target: number, kind: DepositKind = 'flex', termMonths?: number, parentConfirm = false): Promise<Goal> {
  if (!isStand()) return local((acc) => svc.createGoal(acc, title, target, kind, termMonths, parentConfirm))
  return (await remote((id) => api.createGoal(id, title, target, kind, termMonths, parentConfirm))).r
}

export async function confirmWithdraw(goalId: string): Promise<{ message: string }> {
  if (!isStand()) return local((acc) => svc.confirmWithdraw(acc, goalId))
  return { message: (await remote((id) => api.confirmWithdraw(id, goalId))).r.message }
}

export async function withdraw(goalId: string, amount: number): Promise<{ message: string }> {
  if (!isStand()) return local((acc) => svc.withdraw(acc, goalId, amount))
  return { message: (await remote((id) => api.withdrawGoal(id, goalId, amount))).r.message }
}

export async function deposit(goalId: string, amount: number): Promise<{ message: string; gained: number }> {
  if (!isStand()) return local((acc) => svc.deposit(acc, goalId, amount))
  const { r, gained } = await remote((id) => api.depositGoal(id, goalId, amount))
  return { message: r.message, gained }
}

/** Цель по названию (создаётся, если её нет) и пополнение — окно сценария «Копилка». */
export async function depositToGoal(title: string, target: number, amount: number): Promise<{ message: string; gained: number }> {
  if (!isStand()) {
    return local((acc) => {
      const goal = acc.goals.find((g) => g.title === title) ?? svc.createGoal(acc, title, target)
      return svc.deposit(acc, goal.id, amount)
    })
  }
  const existing = getAccount()?.goals.find((g) => g.title === title)
  const goal = existing ?? (await api.createGoal(personaId(), title, target))
  return deposit(goal.id, amount)
}

// ---------- Мост и «Пушкинская карта» ----------
/** Переход из «Детского банка» в «Старт». parentConsent — родитель подтвердил в своём приложении (в демо — сам). */
export async function migrateBridge(parentConsent = true): Promise<{ message: string; gained: number }> {
  if (!isStand()) return local((acc) => svc.migrateBridge(acc))
  const { r, gained } = await remote((id) => api.bridge(id, parentConsent))
  return { message: r.message, gained }
}

export async function activatePushkin(): Promise<{ message: string; gained: number }> {
  if (!isStand()) return local((acc) => svc.activatePushkin(acc))
  const { r, gained } = await remote((id) => api.pushkinActivate(id))
  return { message: r.message, gained }
}

// ---------- Снежа ----------
/**
 * Ответ Снежи. Без сети — правила на телефоне; на стенде — POST /api/assistant/chat: правила или LLM в контуре
 * с маскированием и проверкой ответа (C14, C15, C51), без имён в контексте (C63).
 * В историю уходят только реплики клиента и прежние ответы сервера, не больше 6 (C38). Реплики, которые написало само
 * приложение, — приветствие с именем героя, «Вам пришло … от «Иван К.»» — остаются на телефоне: иначе имена
 * попали бы в LLM через историю.
 */
export async function ask(text: string, history: BitMessage[]): Promise<AssistantReply> {
  const acc = getAccount()
  if (!acc) return { reply: 'Сначала выберите героя.', suggestions: [], action: null }
  if (!isStand()) return reply(acc, text)
  const past = history
    .filter((m) => m.role === 'user' || m.server)
    .map((m) => ({ role: m.role === 'user' ? ('user' as const) : ('assistant' as const), text: m.text }))
  const r = await api.assistant(acc.persona.id, text, past)
  return { reply: r.reply, suggestions: r.suggestions, action: r.action }
}

// ---------- Риск «прямо сейчас» и метрики ----------
/** Риск для «Что видит банк» и окон сценария: на стенде — с сервера, без сети — с телефона. */
export async function liveRisk(): Promise<LiveRisk | null> {
  const acc = getAccount()
  if (!acc) return null
  if (!isStand()) return localLiveRisk(acc)
  return api.liveRisk(acc.persona.id)
}

/**
 * Решения, которые клиент принимает в интерфейсе без запроса к банку: отмена после перехвата, открытие
 * «Безопасного выхода». На стенде уходят в метрики сервера (docs/business/metrics.md), без сети — не считаются.
 */
export function metric(name: 'intercept_cancelled' | 'safe_exit_opened', action?: string) {
  if (!isStand()) return
  const id = useApp.getState().personaId
  if (id) api.metricEvent(id, name, action).catch(() => {})
}
