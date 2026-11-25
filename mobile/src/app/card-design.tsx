// Окно «Дизайн карты» с главной: выбрать рисунок карты «Старт», не заходя в профиль
import { router } from 'expo-router'

import { CardDesignPicker } from '@/components/card-design-picker'
import { SheetScreen } from '@/components/sheet-screen'
import { T } from '@/components/ui/text'
import { useAccount } from '@/store/app-store'
import { useTheme } from '@/theme/use-theme'

export default function CardDesign() {
  const { c } = useTheme()
  const acc = useAccount()
  if (!acc) return null
  return (
    <SheetScreen title="Дизайн карты">
      <T variant="small" color={c.muted} style={{ marginBottom: 14 }}>
        Рисунок карты «Старт» со Снежей. Выбор сохраняется на этом телефоне.
      </T>
      <CardDesignPicker personaId={acc.persona.id} onPick={() => router.back()} />
    </SheetScreen>
  )
}
