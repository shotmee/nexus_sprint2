import type {
  AssistantReply,
  AuthStatus,
  AvatarSelection,
  AvatarState,
  DemoState,
  Goal,
  GoalProducts,
  LegalItem,
  Lesson,
  LiveRisk,
  MetricsSummary,
  OperationResponse,
  Persona,
  PersonaCard,
  Progress,
  Quest,
  ScenarioInfo,
  ShieldResult,
  SosBranch,
  Transaction,
  TransferResponse,
} from './types'

export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly code?: string) {
    super(message)
  }
}

// ---- Вход на стенд: без него API отвечает 401 auth_required — ведём на страницу входа ----
function goToLogin() {
  const next = window.location.pathname + window.location.search
  window.location.assign(`/login.html?next=${encodeURIComponent(next)}`)
}

// ---- Сессия демо (Б5): к данным героя сервер пускает только с cookie сессии этого героя ----
const sessions = new Map<string, Promise<void>>()
let currentPersona: string | null = null

async function request<T>(path: string, init?: RequestInit, retried = false): Promise<T> {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json' },
    credentials: 'same-origin',
    ...init,
  })
  if (!res.ok) {
    let body: { detail?: unknown; code?: string } = {}
    try {
      body = await res.json()
    } catch {
      /* не JSON */
    }
    if (res.status === 401 && body.code === 'auth_required') {
      // Страница уходит на вход: запрос просто не завершается, чтобы экраны не мигали ошибками
      goToLogin()
      return new Promise<T>(() => {})
    }
    // Сессия героя истекла или сервер перезапускали — открываем её заново и повторяем запрос один раз
    if (res.status === 401 && (body.code === 'session_required' || body.code === 'session_expired') && currentPersona && !retried) {
      sessions.delete(currentPersona)
      await openSession(currentPersona)
      return request<T>(path, init, true)
    }
    const detail =
      typeof body.detail === 'string' ? body.detail : res.status === 422 ? 'Проверьте введённые данные' : `Ошибка ${res.status}`
    throw new ApiError(detail, res.status, body.code)
  }
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}

const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: 'POST', body: body ? JSON.stringify(body) : undefined })

/** Открыть сессию героя (при выборе героя и при входе в кабинет). Повторный вызов в той же вкладке — без запроса. */
export function openSession(personaId: string): Promise<void> {
  currentPersona = personaId
  let pending = sessions.get(personaId)
  if (!pending) {
    pending = post<unknown>('/api/session', { persona_id: personaId }).then(() => undefined)
    pending.catch(() => sessions.delete(personaId))
    sessions.set(personaId, pending)
  }
  return pending
}

