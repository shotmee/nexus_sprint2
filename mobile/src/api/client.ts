// Клиент API стенда — тот же API, что у сайта (frontend/src/api/client.ts, docs/api.md).
// Режим «Стенд»: деньги, скоринг, «Безопасный выход», Снежа и сценарий считает сервер. Щит сюда не ходит — он всегда
// на телефоне, текст переписки не покидает устройство (src/engine/shield.ts).
//
// Защита та же, что у сайта: вход на стенд (C54), сессия героя на каждый запрос к его данным (C30, C53), лимиты
// частоты (C31). Нативный fetch не шлёт заголовок Origin, поэтому проверка CSRF (C59) приложение пропускает —
// она защищает браузер от чужих сайтов, а у приложения нет чужих страниц.
import { Platform } from 'react-native'

import { clearCookies, cookieHeader, dropCookie, hasCookie, storeSetCookie } from './cookies'
import type {
  AuthStatus,
  BridgeResponse,
  DemoState,
  Goal,
  GoalDepositResponse,
  LiveRisk,
  MetricsSummary,
  OperationResponse,
  Persona,
  PersonaCard,
  PushkinActivateResponse,
  ReturnFundsResponse,
  ServerAssistantReply,
  ServerProgress,
  SosActionResponse,
  Transaction,
  TransferResponse,
} from './types'
import type { AvatarState } from '@/engine/avatar'
import type { Lesson } from '@/engine/types'

// Веб-версия (PWA для iPhone) раздаётся со стенда по адресу /app/: API — на том же адресе, cookie хранит браузер
const WEB = Platform.OS === 'web'

/** Адрес стенда по умолчанию: EXPO_PUBLIC_API_URL из mobile/.env (Expo подставляет при сборке), в браузере — адрес
 *  страницы, иначе — стенд команды. */
export const DEFAULT_API_URL = normalizeUrl(
  process.env.EXPO_PUBLIC_API_URL || (WEB && typeof window !== 'undefined' ? window.location.origin : 'https://nexus-start.ru'),
)
const TIMEOUT_MS = 15_000

export function normalizeUrl(url: string): string {
  const trimmed = url.trim().replace(/\/+$/, '')
  return /^https?:\/\//i.test(trimmed) ? trimmed : `https://${trimmed}`
}

let baseUrl = DEFAULT_API_URL
// true — cookie хранит платформа: в браузере всегда, в приложении — если она не отдала Set-Cookie (см. cookies.ts)
let nativeCookies = WEB
let onAuthRequired: (() => void) | null = null

export function configureApi(opts: { baseUrl?: string; onAuthRequired?: () => void }) {
  if (opts.baseUrl) baseUrl = normalizeUrl(opts.baseUrl)
  if (opts.onAuthRequired) onAuthRequired = opts.onAuthRequired
}

export const apiBaseUrl = () => baseUrl

export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly code?: string) {
    super(message)
  }
}

/** Текст ошибки для тоста: у ApiError он уже человеческий, у прочих — общий. */
export const errorText = (e: unknown) => (e instanceof ApiError ? e.message : 'Что-то пошло не так. Попробуйте ещё раз')

// ---- Сессия героя (Б5): к данным героя сервер пускает только с cookie сессии этого героя ----
const sessions = new Map<string, Promise<void>>()
let currentPersona: string | null = null

interface RequestInit {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  body?: unknown
}

