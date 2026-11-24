// Состояние банка на телефоне: режим, счета героев, выбранный герой, тема, дизайн карты. Сохраняется между запусками (AsyncStorage).
//
// Два режима (экран «Вход»):
//  - «Демо без сети» (offline) — всё считается на телефоне, как раньше;
//  - «Стенд» (stand) — счёт живёт на сервере команды, здесь только его копия для экрана (src/api).
// Режим «Стенд» не переживает перезапуск: cookie входа хранятся только в памяти, поэтому после перезапуска — снова вход.
import AsyncStorage from '@react-native-async-storage/async-storage'
import { create } from 'zustand'
import { createJSONStorage, persist } from 'zustand/middleware'

import { DEFAULT_API_URL } from '@/api/client'
import { newAccount } from '@/engine/bank'
import { PERSONA_IDS } from '@/engine/content'
import type { Account } from '@/engine/types'

export type ThemePref = 'system' | 'light' | 'dark'
export type Mode = 'offline' | 'stand'

interface AppState {
  hydrated: boolean
  mode: Mode | null
  apiUrl: string
  standUser: string | null
  personaId: string | null
  accounts: Record<string, Account>
  theme: ThemePref
  introSeen: boolean
  /** Дизайн карты «Старт» у каждого героя (id из components/card-designs); нет записи — обычная карта */
  cardDesign: Record<string, string>
  setHydrated: () => void
  /** Выбор режима на экране «Вход». null — вернуться на экран входа (герой сбрасывается). */
  setMode: (mode: Mode | null, standUser?: string | null) => void
  setApiUrl: (url: string) => void
  choosePersona: (id: string) => void
  /** Копия счёта со стенда (режим «Стенд»). */
  setAccount: (id: string, account: Account) => void
  logout: () => void
  resetPersona: (id: string) => void
  setTheme: (t: ThemePref) => void
  setCardDesign: (personaId: string, design: string | null) => void
  setIntroSeen: () => void
  /** Меняет копию счёта текущего героя и сохраняет её. Возвращает результат функции. Только «Демо без сети». */
  mutate: <T>(fn: (acc: Account) => T, personaId?: string) => T
}

const freshAccounts = () => Object.fromEntries(PERSONA_IDS.map((id) => [id, newAccount(id)]))

export const useApp = create<AppState>()(
  persist(
    (set, get) => ({
      hydrated: false,
      mode: null,
      apiUrl: DEFAULT_API_URL,
      standUser: null,
      personaId: null,
      accounts: freshAccounts(),
      theme: 'system',
      introSeen: false,
      cardDesign: {},
      setHydrated: () => set({ hydrated: true }),
      setMode: (mode, standUser = null) => set({ mode, standUser, personaId: null }),
      setApiUrl: (apiUrl) => set({ apiUrl }),
      // Счёт и прогресс героя сохраняются между входами, как на сайте; новый счёт — только если его ещё нет
      choosePersona: (id) => set((s) => ({ personaId: id, accounts: { ...s.accounts, [id]: s.accounts[id] ?? newAccount(id) } })),
      setAccount: (id, account) => set((s) => ({ accounts: { ...s.accounts, [id]: account } })),
      logout: () => set({ personaId: null }),
      resetPersona: (id) => set((s) => ({ accounts: { ...s.accounts, [id]: newAccount(id) } })),
      setTheme: (theme) => set({ theme }),
      setCardDesign: (personaId, design) =>
        set((s) => {
          const next = { ...s.cardDesign }
          if (design) next[personaId] = design
          else delete next[personaId]
          return { cardDesign: next }
        }),
      setIntroSeen: () => set({ introSeen: true }),
      mutate: (fn, personaId) => {
        const id = personaId ?? get().personaId
        if (!id) throw new Error('Герой не выбран')
        // Счёт — чистый JSON, поэтому копия через JSON (structuredClone есть не во всех движках JS)
        const copy: Account = JSON.parse(JSON.stringify(get().accounts[id] ?? newAccount(id)))
        const result = fn(copy)
        set((s) => ({ accounts: { ...s.accounts, [id]: copy } }))
        return result
      },
    }),
    {
      name: 'start-bank-v1',
      storage: createJSONStorage(() => AsyncStorage),
      partialize: (s) => {
        const offline = s.mode === 'offline'
        return {
          mode: offline ? s.mode : null,
          personaId: offline ? s.personaId : null,
          // Копии счетов со стенда на телефоне не храним — только офлайн-счета
          accounts: offline ? s.accounts : freshAccounts(),
          apiUrl: s.apiUrl,
          theme: s.theme,
          introSeen: s.introSeen,
          cardDesign: s.cardDesign,
        }
      },
      onRehydrateStorage: () => (state) => state?.setHydrated(),
    },
  ),
)

export const isStand = () => useApp.getState().mode === 'stand'

/** Счёт выбранного героя */
export function useAccount(): Account | null {
  return useApp((s) => (s.personaId ? s.accounts[s.personaId] ?? null : null))
}

export const getAccount = (): Account | null => {
  const s = useApp.getState()
  return s.personaId ? s.accounts[s.personaId] ?? null : null
}
