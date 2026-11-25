// Смена героя — шторка со всеми пятью персонажами. Счёт и прогресс героя сохраняются между входами (сброс — в профиле).
import { router } from 'expo-router'
import { useState } from 'react'
import { ActivityIndicator, ScrollView, StyleSheet, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'

import { errorText } from '@/api/client'
import { PersonaAvatar } from '@/components/persona-avatar'
import { Icon } from '@/components/ui/icon'
import { PressableScale } from '@/components/ui/pressable-scale'
import { T } from '@/components/ui/text'
import { PERSONA_IDS, PERSONA_TAGS, RAW_PERSONAS } from '@/engine/content'
import { useApp } from '@/store/app-store'
import { enterAs, leaveMode } from '@/store/session'
import { useUi } from '@/store/ui-store'
import { alpha, useTheme } from '@/theme/use-theme'
import { Enter } from '@/components/ui/enter'

export default function Accounts() {
  const { c } = useTheme()
  const insets = useSafeAreaInsets()
  const current = useApp((s) => s.personaId)
  const mode = useApp((s) => s.mode)
  const [busy, setBusy] = useState<string | null>(null)

  const switchTo = async (id: string) => {
    if (busy) return
    setBusy(id)
    useUi.getState().set({ loading: `Открываем счёт: ${RAW_PERSONAS[id]?.name ?? 'герой'}…` })
    try {
      await enterAs(id)
      router.dismissAll()
    } catch (e) {
      useUi.getState().fail(errorText(e))
    } finally {
      setBusy(null)
      useUi.getState().set({ loading: null })
    }
  }
  return (
    <ScrollView style={{ backgroundColor: c.surface }} contentContainerStyle={[styles.root, { paddingBottom: insets.bottom + 18 }]}>
      <T variant="h2">Сменить героя</T>
      <T variant="small" muted style={{ marginTop: 4, marginBottom: 14 }}>
        У каждого героя свой сценарий. Счёт, опыт и пройденные истории сохраняются между входами.
      </T>
      {PERSONA_IDS.map((id, i) => {
        const p = RAW_PERSONAS[id]
        const on = id === current
        return (
          <Enter key={id}>
            <PressableScale
              haptic
              onPress={() => switchTo(id)}
              style={[styles.row, { backgroundColor: on ? alpha(c.brand, 0.08) : 'transparent', borderColor: on ? alpha(c.brand, 0.35) : 'transparent' }]}
            >
              <PersonaAvatar id={id} size={52} frame="squircle" />
              <View style={{ flex: 1 }}>
                <T variant="title">
                  {p.name}, {p.age}
                </T>
                <T variant="small" muted>
                  {PERSONA_TAGS[id]}
                </T>
              </View>
              {busy === id ? (
                <ActivityIndicator color={c.brand} />
              ) : on ? (
                <Icon name="check" size={20} color={c.brand} strokeWidth={2.6} />
              ) : (
                <Icon name="chevron" color={c.muted} />
              )}
            </PressableScale>
          </Enter>
        )
      })}
      <PressableScale
        onPress={() => {
          useApp.getState().logout()
          router.dismissAll()
          router.replace('/welcome')
        }}
        style={styles.exit}
      >
        <Icon name="logout" size={18} color={c.muted} />
        <T variant="bodyStrong" muted>
          На экран выбора героя
        </T>
      </PressableScale>
      <PressableScale
        onPress={async () => {
          await leaveMode()
          router.dismissAll()
          router.replace('/login')
        }}
        style={[styles.exit, { marginTop: 0 }]}
      >
        <Icon name="lock" size={18} color={c.muted} />
        <T variant="bodyStrong" muted>
          {mode === 'stand' ? 'Выйти со стенда' : 'Сменить режим'}
        </T>
      </PressableScale>
    </ScrollView>
  )
}

const styles = StyleSheet.create({
  root: { padding: 22 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 14, padding: 12, borderRadius: 20, borderWidth: 1.5 },
  exit: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8, marginTop: 14, paddingVertical: 12 },
})
