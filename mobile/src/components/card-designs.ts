// Дизайны карты «Старт» с маскотом — снежным барсом (концепты команды). Без логотипов банка и платёжной системы.
// Те же дизайны на сайте — frontend/src/components/CardDesigns.tsx. Выбор хранится на телефоне у каждого героя (store).
import type { ImageSourcePropType } from 'react-native'

export interface CardDesign {
  id: string
  title: string
  image: ImageSourcePropType
}

export const CARD_DESIGNS: CardDesign[] = [
  { id: 'clouds', title: 'Облака', image: require('../../assets/images/cards/clouds.jpg') },
  { id: 'friends', title: 'Барсы', image: require('../../assets/images/cards/friends.jpg') },
  { id: 'pixel', title: 'Пиксели', image: require('../../assets/images/cards/pixel.jpg') },
  { id: 'neon', title: 'Неон', image: require('../../assets/images/cards/neon.jpg') },
  { id: 'ink', title: 'Тушь', image: require('../../assets/images/cards/ink.jpg') },
  { id: 'ribbons', title: 'Ленты', image: require('../../assets/images/cards/ribbons.jpg') },
  { id: 'miami', title: 'Майами', image: require('../../assets/images/cards/miami.jpg') },
  { id: 'paw', title: 'Привет', image: require('../../assets/images/cards/paw.jpg') },
  { id: 'violet', title: 'Фиолет', image: require('../../assets/images/cards/violet.jpg') },
  { id: 'night', title: 'Ночной город', image: require('../../assets/images/cards/night.jpg') },
  { id: 'snow', title: 'Снежинки', image: require('../../assets/images/cards/snow.jpg') },
  { id: 'space', title: 'Космос', image: require('../../assets/images/cards/space.jpg') },
]

export const findCardDesign = (id: string | null | undefined): CardDesign | null => CARD_DESIGNS.find((d) => d.id === id) ?? null

/** Картинка карты на всю рамку. width/height нужны веб-версии: без них react-native-web берёт размер файла (1000×630). */
export const ART_FILL = { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, width: '100%', height: '100%' } as const
