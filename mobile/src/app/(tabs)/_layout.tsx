import { Redirect } from 'expo-router'

import AppTabs from '@/components/app-tabs'
import { useApp } from '@/store/app-store'

// Четыре раздела — по образцу структуры ВТБ Онлайн 2026 («Расти», «Живи», «Почувствуй заботу»):
// Главная · Платежи · Расти (истории, квест, копилка) · Забота (Щит, «Безопасный выход», Снежа)
export default function TabsLayout() {
  const personaId = useApp((s) => s.personaId)
  const mode = useApp((s) => s.mode)
  // Сначала режим (стенд или без сети), потом герой
  if (!mode) return <Redirect href="/login" />
  if (!personaId) return <Redirect href="/welcome" />
  return <AppTabs />
}
