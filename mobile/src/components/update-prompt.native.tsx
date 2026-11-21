// Обновления по воздуху (EAS Update, mobile/README.md). APK при запуске сам проверяет канал и скачивает новую версию
// в фоне; применилась бы она только после полного закрытия приложения — Android часто держит его в памяти, и
// обновление выглядело бы «непришедшим». Поэтому, как только версия скачана, спрашиваем, перезапустить ли сейчас.
// В Expo Go и в режиме разработки обновления выключены (Updates.isEnabled = false) — там ничего не показываем.
import * as Updates from 'expo-updates'
import { useEffect, useRef } from 'react'
import { Alert } from 'react-native'

function Prompt() {
  const { isUpdatePending } = Updates.useUpdates()
  const asked = useRef(false)
  useEffect(() => {
    if (!isUpdatePending || asked.current) return
    asked.current = true
    Alert.alert('Вышла новая версия', 'Приложение перезапустится: вход на стенд и начатый сценарий придётся повторить.', [
      { text: 'Позже', style: 'cancel' },
      { text: 'Перезапустить', onPress: () => void Updates.reloadAsync().catch(() => {}) },
    ])
  }, [isUpdatePending])
  return null
}

export function UpdatePrompt() {
  return Updates.isEnabled ? <Prompt /> : null
}
