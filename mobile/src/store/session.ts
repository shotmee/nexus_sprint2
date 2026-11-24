// Вход на стенд, вход за героя, сброс. В режиме «Стенд» — как на сайте (AccountPicker.tsx): сессия героя
// (POST /api/session, C30/C53), счёт и прогресс героя живут на сервере у своего логина стенда; в режиме
// «Демо без сети» — на телефоне. Вход за героя ничего не стирает, начать заново — «Сбросить счёт героя».
import { router } from 'expo-router'
import { Platform } from 'react-native'

import { fetchAccount } from '@/api/account'
import { api, closeSession, configureApi, DEFAULT_API_URL, existingLogin, login, logout, openSession } from '@/api/client'
import { START_SUGGESTIONS } from '@/engine/assistant'
import { RAW_PERSONAS } from '@/engine/content'

import { useApp } from './app-store'
import { stopScenario } from './scenario-store'
import { useUi } from './ui-store'

// Вход на стенде истёк или его отозвали — любой запрос получит 401 auth_required, и мы вернёмся на экран входа
configureApi({
  onAuthRequired: () => {
    if (useApp.getState().mode !== 'stand') return
    stopScenario()
    useApp.getState().setMode(null)
    useUi.getState().notify('Вход на стенд истёк — войдите снова')
    router.replace('/login')
  },
})

/** Адрес стенда из настроек — до первого запроса (после чтения AsyncStorage). В браузере — всегда адрес страницы. */
export function applyApiUrl() {
  configureApi({ baseUrl: Platform.OS === 'web' ? DEFAULT_API_URL : useApp.getState().apiUrl })
}

/** Вход на стенд: логин и пароль уходят только в запрос входа и нигде не сохраняются. */
export async function standLogin(apiUrl: string, username: string, password: string) {
  useApp.getState().setApiUrl(apiUrl)
  applyApiUrl()
  const user = await login(username, password)
  useApp.getState().setMode('stand', user)
}

/** Веб-версия: вход на сайт стенда уже выполнен — режим «Стенд» без пароля. Возвращает логин или undefined. */
export async function resumeStand(): Promise<string | null | undefined> {
  applyApiUrl()
  const user = await existingLogin().catch(() => undefined)
  return user
}

export function continueStand(user: string | null) {
  useApp.getState().setMode('stand', user)
}

export function chooseOffline() {
  useApp.getState().setMode('offline')
}

/** Выйти со стенда или из демо — на экран выбора режима. */
export async function leaveMode() {
  const { mode, personaId } = useApp.getState()
  stopScenario()
  useApp.getState().setMode(null)
  if (mode === 'stand') {
    if (personaId) await closeSession(personaId).catch(() => {})
    await logout().catch(() => {})
  }
}

function greet(id: string) {
  useUi.getState().resetBit(
    `Здравствуйте, ${RAW_PERSONAS[id].name}! Я Снежа, помощница раздела «Старт». Подскажу, если с деньгами происходит что-то странное, и отвечу на вопросы.`,
    START_SUGGESTIONS,
  )
}

/** Вход за героя: прогресс с прошлого раза сохраняется. На стенде — сессия героя и загрузка копии его счёта. */
export async function enterAs(id: string): Promise<void> {
  stopScenario()
  const app = useApp.getState()
  if (app.mode === 'stand') {
    await openSession(id)
    const account = await fetchAccount(id)
    app.setAccount(id, account)
    useApp.setState({ personaId: id })
  } else {
    app.choosePersona(id)
  }
  greet(id)
}

export async function resetCurrent() {
  const { personaId: id, mode } = useApp.getState()
  if (!id) return
  stopScenario()
  if (mode === 'stand') {
    await api.resetPersona(id)
    useApp.getState().setAccount(id, await fetchAccount(id))
  } else {
    useApp.getState().resetPersona(id)
  }
  useUi.getState().notify('Аккаунт сброшен к исходному состоянию')
}
