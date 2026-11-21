// Ответы API стенда. Держим в синхроне с backend/app/schemas.py, docs/api.md и frontend/src/api/types.ts.
// Общие формы (герой, операция, риск, цель, урок…) — те же, что у движка на телефоне: берём их из engine/types.
import type {
  ChatMessage,
  Goal,
  Intercept,
  LiveRisk,
  Persona,
  Progress,
  Risk,
  ScenarioPopup,
  Transaction,
} from '@/engine/types'

export type { Goal, LiveRisk, Persona, Progress, Risk, Transaction }

// Публичная карточка героя на экране выбора — без баланса и операций (C53)
export interface PersonaCard {
  id: string
  name: string
  age: number
  segment: 'kids' | 'start' | 'pushkin'
  description: string
}

export interface AuthStatus {
  enabled: boolean
  user: string | null
}

export interface OperationResponse {
  status: 'ok' | 'flagged' | 'rejected'
  transaction: Transaction | null
  risk: Risk
  message: string
  balance: number
}

export interface TransferResponse {
  status: 'ok' | 'intercepted'
  risk: Risk
  intercept: Intercept | null
  balance: number
}

export interface ServerDemoStep {
  id: string
  title: string
  hint: string
  chat: ChatMessage[]
  bank_events: { type: string; amount: number | null; counterparty: string | null }[]
  expect: Record<string, unknown> | null
  popup: ScenarioPopup | null
}

export interface DemoState {
  scenario_id: string
  persona: Persona
  step_index: number
  steps_count: number
  step: ServerDemoStep
  chat_history: ChatMessage[]
  risk: LiveRisk
}

export interface MetricsSummary {
  events: Record<string, number>
  intercept_cancel_rate: number | null
  safe_exit_conversion: number | null
  median_seconds_to_action: number | null
  prevented_transits: number
}

export interface ServerAssistantReply {
  reply: string
  suggestions: string[]
  action: string | null
  source: 'rules' | 'llm'
}

export interface ReturnFundsResponse {
  claim_id: string
  frozen_amount: number
  status: 'frozen' | 'not_found'
}

export interface SosActionResponse {
  action: string
  result: string
  draft?: string | null
}

export interface GoalDepositResponse {
  goal: Goal
  balance: number
  message: string
}

export interface BridgeResponse {
  persona: Persona
  carried_goals: Goal[]
  carried_xp: number
  carried_stories: number
  message: string
}

export interface PushkinActivateResponse {
  persona: Persona
  offers: string[]
  message: string
}

export type ServerProgress = Progress
