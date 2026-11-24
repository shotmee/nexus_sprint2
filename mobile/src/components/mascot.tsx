// Снежа — маскот помощницы: голова снежного барса в шарфе (mascot/icon_snezha). Тревога — красное кольцо вокруг.
// То же на сайте — frontend/src/components/Assistant.tsx (Mascot).
import { Image } from 'expo-image'
import { View } from 'react-native'

import { useTheme } from '@/theme/use-theme'

const SNEZHA = require('../../assets/images/mascot/snezha.webp')

export function Mascot({ size = 44, mood = 'calm' }: { size?: number; mood?: 'calm' | 'alert' }) {
  const { c } = useTheme()
  return (
    <View style={{ width: size, height: size }} accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
      <Image source={SNEZHA} contentFit="cover" transition={0} style={{ width: size, height: size, borderRadius: size / 2 }} />
      <View
        pointerEvents="none"
        style={{
          position: 'absolute',
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          borderRadius: size / 2,
          borderWidth: mood === 'alert' ? 2 : 1,
          borderColor: mood === 'alert' ? c.riskHigh : c.line,
        }}
      />
    </View>
  )
}