export const api = {
  scenarios: () => request<ScenarioInfo[]>('/api/demo/scenarios'),
  demoState: (id: string) => request<DemoState>(`/api/demo/${id}`),
  demoReset: (id: string) => post<DemoState>(`/api/demo/${id}/reset`),
  demoNext: (id: string) => post<DemoState>(`/api/demo/${id}/next`),

  // Экран выбора: публичные карточки без баланса; данные героя — только с его сессией
  personas: () => request<PersonaCard[]>('/api/personas'),
  persona: (personaId: string) => request<Persona>(`/api/personas/${personaId}`),
  resetPersona: (personaId: string) => post<Persona>(`/api/personas/${personaId}/reset`),
  transactions: (personaId: string) => request<Transaction[]>(`/api/personas/${personaId}/transactions`),
  liveRisk: (personaId: string) => request<LiveRisk>(`/api/risk/${personaId}/live`),

  topup: (personaId: string, sender: string, amount: number) =>
    post<OperationResponse>('/api/payments/topup', { persona_id: personaId, sender, amount }),
  pay: (personaId: string, merchant: string, category: string, amount: number) =>
    post<OperationResponse>('/api/payments/pay', { persona_id: personaId, merchant, category, amount }),
  transfer: (personaId: string, to: string, amount: number, confirmed = false) =>
    post<TransferResponse>('/api/payments/transfer', { persona_id: personaId, to, amount, confirmed }),

  sosBranches: () => request<SosBranch[]>('/api/sos/branches'),
  legal: () => request<LegalItem[]>('/api/sos/legal'),
  returnFunds: (personaId: string, operationId: string) =>
    post<{ claim_id: string; frozen_amount: number; status: string }>('/api/sos/return-funds', {
      persona_id: personaId,
      operation_id: operationId,
    }),
  evidence: (personaId: string, imagesBase64: string[]) =>
    post<{ evidence_id: string; count: number }>('/api/sos/evidence', { persona_id: personaId, images_base64: imagesBase64 }),
  pauseOutgoing: (personaId: string) => post('/api/sos/pause-outgoing', { persona_id: personaId }),
  sosAction: (personaId: string, action: string, branch?: string) =>
    post<{ result: string; draft?: string | null }>('/api/sos/action', { persona_id: personaId, action, branch }),

  shield: (text: string, personaId?: string) => post<ShieldResult>('/api/shield/check', { text, persona_id: personaId }),
  shieldImage: (imageBase64: string, personaId?: string) =>
    post<ShieldResult>('/api/shield/check', { image_base64: imageBase64, persona_id: personaId }),
  quest: (id: string) => request<Quest>(`/api/quest/${id}`),
  event: (personaId: string, type: string) =>
    post<{ lesson: Lesson | null }>('/api/events', { persona_id: personaId, type }),
  lessons: () => request<Lesson[]>('/api/lessons'),
  getProgress: (personaId: string) => request<Progress>(`/api/progress/${personaId}`),
  progress: (personaId: string, body: { lesson_id?: string; quest_id?: string; action?: string }) =>
    post<Progress>('/api/progress', { persona_id: personaId, ...body }),

  avatar: (personaId: string) => request<AvatarState>(`/api/avatar/${personaId}`),
  saveAvatar: (personaId: string, selected: AvatarSelection) =>
    request<AvatarState>('/api/avatar', { method: 'PUT', body: JSON.stringify({ persona_id: personaId, selected }) }),

  goals: (personaId: string) => request<Goal[]>(`/api/goals/${personaId}`),
  goalProducts: () => request<GoalProducts>('/api/goals-products'),
  createGoal: (personaId: string, title: string, target: number, kind: 'flex' | 'term' = 'flex', termMonths?: number, parentConfirm = false) =>
    post<Goal>('/api/goals', { persona_id: personaId, title, target, kind, term_months: termMonths ?? null, parent_confirm: parentConfirm }),
  confirmWithdraw: (personaId: string, goalId: string) =>
    post<{ goal: Goal; balance: number; message: string }>(`/api/goals/${goalId}/confirm-withdraw`, { persona_id: personaId, amount: 1 }),
  withdrawGoal: (personaId: string, goalId: string, amount: number) =>
    post<{ goal: Goal; balance: number; message: string }>(`/api/goals/${goalId}/withdraw`, { persona_id: personaId, amount }),
  depositGoal: (personaId: string, goalId: string, amount: number) =>
    post<{ goal: Goal; balance: number; message: string }>(`/api/goals/${goalId}/deposit`, { persona_id: personaId, amount }),
  bridge: (personaId: string, parentConsent: boolean) =>
    post<{ persona: Persona; carried_goals: Goal[]; carried_xp: number; carried_stories: number; message: string }>(
      '/api/bridge/migrate', { persona_id: personaId, parent_consent: parentConsent },
    ),
  pushkinOffers: () => request<string[]>('/api/pushkin/offers'),
  pushkinActivate: (personaId: string) =>
    post<{ persona: Persona; offers: string[]; message: string }>(`/api/pushkin/${personaId}/activate`),

  metricsSummary: (personaId: string) => request<MetricsSummary>(`/api/metrics/summary?persona_id=${personaId}`),
  // Решения, которые принимаются в интерфейсе без запроса к банку: отмена после перехвата, открытие «Безопасного выхода»
  metricEvent: (personaId: string, name: 'intercept_cancelled' | 'safe_exit_opened', action?: string) =>
    post<{ ok: boolean }>('/api/metrics/events', { persona_id: personaId, name, action }),

  assistant: (personaId: string, message: string, history: { role: string; text: string }[]) =>
    post<AssistantReply>('/api/assistant/chat', { persona_id: personaId, message, history }),

  authStatus: () => request<AuthStatus>('/api/auth/status'),
  logout: () => post<{ ok: boolean }>('/api/auth/logout'),
}
