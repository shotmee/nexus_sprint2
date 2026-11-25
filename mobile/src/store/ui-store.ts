// Временное состояние интерфейса: уведомления, тосты, сообщения Снежи, данные для открытых окон.
import { create } from 'zustand'

import { SNEZHA_EVENTS, type SnezhaEmotion } from '@/components/snezha-assets'

import type { AvatarState } from '@/engine/avatar'
import type { TransferResult } from '@/engine/types'

export interface PushData {
  id: number
  icon: string
  title: string
  text: string
  app: 'bank' | 'chat' | 'bit'
  tone?: 'default' | 'danger' | 'ok'
  href?: string
}

export interface BitMessage {
  role: 'bot' | 'user'
  text: string
  /** Ответ сервера (режим «Стенд»). Только такие реплики Снежи уходят обратно в историю диалога — см. bank.ask */
  server?: boolean
}

export interface InterceptPayload {
  result: TransferResult
  to: string
  amount: number
}

interface UiState {
  push: PushData | null
  /** emotion — Снежа рядом с тостом (эмоция из content/mascot.json) */
  toast: { id: number; text: string; emotion?: SnezhaEmotion } | null
  /** Загрузка на весь экран: Снежа думает и полоса прогресса (LoaderHost); текст — что грузим */
  loading: string | null
  celebrate: { id: number; xp: number } | null
  bit: BitMessage[]
  bitSuggestions: string[]
  bitUnread: number
  intercept: InterceptPayload | null
  shieldText: string
  transferPrefill: { to?: string; amount?: number } | null
  routeBusy: boolean
  /** Высота панели сценария (замер onLayout) — главная и вкладки отступают под неё сверху */
  dockHeight: number
  path: string
  bitAsk: { id: number; text: string } | null
  /** Последнее известное состояние аватара героя (стенд или без сети) — для шапки и профиля */
  avatars: Record<string, AvatarState>
  setAvatar: (personaId: string, state: AvatarState) => void
  showPush: (p: Omit<PushData, 'id'>) => void
  hidePush: () => void
  notify: (text: string, emotion?: SnezhaEmotion) => void
  /** Ошибка — тост с грустной Снежей */
  fail: (text: string) => void
  hideToast: () => void
  celebrateXp: (xp: number) => void
  sayBit: (text: string, suggestions?: string[]) => void
  addBit: (m: BitMessage) => void
  setBitSuggestions: (s: string[]) => void
  readBit: () => void
  resetBit: (greeting: string, suggestions: string[]) => void
  set: (patch: Partial<Pick<UiState, 'intercept' | 'shieldText' | 'transferPrefill' | 'routeBusy' | 'dockHeight' | 'path' | 'bitAsk' | 'loading'>>) => void
}

export const useUi = create<UiState>()((set) => ({
  push: null,
  toast: null,
  loading: null,
  celebrate: null,
  bit: [],
  bitSuggestions: [],
  bitUnread: 0,
  intercept: null,
  shieldText: '',
  transferPrefill: null,
  routeBusy: false,
  dockHeight: 0,
  path: '/',
  avatars: {},
  setAvatar: (personaId, state) => set((s) => ({ avatars: { ...s.avatars, [personaId]: state } })),
  bitAsk: null,
  showPush: (p) => set({ push: { ...p, id: Date.now() + Math.random() } }),
  hidePush: () => set({ push: null }),
  notify: (text, emotion) => set({ toast: { id: Date.now() + Math.random(), text, emotion } }),
  fail: (text) => set({ toast: { id: Date.now() + Math.random(), text, emotion: SNEZHA_EVENTS.error } }),
  hideToast: () => set({ toast: null }),
  celebrateXp: (xp) => (xp > 0 ? set({ celebrate: { id: Date.now(), xp } }) : undefined),
  // Снежа сама пишет в ключевые моменты: странное зачисление, перехват, итог сценария
  sayBit: (text, suggestions) =>
    set((s) => {
      const here = s.path === '/assistant'
      const quiet = here || s.routeBusy
      return {
        bit: [...s.bit, { role: 'bot', text }],
        bitSuggestions: suggestions ?? s.bitSuggestions,
        bitUnread: here ? 0 : s.bitUnread + 1,
        // Не в чате со Снежей — её реплика приходит пушем, как на сайте всплывала подсказка
        push: quiet ? s.push : { id: Date.now() + Math.random(), app: 'bit', icon: 'chat', title: 'Снежа', text, href: '/assistant' },
      }
    }),
  addBit: (m) => set((s) => ({ bit: [...s.bit, m] })),
  setBitSuggestions: (bitSuggestions) => set({ bitSuggestions }),
  readBit: () => set({ bitUnread: 0 }),
  resetBit: (greeting, suggestions) => set({ bit: [{ role: 'bot', text: greeting }], bitSuggestions: suggestions, bitUnread: 0 }),
  set: (patch) => set(patch),
}))