async function request<T>(path: string, init: RequestInit = {}, retried = false): Promise<T> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS)
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (init.body !== undefined) headers['Content-Type'] = 'application/json'
  const cookie = nativeCookies ? undefined : cookieHeader(path)
  if (cookie) headers.Cookie = cookie

  let res: Response
  try {
    res = await fetch(baseUrl + path, {
      method: init.method ?? 'GET',
      headers,
      body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
      credentials: nativeCookies ? 'include' : 'omit',
      signal: controller.signal,
    })
  } catch {
    throw new ApiError(
      controller.signal.aborted ? 'Стенд не отвечает. Проверьте интернет' : 'Нет связи со стендом. Проверьте интернет и адрес',
      0,
      'network',
    )
  } finally {
    clearTimeout(timer)
  }
  if (!nativeCookies) storeSetCookie(res.headers.get('set-cookie'))

  if (!res.ok) {
    let body: { detail?: unknown; code?: string } = {}
    try {
      body = await res.json()
    } catch {
      /* не JSON */
    }
    if (res.status === 401 && body.code === 'auth_required') {
      // Вход истёк или его отозвали (смена пароля, «Выйти» на другом устройстве) — на экран входа
      forgetLogin()
      onAuthRequired?.()
      throw new ApiError('Вход на стенд истёк — войдите снова', 401, 'auth_required')
    }
    // Сессия героя истекла или сервер перезапускали — открываем её заново и повторяем запрос один раз
    if (res.status === 401 && (body.code === 'session_required' || body.code === 'session_expired') && currentPersona && !retried) {
      sessions.delete(currentPersona)
      await openSession(currentPersona)
      return request<T>(path, init, true)
    }
    const detail =
      typeof body.detail === 'string'
        ? body.detail
        : res.status === 422
          ? 'Проверьте введённые данные'
          : res.status === 429
            ? 'Слишком много запросов — подождите минуту'
            : `Ошибка стенда ${res.status}`
    throw new ApiError(detail, res.status, body.code)
  }
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

const get = <T>(path: string) => request<T>(path)
const post = <T>(path: string, body?: unknown) => request<T>(path, { method: 'POST', body: body ?? {} })
const put = <T>(path: string, body: unknown) => request<T>(path, { method: 'PUT', body: body as BodyInit })

function forgetLogin() {
  sessions.clear()
  currentPersona = null
  clearCookies()
}

// ---- Вход на стенд ----

/** Включён ли вход на стенде. Отвечает и без входа — по нему же проверяем, что адрес верный. */
export const authStatus = () => get<AuthStatus>('/api/auth/status')

/**
 * Вход: логин и пароль уходят только в этот запрос и нигде не сохраняются. Если вход на стенде выключен
 * (локальная разработка, SITE_AUTH=false), возвращает null без запроса логина.
 */
export async function login(username: string, password: string): Promise<string | null> {
  forgetLogin()
  nativeCookies = WEB
  const status = await authStatus()
  if (!status.enabled) return null
  const body = { username: username.trim(), password }
  const r = await post<{ user: string }>('/api/auth/login', body)
  if (!nativeCookies && !hasCookie('start_auth')) {
    // Платформа спрятала Set-Cookie: входим ещё раз, уже с системным хранилищем cookie
    nativeCookies = true
    await post<{ user: string }>('/api/auth/login', body)
  }
  return r.user
}

/**
 * Веб-версия на стенде: если вход на сайт уже выполнен (cookie браузера), продолжаем без пароля.
 * Возвращает логин, null — вход на стенде выключен, undefined — нужно войти. В приложении — всегда undefined.
 */
export async function existingLogin(): Promise<string | null | undefined> {
  if (!WEB) return undefined
  const status = await authStatus()
  if (!status.enabled) return null
  return status.user ?? undefined
}

export async function logout(): Promise<void> {
  try {
    await post('/api/auth/logout')
  } finally {
    forgetLogin()
  }
}

/** Открыть сессию героя (при выборе героя). Повторный вызов — без запроса. */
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

export async function closeSession(personaId: string): Promise<void> {
  sessions.delete(personaId)
  if (currentPersona === personaId) currentPersona = null
  try {
    await request(`/api/session/${personaId}`, { method: 'DELETE' })
  } finally {
    dropCookie(`start_demo_${personaId}`)
  }
}

