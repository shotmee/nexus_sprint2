// Короткое сообщение внизу экрана: «Перевод отменён», «Зачислено 1 500 ₽».
import { useEffect } from 'react'
import { StyleSheet } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'

import { useUi } from '@/store/ui-store'
import { useTheme } from '@/theme/use-theme'

import { T } from './ui/text'
import { Enter } from '@/components/ui/enter'
import { playFor, Snezha } from './snezha'

export function ToastHost() {
  const toast = useUi((s) => s.toast)
  const hide = useUi((s) => s.hideToast)
  const insets = useSafeAreaInsets()
  const { c } = useTheme()

  useEffect(() => {
    if (!toast) return
    const t = setTimeout(hide, toast.emotion ? 4500 : 3200)
    return () => clearTimeout(t)
  }, [toast, hide])

  if (!toast) return null
  return (
    <Enter
      key={toast.id}
      pointerEvents="none"
      style={[styles.toast, { bottom: insets.bottom + 96, backgroundColor: c.night, shadowColor: c.shadow }, toast.emotion ? styles.withSnezha : null]}
    >
      {toast.emotion ? (
        <Snezha emotion={toast.emotion} crop="bust" height={92} playMs={playFor(toast.emotion)} style={styles.snezha} />
      ) : null}
      <T variant="bodyStrong" color="#fff" center={!toast.emotion} style={toast.emotion ? { flexShrink: 1 } : undefined}>
        {toast.text}
      </T>
    </Enter>
  )
}

const styles = StyleSheet.create({
  toast: {
    position: 'absolute',
    alignSelf: 'center',
    maxWidth: '88%',
    paddingHorizontal: 18,
    paddingVertical: 13,
    borderRadius: 18,
    zIndex: 800,
    shadowOpacity: 0.25,
    shadowRadius: 20,
    shadowOffset: { width: 0, height: 10 },
    elevation: 10,
  },
  // Снежа слева, срез — по нижнему краю тоста; голова выглядывает над ним
  withSnezha: { flexDirection: 'row', alignItems: 'center', minHeight: 60, paddingLeft: 116 },
  snezha: { position: 'absolute', left: 6, bottom: 0 },
})
