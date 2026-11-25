// Загрузка на весь экран: Снежа думает и полоса прогресса (вход за героя, смена героя — ui-store.loading).
// Появляется, только если загрузка дольше 0,2 с: без сети вход мгновенный, и заставка бы мигнула.
import { useEffect, useState } from 'react'
import { StyleSheet, View } from 'react-native'

import { useUi } from '@/store/ui-store'
import { useTheme } from '@/theme/use-theme'

import { SnezhaLoaderInline } from './snezha'
import { Enter } from '@/components/ui/enter'

export function LoaderHost() {
  const loading = useUi((s) => s.loading)
  const [shown, setShown] = useState<string | null>(null)
  useEffect(() => {
    if (!loading) return setShown(null)
    const t = setTimeout(() => setShown(loading), 200)
    return () => clearTimeout(t)
  }, [loading])
  const { c } = useTheme()
  if (!shown) return null
  return (
    <Enter kind="fade" style={[StyleSheet.absoluteFill, styles.root, { backgroundColor: c.page }]}>
      <View style={styles.center}>
        <SnezhaLoaderInline text={shown} />
      </View>
    </Enter>
  )
}

const styles = StyleSheet.create({
  root: { zIndex: 960, alignItems: 'center', justifyContent: 'center' },
  center: { paddingHorizontal: 24 },
})
