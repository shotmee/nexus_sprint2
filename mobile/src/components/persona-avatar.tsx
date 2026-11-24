// Аватары героев — рисованные портреты в цветах «Старта» (синий из лого на светло-голубом).
// Те же картинки на сайте — frontend/src/components/PersonaAvatar.tsx.
import { Image, type ImageSourcePropType } from 'react-native'

const PORTRAIT: Record<string, ImageSourcePropType> = {
  artem: require('../../assets/images/personas/artem.png'),
  dima: require('../../assets/images/personas/dima.png'),
  katya: require('../../assets/images/personas/katya.png'),
  sonya: require('../../assets/images/personas/sonya.png'),
  lev: require('../../assets/images/personas/lev.png'),
}

/** «Играть за Артёма» — имя героя в винительном падеже */
export const ACCUSATIVE: Record<string, string> = { artem: 'Артёма', dima: 'Диму', katya: 'Катю', sonya: 'Соню', lev: 'Льва' }

export function PersonaAvatar({ id, size = 48, frame = 'circle' }: { id: string; size?: number; frame?: 'circle' | 'squircle' | 'none' }) {
  const radius = frame === 'circle' ? size / 2 : frame === 'squircle' ? size * 0.3 : 0
  return (
    <Image
      source={PORTRAIT[id] ?? PORTRAIT.artem}
      style={{ width: size, height: size, borderRadius: radius, backgroundColor: '#e8edff' }}
      accessibilityIgnoresInvertColors
    />
  )
}