// ---- Данные и действия героя ----
export const api = {
  personas: () => get<PersonaCard[]>('/api/personas'),
  persona: (id: string) => get<Persona>(`/api/personas/${id}`),
  resetPersona: (id: string) => post<Persona>(`/api/personas/${id}/reset`),
  transactions: (id: string) => get<Transaction[]>(`/api/personas/${id}/transactions`),
  liveRisk: (id: string) => get<LiveRisk>(`/api/risk/${id}/live`),

  topup: (id: string, sender: string, amount: number) =>
    post<OperationResponse>('/api/payments/topup', { persona_id: id, sender, amount }),
  pay: (id: string, merchant: string, category: string, amount: number) =>
    post<OperationResponse>('/api/payments/pay', { persona_id: id, merchant, category, amount }),
  transfer: (id: string, to: string, amount: number, confirmed = false) =>
    post<TransferResponse>('/api/payments/transfer', { persona_id: id, to, amount, confirmed }),

  returnFunds: (id: string, operationId: string) =>
    post<ReturnFundsResponse>('/api/sos/return-funds', { persona_id: id, operation_id: operationId }),
  evidence: (id: string, imagesBase64: string[]) =>
    post<{ evidence_id: string; count: number }>('/api/sos/evidence', { persona_id: id, images_base64: imagesBase64 }),
  pauseOutgoing: (id: string) => post<{ paused_until: string }>('/api/sos/pause-outgoing', { persona_id: id }),
  sosAction: (id: string, action: string, branch?: string) =>
    post<SosActionResponse>('/api/sos/action', { persona_id: id, action, branch }),

  event: (id: string, type: string, payload: Record<string, unknown> = {}) =>
    post<{ lesson: Lesson | null }>('/api/events', { persona_id: id, type, payload }),
  getProgress: (id: string) => get<ServerProgress>(`/api/progress/${id}`),
  progress: (id: string, body: { lesson_id?: string; quest_id?: string; action?: string }) =>
    post<ServerProgress>('/api/progress', { persona_id: id, ...body }),

  avatar: (id: string) => get<AvatarState>(`/api/avatar/${id}`),
  saveAvatar: (id: string, selected: Record<string, string>) => put<AvatarState>('/api/avatar', { persona_id: id, selected }),

  goals: (id: string) => get<Goal[]>(`/api/goals/${id}`),
  createGoal: (id: string, title: string, target: number, kind: 'flex' | 'term' = 'flex', termMonths?: number, parentConfirm = false) =>
    post<Goal>('/api/goals', { persona_id: id, title, target, kind, term_months: termMonths ?? null, parent_confirm: parentConfirm }),
  confirmWithdraw: (id: string, goalId: string) =>
    post<GoalDepositResponse>(`/api/goals/${goalId}/confirm-withdraw`, { persona_id: id, amount: 1 }),
  withdrawGoal: (id: string, goalId: string, amount: number) =>
    post<GoalDepositResponse>(`/api/goals/${goalId}/withdraw`, { persona_id: id, amount }),
  depositGoal: (id: string, goalId: string, amount: number) =>
    post<GoalDepositResponse>(`/api/goals/${goalId}/deposit`, { persona_id: id, amount }),
  bridge: (id: string, parentConsent: boolean) =>
    post<BridgeResponse>('/api/bridge/migrate', { persona_id: id, parent_consent: parentConsent }),
  pushkinActivate: (id: string) => post<PushkinActivateResponse>(`/api/pushkin/${id}/activate`),

  metricsSummary: (id: string) => get<MetricsSummary>(`/api/metrics/summary?persona_id=${id}`),
  // Решения, которые принимаются в интерфейсе без запроса к банку: отмена после перехвата, открытие «Безопасного выхода»
  metricEvent: (id: string, name: 'intercept_cancelled' | 'safe_exit_opened', action?: string) =>
    post<{ ok: boolean }>('/api/metrics/events', { persona_id: id, name, action }),

  // Фронтенд присылает не больше 6 последних реплик — больше сервер не использует (C38)
  assistant: (id: string, message: string, history: { role: 'user' | 'assistant'; text: string }[]) =>
    post<ServerAssistantReply>('/api/assistant/chat', { persona_id: id, message, history: history.slice(-6) }),

  demoReset: (scenarioId: string) => post<DemoState>(`/api/demo/${scenarioId}/reset`),
  demoNext: (scenarioId: string) => post<DemoState>(`/api/demo/${scenarioId}/next`),
}
