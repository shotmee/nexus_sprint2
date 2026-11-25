// Выбор дизайна карты «Старт»: сетка с превью. Используется в профиле и в окне «Дизайн карты» с главной.
import { LinearGradient } from 'expo-linear-gradient'
import { Image, StyleSheet, View } from 'react-native'

import { CARD_COLORS } from '@/components/balance-card'
import { ART_FILL, CARD_DESIGNS, findCardDesign } from '@/components/card-designs'
import { PressableScale } from '@/components/ui/pressable-scale'
import { T } from '@/components/ui/text'
import { useApp } from '@/store/app-store'
import { fonts } from '@/theme/tokens'
import { useTheme } from '@/theme/use-theme'

export function CardDesignPicker({ personaId, onPick }: { personaId: string; onPick?: () => void }) {
  const { c } = useTheme()
  const current = useApp((s) => s.cardDesign[personaId])
  const setCardDesign = useApp((s) => s.setCardDesign)
  const design = findCardDesign(current)
  return (
    <View style={styles.designs}>
      {[{ id: null, title: 'Обычная', image: null }, ...CARD_DESIGNS].map((d) => {
        const on = (design?.id ?? null) === d.id
        return (
          <PressableScale
            key={d.id ?? 'base'}
            onPress={() => {
              setCardDesign(personaId, d.id)
              onPick?.()
            }}
            style={styles.design}
            accessibilityRole="button"
            accessibilityState={{ selected: on }}
            accessibilityLabel={`Дизайн карты: ${d.title}`}
          >
            <View style={[styles.designCard, { borderColor: on ? c.brand : 'transparent' }]}>
              {d.image ? (
                <Image source={d.image} style={ART_FILL} resizeMode="cover" />
              ) : (
                <LinearGradient colors={CARD_COLORS.start} start={{ x: 0, y: 0 }} end={{ x: 1.1, y: 1.2 }} style={StyleSheet.absoluteFill} />
              )}
            </View>
            <T variant="caption" style={{ fontFamily: on ? fonts.semibold : undefined, color: on ? c.brand : c.ink }}>
              {d.title}
            </T>
          </PressableScale>
        )
      })}
    </View>
  )
}

const styles = StyleSheet.create({
  designs: { flexDirection: 'row', flexWrap: 'wrap', gap: 12 },
  design: { width: '47.8%', gap: 6 },
  designCard: { width: '100%', aspectRatio: 1.586, borderRadius: 14, overflow: 'hidden', borderWidth: 3 },
})
