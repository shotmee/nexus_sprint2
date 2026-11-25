// Иллюстрации историй: рисованные 2D-картинки со Снежей (assets/images/stories, те же, что на сайте — frontend/src/assets/stories).
// Векторные сцены ниже — запасной вариант для истории без картинки. Фон светлый и одинаковый у всех историй; текст — STORY_INK.
import type { ReactNode } from 'react'
import { Image, type ImageSourcePropType } from 'react-native'
import Svg, { Circle, Ellipse, G, Path, Rect, Text as SvgText } from 'react-native-svg'

type Pal = {
  blob: string; a: string; a2: string; b: string; coral: string; pink: string; pinkDark: string
  mint: string; butter: string; butterDark: string; ink: string; skin: string; white: string
}

const P: Pal = {
  blob: '#d8deff', a: '#5566ff', a2: '#a8b2ff', b: '#68c8f2', coral: '#ff7d6e', pink: '#ffb1b8', pinkDark: '#f28893',
  mint: '#52c793', butter: '#ffc95c', butterDark: '#e3a336', ink: '#232a66', skin: '#f7c6a2', white: '#ffffff',
}

export const STORY_BG = '#e5e6fc'
export const STORY_INK = P.ink

/** Совместимость со старым API: фон у всех историй один, светлый */
export const storyTheme = (_id?: string) => ({ from: STORY_BG, to: STORY_BG, glow: P.a2 })

const ART: Record<string, ImageSourcePropType> = {
  broker_account: require('../../assets/images/stories/broker_account.webp'),
  budget_503020: require('../../assets/images/stories/budget_503020.webp'),
  compound_interest: require('../../assets/images/stories/compound_interest.webp'),
  crypto_myth: require('../../assets/images/stories/crypto_myth.webp'),
  crypto_p2p: require('../../assets/images/stories/crypto_p2p.webp'),
  deposit_savings: require('../../assets/images/stories/deposit_savings.webp'),
  dont_share_card: require('../../assets/images/stories/dont_share_card.webp'),
  goal_piggybank: require('../../assets/images/stories/goal_piggybank.webp'),
  inflation: require('../../assets/images/stories/inflation.webp'),
  invest_basics: require('../../assets/images/stories/invest_basics.webp'),
  invest_scam: require('../../assets/images/stories/invest_scam.webp'),
  invest_tax: require('../../assets/images/stories/invest_tax.webp'),
  ndfl: require('../../assets/images/stories/ndfl.webp'),
  pushkin_scam: require('../../assets/images/stories/pushkin_scam.webp'),
  quest: require('../../assets/images/stories/quest.webp'),
  risk_return: require('../../assets/images/stories/risk_return.webp'),
  safe_exit: require('../../assets/images/stories/safe_exit.webp'),
  spot_fraud: require('../../assets/images/stories/spot_fraud.webp'),
  subscriptions: require('../../assets/images/stories/subscriptions.webp'),
}

export function StoryArt({ id, size = 200 }: { id: string; uid?: string; size?: number }) {
  if (ART[id]) return <Image source={ART[id]} style={{ width: size, height: size }} resizeMode="contain" accessibilityIgnoresInvertColors />
  const scene = SCENE[id] ?? SCENE.dont_share_card
  return (
    <Svg width={size} height={size} viewBox="0 0 200 200">
      {scene(P)}
    </Svg>
  )
}

const Spark = ({ x, y, r, fill }: { x: number; y: number; r: number; fill: string }) => (
  <Path d={`M${x} ${y - r}q1.4 ${r - 1.4} ${r} ${r}q-${r - 1.4} 1.4-${r} ${r}q-1.4-${r - 1.4}-${r}-${r}q${r - 1.4}-1.4 ${r}-${r}z`} fill={fill} />
)

const SCENE: Record<string, (p: Pal) => ReactNode> = {
  // Удочка вытаскивает карту из ноутбука: крючок продет в отверстие карты
  dont_share_card: (p) => (
    <G>
      <Circle cx="112" cy="78" r="64" fill={p.blob} />
      <Rect x="14" y="134" width="172" height="5" rx="2.5" fill={p.a2} />
      {/* ноутбук */}
      <Rect x="52" y="62" width="100" height="68" rx="8" fill={p.ink} />
      <Rect x="58" y="68" width="88" height="56" rx="4" fill={p.white} />
      <Rect x="64" y="96" width="34" height="5" rx="2.5" fill={p.a2} />
      <Rect x="64" y="106" width="24" height="5" rx="2.5" fill={p.a2} />
      <Rect x="104" y="96" width="34" height="18" rx="4" fill="#eef1ff" />
      <Circle cx="113" cy="105" r="3" fill={p.a} />
      <Path d="M40 130h124l-8 6H48z" fill={p.a2} />
      <Path d="M86 130h32l-2 3H88z" fill={p.a} opacity="0.5" />
      {/* карта, вытянутая из экрана */}
      <G>
        <Rect x="88" y="30" width="62" height="40" rx="7" fill={p.coral} />
        <Rect x="96" y="44" width="14" height="10" rx="2.5" fill={p.butter} />
        <Rect x="96" y="60" width="30" height="4" rx="2" fill={p.white} opacity="0.85" />
        <Rect x="130" y="60" width="12" height="4" rx="2" fill={p.white} opacity="0.85" />
        <Circle cx="98" cy="36" r="3.4" fill={p.blob} />
      </G>
      {/* удочка и леска с крючком через отверстие */}
      <Path d="M6 46L64 14" stroke={p.ink} strokeWidth="4" strokeLinecap="round" />
      <Circle cx="16" cy="41" r="4" fill={p.a} />
      <Path d="M64 14Q86 10 98 28" fill="none" stroke={p.ink} strokeWidth="1.4" />
      <Path d="M98 28v8a3.5 3.5 0 0 0 7 0v-2" fill="none" stroke={p.ink} strokeWidth="2.2" strokeLinecap="round" />
      {/* предупреждение */}
      <Path d="M170 22l14 25h-28z" fill={p.butter} />
      <Path d="M170 31v7M170 42v.5" stroke={p.ink} strokeWidth="3" strokeLinecap="round" />
      <Spark x={36} y={92} r={5} fill={p.a2} />
    </G>
  ),
  // Мошенник в маске выглядывает из-за телефона с подозрительной перепиской
  spot_fraud: (p) => (
    <G>
      <Circle cx="96" cy="76" r="62" fill={p.blob} />
      <Ellipse cx="104" cy="138" rx="74" ry="4" fill={p.a2} opacity="0.7" />
      {/* мошенник за телефоном */}
      <Path d="M114 138q2-34 34-38q32 4 34 38z" fill={p.ink} />
      <Path d="M138 101l10 12 10-12" fill="none" stroke="#3a4078" strokeWidth="3" />
      <Rect x="140" y="88" width="16" height="14" fill={p.skin} />
      <Circle cx="148" cy="80" r="17" fill={p.skin} />
      <Path d="M130 79a18 18 0 0 1 36 0z" fill={p.a} />
      <Rect x="130" y="73" width="36" height="5" fill={p.a2} />
      <Circle cx="148" cy="60" r="4.5" fill={p.a2} />
      <Rect x="131" y="80" width="34" height="9" rx="4.5" fill={p.ink} />
      <Circle cx="142" cy="84.5" r="2.2" fill={p.white} />
      <Circle cx="154" cy="84.5" r="2.2" fill={p.white} />
      <Path d="M143 95q5 3 10 0" stroke="#c98d6c" strokeWidth="2" fill="none" strokeLinecap="round" />
      {/* телефон */}
      <Rect x="54" y="22" width="74" height="114" rx="12" fill={p.ink} />
      <Rect x="59" y="29" width="64" height="100" rx="8" fill={p.white} />
      <Rect x="80" y="33" width="22" height="4" rx="2" fill={p.ink} />
      <Rect x="64" y="44" width="40" height="13" rx="6" fill={p.a2} />
      <Rect x="80" y="63" width="38" height="13" rx="6" fill={p.b} />
      <Rect x="64" y="82" width="48" height="24" rx="6" fill={p.coral} />
      <Rect x="70" y="88" width="34" height="4" rx="2" fill={p.white} />
      <Rect x="70" y="96" width="22" height="4" rx="2" fill={p.white} />
      <Circle cx="129" cy="104" r="7" fill={p.skin} />
      {/* знак внимания */}
      <Circle cx="40" cy="40" r="14" fill={p.butter} />
      <Path d="M40 32v9M40 46v.5" stroke={p.ink} strokeWidth="3.5" strokeLinecap="round" />
      <Spark x={174} y={30} r={5} fill={p.a2} />
    </G>
  ),
  // Щит с галочкой и спасательный круг — помощь, когда уже влип
  safe_exit: (p) => (
    <G>
      <Circle cx="100" cy="78" r="62" fill={p.blob} />
      <Ellipse cx="100" cy="138" rx="70" ry="4" fill={p.a2} opacity="0.7" />
      <Circle cx="66" cy="100" r="30" fill="none" stroke={p.white} strokeWidth="15" />
      <Circle cx="66" cy="100" r="30" fill="none" stroke={p.coral} strokeWidth="15" strokeDasharray="23.6 23.6" transform="rotate(-20 66 100)" />
      <Path d="M36 100a30 30 0 0 1 8-20" stroke={p.white} strokeOpacity="0.6" strokeWidth="3" fill="none" strokeLinecap="round" />
      <Path d="M124 30l40 14v30c0 28-19 44-40 54c-21-10-40-26-40-54V44z" fill={p.a} />
      <Path d="M124 30v98c-21-10-40-26-40-54V44z" fill={p.white} opacity="0.18" />
      <Path d="M108 78l11 11 22-24" stroke={p.white} strokeWidth="7" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      <Spark x={170} y={28} r={6} fill={p.butter} />
      <Spark x={34} y={44} r={5} fill={p.a2} />
      <Spark x={176} y={110} r={4} fill={p.b} />
    </G>
  ),
  // Копилка, в которую падают монеты, и флажок цели
  goal_piggybank: (p) => (
    <G>
      <Circle cx="100" cy="78" r="62" fill={p.blob} />
      <Ellipse cx="96" cy="138" rx="66" ry="4" fill={p.a2} opacity="0.7" />
      <Rect x="66" y="112" width="13" height="24" rx="5" fill={p.pinkDark} />
      <Rect x="108" y="112" width="13" height="24" rx="5" fill={p.pinkDark} />
      <Path d="M48 96q-12-2-12 8" stroke={p.pinkDark} strokeWidth="4" fill="none" strokeLinecap="round" />
      <Ellipse cx="94" cy="98" rx="48" ry="34" fill={p.pink} />
      <Path d="M62 74q30-14 64 0" stroke={p.white} strokeOpacity="0.55" strokeWidth="5" fill="none" strokeLinecap="round" />
      <Ellipse cx="141" cy="98" rx="10" ry="12" fill={p.pinkDark} />
      <Circle cx="138" cy="94" r="2.2" fill={p.ink} />
      <Circle cx="138" cy="102" r="2.2" fill={p.ink} />
      <Circle cx="118" cy="86" r="3.6" fill={p.ink} />
      <Rect x="82" y="64" width="26" height="5" rx="2.5" fill={p.ink} opacity="0.75" />
      {[
        [95, 50, 10],
        [112, 30, 8],
        [86, 22, 7],
      ].map(([x, y, r]) => (
        <G key={x}>
          <Circle cx={x} cy={y} r={r} fill={p.butter} />
          <Circle cx={x} cy={y} r={r - 3} fill="none" stroke={p.butterDark} strokeWidth="1.6" />
        </G>
      ))}
      <Path d="M162 136V58" stroke={p.ink} strokeWidth="3.5" strokeLinecap="round" />
      <Path d="M163 58h24l-7 10 7 10h-24z" fill={p.mint} />
      <Spark x={40} y={40} r={5} fill={p.a2} />
    </G>
  ),
  // Чат с двумя вариантами ответа и большим «?»
  quest: (p) => (
    <G>
      <Circle cx="100" cy="72" r="60" fill={p.blob} />
      <Ellipse cx="100" cy="132" rx="68" ry="4" fill={p.a2} opacity="0.7" />
      <Rect x="38" y="24" width="112" height="104" rx="14" fill={p.white} />
      <Rect x="38" y="24" width="112" height="18" rx="9" fill={p.a2} />
      <Circle cx="50" cy="33" r="4" fill={p.white} />
      <Rect x="48" y="50" width="62" height="16" rx="8" fill="#eef1ff" />
      <Rect x="54" y="56" width="44" height="4" rx="2" fill={p.a2} />
      <Rect x="58" y="76" width="82" height="18" rx="9" fill={p.mint} />
      <Path d="M66 85l4 4 8-8" stroke={p.white} strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      <Rect x="84" y="83" width="46" height="4" rx="2" fill={p.white} />
      <Rect x="58" y="100" width="82" height="18" rx="9" fill={p.coral} />
      <Path d="M66 105l7 7M73 105l-7 7" stroke={p.white} strokeWidth="3" strokeLinecap="round" />
      <Rect x="84" y="107" width="46" height="4" rx="2" fill={p.white} />
      <Circle cx="158" cy="34" r="20" fill={p.butter} />
      <SvgText x="158" y="43" textAnchor="middle" fontSize="25" fontWeight="800" fill={p.ink} fontFamily="Manrope, sans-serif">?</SvgText>
      <Spark x={28} y={92} r={5} fill={p.a2} />
    </G>
  ),
  // Расчётный листок: пришло меньше — 13% ушли в налог
  ndfl: (p) => (
    <G>
      <Circle cx="104" cy="74" r="60" fill={p.blob} />
      <Ellipse cx="100" cy="132" rx="68" ry="4" fill={p.a2} opacity="0.7" />
      <G transform="rotate(-6 100 76)">
        <Rect x="60" y="22" width="82" height="104" rx="10" fill={p.white} />
        <Rect x="70" y="34" width="62" height="16" rx="5" fill={p.mint} />
        <SvgText x="101" y="46" textAnchor="middle" fontSize="11" fontWeight="800" fill={p.white} fontFamily="Manrope, sans-serif">+15 000 ₽</SvgText>
        {[60, 72, 84, 96].map((y) => <Rect key={y} x="70" y={y} width={y === 96 ? 36 : 58} height="5" rx="2.5" fill={p.a2} />)}
      </G>
      {[0, 1, 2].map((k) => (
        <G key={k}>
          <Ellipse cx="56" cy={122 - k * 9} rx="20" ry="6" fill={p.butterDark} />
          <Ellipse cx="56" cy={119 - k * 9} rx="20" ry="6" fill={p.butter} />
        </G>
      ))}
      <Path d="M140 64q14 0 20-14" fill="none" stroke={p.ink} strokeOpacity="0.4" strokeWidth="2" strokeDasharray="3 4" />
      <Rect x="144" y="22" width="44" height="26" rx="13" fill={p.coral} />
      <SvgText x="166" y="40" textAnchor="middle" fontSize="13" fontWeight="800" fill={p.white} fontFamily="Manrope, sans-serif">−13%</SvgText>
    </G>
  ),
  // Телефон с подписками и стрелка-петля: списывается каждый месяц
  subscriptions: (p) => (
    <G>
      <Circle cx="100" cy="74" r="60" fill={p.blob} />
      <Ellipse cx="100" cy="132" rx="62" ry="4" fill={p.a2} opacity="0.7" />
      <Rect x="64" y="16" width="72" height="114" rx="12" fill={p.ink} />
      <Rect x="69" y="23" width="62" height="100" rx="8" fill={p.white} />
      {([
        [p.coral, 36],
        [p.a, 58],
        [p.mint, 80],
      ] as [string, number][]).map(([c, y]) => (
        <G key={y}>
          <Rect x="75" y={y} width="50" height="16" rx="6" fill="#eef1ff" />
          <Circle cx="83" cy={y + 8} r="5" fill={c} />
          <Rect x="92" y={y + 6} width="26" height="4" rx="2" fill={p.a2} />
        </G>
      ))}
      <Circle cx="152" cy="96" r="22" fill={p.a} />
      <Path d="M142 96a10 10 0 1 1 4 8M142 96v-7M142 96h7" stroke={p.white} strokeWidth="3.5" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      <Circle cx="46" cy="58" r="9" fill={p.butter} />
      <Circle cx="40" cy="88" r="7" fill={p.butter} />
      <Spark x={168} y={34} r={5} fill={p.a2} />
    </G>
  ),
  // Карточка с кольцевой диаграммой 50/30/20 и легендой
  budget_503020: (p) => {
    const arc = (s0: number, e0: number, color: string) => {
      const r = 30
      const a0 = ((s0 - 90) * Math.PI) / 180
      const a1 = ((e0 - 90) * Math.PI) / 180
      return <Path d={`M${78 + r * Math.cos(a0)} ${72 + r * Math.sin(a0)}A${r} ${r} 0 ${e0 - s0 > 180 ? 1 : 0} 1 ${78 + r * Math.cos(a1)} ${72 + r * Math.sin(a1)}`} fill="none" stroke={color} strokeWidth="14" />
    }
    return (
      <G>
        <Circle cx="100" cy="74" r="60" fill={p.blob} />
        <Ellipse cx="100" cy="132" rx="68" ry="4" fill={p.a2} opacity="0.7" />
        <Rect x="32" y="28" width="136" height="96" rx="14" fill={p.white} />
        {arc(2, 178, p.a)}
        {arc(182, 286, p.b)}
        {arc(290, 358, p.butter)}
        <SvgText x="78" y="77" textAnchor="middle" fontSize="11" fontWeight="800" fill={p.ink} fontFamily="Manrope, sans-serif">₽</SvgText>
        {([
          [p.a, 50, '50'],
          [p.b, 70, '30'],
          [p.butter, 90, '20'],
        ] as [string, number, string][]).map(([c, y, t]) => (
          <G key={t}>
            <Circle cx="122" cy={y} r="5" fill={c} />
            <SvgText x="132" y={y + 4} fontSize="12" fontWeight="800" fill={p.ink} fontFamily="Manrope, sans-serif">{t}%</SvgText>
          </G>
        ))}
        <Spark x={170} y={24} r={6} fill={p.butter} />
      </G>
    )
  },
  // Билет «Пушкинской» и наличные-приманка: обмен перечёркнут
  pushkin_scam: (p) => (
    <G>
      <Circle cx="100" cy="74" r="60" fill={p.blob} />
      <Ellipse cx="100" cy="132" rx="68" ry="4" fill={p.a2} opacity="0.7" />
      <G transform="rotate(-8 74 70)">
        <Path d="M30 44h88v18a9 9 0 0 0 0 18v18H30V80a9 9 0 0 0 0-18z" fill={p.a} />
        <Path d="M94 48v46" stroke={p.white} strokeOpacity="0.6" strokeWidth="2" strokeDasharray="4 4" />
        <Rect x="40" y="56" width="40" height="6" rx="3" fill={p.white} />
        <Rect x="40" y="68" width="28" height="5" rx="2.5" fill={p.white} opacity="0.7" />
        <Circle cx="106" cy="71" r="6" fill={p.white} opacity="0.9" />
      </G>
      <G transform="rotate(8 148 98)">
        <Rect x="122" y="82" width="54" height="32" rx="6" fill={p.mint} />
        <Rect x="127" y="87" width="44" height="22" rx="4" fill="none" stroke={p.white} strokeOpacity="0.7" strokeWidth="2" />
        <Circle cx="149" cy="98" r="6" fill={p.white} opacity="0.9" />
      </G>
      <Path d="M118 46q22-6 32 16" fill="none" stroke={p.ink} strokeOpacity="0.45" strokeWidth="2.2" strokeDasharray="3 4" />
      <Circle cx="146" cy="44" r="15" fill={p.coral} />
      <Path d="M140 38l12 12M152 38l-12 12" stroke={p.white} strokeWidth="3.5" strokeLinecap="round" />
      <G transform="rotate(-6 80 117)">
        <Rect x="40" y="108" width="80" height="18" rx="5" fill={p.white} stroke={p.coral} strokeWidth="2.5" />
        <SvgText x="80" y="121" textAnchor="middle" fontSize="9.5" fontWeight="800" fill={p.coral} fontFamily="Manrope, sans-serif">НЕ ПРОДАЁТСЯ</SvgText>
      </G>
    </G>
  ),
  // Банк с колоннами и стопка монет с процентом
  deposit_savings: (p) => (
    <G>
      <Circle cx="100" cy="74" r="60" fill={p.blob} />
      <Ellipse cx="100" cy="132" rx="70" ry="4" fill={p.a2} opacity="0.7" />
      <Path d="M44 52l56-30 56 30z" fill={p.a} />
      <Rect x="44" y="52" width="112" height="8" fill={p.a2} />
      {[54, 78, 102, 126].map((x) => <Rect key={x} x={x} y="64" width="12" height="50" rx="3" fill={p.white} />)}
      <Rect x="40" y="114" width="120" height="12" rx="4" fill={p.a2} />
      <Circle cx="100" cy="40" r="6" fill={p.white} />
      {[0, 1, 2, 3].map((k) => (
        <G key={k}>
          <Ellipse cx="166" cy={124 - k * 8} rx="16" ry="5" fill={p.butterDark} />
          <Ellipse cx="166" cy={121 - k * 8} rx="16" ry="5" fill={p.butter} />
        </G>
      ))}
      <Circle cx="170" cy="74" r="13" fill={p.mint} />
      <SvgText x="170" y="79" textAnchor="middle" fontSize="13" fontWeight="800" fill={p.white} fontFamily="Manrope, sans-serif">%</SvgText>
      <Spark x={30} y={36} r={5} fill={p.butter} />
    </G>
  ),
  // Росток из монет и растущие столбики
  compound_interest: (p) => (
    <G>
      <Circle cx="100" cy="74" r="60" fill={p.blob} />
      <Ellipse cx="100" cy="132" rx="70" ry="4" fill={p.a2} opacity="0.7" />
      {[0, 1, 2, 3].map((k) => (
        <Rect key={k} x={110 + k * 18} y={124 - 22 - k * 18} width="13" height={22 + k * 18} rx="4" fill={k === 3 ? p.a : p.a2} />
      ))}
      <Path d="M108 70q30-6 60-44" fill="none" stroke={p.mint} strokeWidth="4" strokeLinecap="round" />
      <Path d="M158 26h12v12" fill="none" stroke={p.mint} strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
      {[0, 1, 2, 3].map((k) => (
        <G key={k}>
          <Ellipse cx="62" cy={124 - k * 8} rx="22" ry="6" fill={p.butterDark} />
          <Ellipse cx="62" cy={121 - k * 8} rx="22" ry="6" fill={p.butter} />
        </G>
      ))}
      <Path d="M62 96V62" stroke={p.mint} strokeWidth="4" strokeLinecap="round" />
      <Path d="M62 76c-18 0-24-12-22-22 14 0 22 8 22 22z" fill={p.mint} />
      <Path d="M62 68c16 0 24-12 22-24-14 0-22 10-22 24z" fill={p.mint} opacity="0.8" />
      <Spark x={36} y={40} r={5} fill={p.butter} />
    </G>
  ),
  // Ценник растёт, а купюра «худеет»
  inflation: (p) => (
    <G>
      <Circle cx="100" cy="74" r="60" fill={p.blob} />
      <Ellipse cx="100" cy="132" rx="66" ry="4" fill={p.a2} opacity="0.7" />
      <G transform="rotate(-14 118 66)">
        <Path d="M96 30h58a8 8 0 0 1 8 8v48a8 8 0 0 1-8 8H96l-20-32z" fill={p.white} />
        <Circle cx="94" cy="62" r="5" fill={p.blob} />
        <SvgText x="128" y="70" textAnchor="middle" fontSize="20" fontWeight="800" fill={p.ink} fontFamily="Manrope, sans-serif">₽</SvgText>
      </G>
      <Circle cx="160" cy="30" r="15" fill={p.coral} />
      <Path d="M160 38V22M153 29l7-7 7 7" stroke={p.white} strokeWidth="3.5" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      <G transform="rotate(6 60 108)">
        <Rect x="30" y="94" width="60" height="30" rx="5" fill={p.mint} />
        <Rect x="35" y="99" width="50" height="20" rx="3" fill="none" stroke={p.white} strokeOpacity="0.7" strokeWidth="2" />
        <Circle cx="60" cy="109" r="5" fill={p.white} opacity="0.9" />
      </G>
      <Path d="M96 112h14" stroke={p.ink} strokeOpacity="0.35" strokeWidth="3" strokeLinecap="round" />
      <Path d="M104 106l6 6-6 6" stroke={p.ink} strokeOpacity="0.35" strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      <Rect x="116" y="102" width="40" height="20" rx="4" fill={p.mint} opacity="0.55" />
    </G>
  ),
  // Экран с графиком и три вида инструментов
  invest_basics: (p) => (
    <G>
      <Circle cx="100" cy="72" r="60" fill={p.blob} />
      <Ellipse cx="100" cy="132" rx="68" ry="4" fill={p.a2} opacity="0.7" />
      <Rect x="34" y="24" width="132" height="84" rx="12" fill={p.white} />
      <Path d="M48 92l22-18 18 10 24-26 22-8 16-12v62H48z" fill={p.a2} opacity="0.35" />
      <Path d="M48 92l22-18 18 10 24-26 22-8 16-12" fill="none" stroke={p.a} strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
      {[[70, 74], [112, 58], [150, 38]].map(([x, y]) => <Circle key={x} cx={x} cy={y} r="4" fill={p.white} stroke={p.a} strokeWidth="3" />)}
      <Rect x="92" y="108" width="16" height="12" fill={p.a2} />
      <Rect x="74" y="118" width="52" height="7" rx="3.5" fill={p.a2} />
      <Circle cx="40" cy="118" r="11" fill={p.a} />
      <Circle cx="160" cy="118" r="11" fill={p.butter} />
      <Circle cx="176" cy="96" r="8" fill={p.b} />
    </G>
  ),
  // Весы: щит (надёжно) против ракеты (рискованно)
  risk_return: (p) => (
    <G>
      <Circle cx="100" cy="72" r="60" fill={p.blob} />
      <Ellipse cx="100" cy="132" rx="60" ry="4" fill={p.a2} opacity="0.7" />
      <Path d="M100 38v84" stroke={p.ink} strokeWidth="5" strokeLinecap="round" />
      <Path d="M78 126h44" stroke={p.ink} strokeWidth="7" strokeLinecap="round" />
      <Path d="M40 58l120-12" stroke={p.ink} strokeWidth="5" strokeLinecap="round" />
      <Circle cx="100" cy="52" r="6" fill={p.butter} />
      <Path d="M40 58l-14 30M40 58l14 30M160 46l-14 30M160 46l14 30" stroke={p.ink} strokeOpacity="0.45" strokeWidth="1.8" />
      <Path d="M22 88a18 7 0 0 0 36 0z" fill={p.a2} />
      <Path d="M142 76a18 7 0 0 0 36 0z" fill={p.a2} />
      <Path d="M40 64l12 4v8c0 8-6 12-12 15-6-3-12-7-12-15v-8z" fill={p.a} />
      <Path d="M160 40c8 6 10 16 6 28h-12c-4-12-2-22 6-28z" fill={p.coral} />
      <Circle cx="160" cy="52" r="3" fill={p.white} />
      <Path d="M155 68l-3 8M165 68l3 8" stroke={p.butter} strokeWidth="3" strokeLinecap="round" />
      <Spark x={30} y={30} r={5} fill={p.butter} />
    </G>
  ),
  // Монета с «₿», график взлёта и резкого падения
  crypto_myth: (p) => (
    <G>
      <Circle cx="100" cy="74" r="60" fill={p.blob} />
      <Ellipse cx="100" cy="132" rx="68" ry="4" fill={p.a2} opacity="0.7" />
      <Rect x="30" y="34" width="140" height="88" rx="14" fill={p.white} />
      <Path d="M44 106l22-14 18-34 16 26 18-8 24 48" fill="none" stroke={p.a} strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
      <Path d="M142 90l14 20h-26z" fill={p.coral} />
      <Circle cx="152" cy="52" r="24" fill={p.butter} />
      <Circle cx="152" cy="52" r="18" fill="none" stroke={p.butterDark} strokeWidth="2.5" />
      <SvgText x="152" y="61" textAnchor="middle" fontSize="24" fontWeight="800" fill={p.butterDark} fontFamily="Manrope, sans-serif">₿</SvgText>
      <Circle cx="46" cy="42" r="12" fill={p.coral} />
      <Path d="M46 36v7M46 48v.5" stroke={p.white} strokeWidth="3" strokeLinecap="round" />
      <Spark x={104} y={30} r={5} fill={p.butter} />
    </G>
  ),
  // Два телефона и обмен «монета ↔ рубли»: деньги идут не от того, от кого кажется
  crypto_p2p: (p) => (
    <G>
      <Circle cx="100" cy="74" r="60" fill={p.blob} />
      <Ellipse cx="100" cy="134" rx="70" ry="4" fill={p.a2} opacity="0.7" />
      <Rect x="22" y="32" width="56" height="96" rx="11" fill={p.ink} />
      <Rect x="26" y="38" width="48" height="84" rx="8" fill={p.white} />
      <Circle cx="50" cy="66" r="14" fill={p.butter} />
      <SvgText x="50" y="72" textAnchor="middle" fontSize="16" fontWeight="800" fill={p.butterDark} fontFamily="Manrope, sans-serif">₿</SvgText>
      <Rect x="34" y="90" width="32" height="6" rx="3" fill={p.a2} />
      <Rect x="34" y="102" width="22" height="6" rx="3" fill={p.a2} />
      <Rect x="122" y="32" width="56" height="96" rx="11" fill={p.ink} />
      <Rect x="126" y="38" width="48" height="84" rx="8" fill={p.white} />
      <Rect x="132" y="56" width="36" height="22" rx="5" fill={p.mint} />
      <SvgText x="150" y="72" textAnchor="middle" fontSize="14" fontWeight="800" fill={p.white} fontFamily="Manrope, sans-serif">₽</SvgText>
      <Rect x="134" y="90" width="32" height="6" rx="3" fill={p.a2} />
      <Path d="M84 62h32M108 54l8 8-8 8" fill="none" stroke={p.a} strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
      <Path d="M116 100H84M92 92l-8 8 8 8" fill="none" stroke={p.a2} strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
      <Circle cx="100" cy="36" r="14" fill={p.coral} />
      <Path d="M100 29v8M100 43v.5" stroke={p.white} strokeWidth="3.5" strokeLinecap="round" />
    </G>
  ),
  // Пирамида с флажком и обещание «+30% в месяц»
  invest_scam: (p) => (
    <G>
      <Circle cx="100" cy="74" r="60" fill={p.blob} />
      <Ellipse cx="96" cy="132" rx="66" ry="4" fill={p.a2} opacity="0.7" />
      <Path d="M96 44l56 82H40z" fill={p.a2} />
      <Path d="M96 44l56 82H96z" fill={p.a} opacity="0.55" />
      <Path d="M62 98h68M78 72h36" stroke={p.white} strokeOpacity="0.7" strokeWidth="3" />
      <Path d="M96 44V18" stroke={p.ink} strokeWidth="3.5" strokeLinecap="round" />
      <Path d="M97 18h24l-6 8 6 8H97z" fill={p.coral} />
      <Rect x="124" y="56" width="60" height="26" rx="12" fill={p.white} />
      <Path d="M134 82l-4 10 12-10z" fill={p.white} />
      <SvgText x="154" y="73" textAnchor="middle" fontSize="11.5" fontWeight="800" fill={p.coral} fontFamily="Manrope, sans-serif">+30%/мес</SvgText>
      <Circle cx="34" cy="50" r="13" fill={p.butter} />
      <Path d="M34 43v8M34 56v.5" stroke={p.ink} strokeWidth="3.2" strokeLinecap="round" />
    </G>
  ),
  // Документ с процентом и калькулятор
  invest_tax: (p) => (
    <G>
      <Circle cx="100" cy="72" r="60" fill={p.blob} />
      <Ellipse cx="100" cy="132" rx="64" ry="4" fill={p.a2} opacity="0.7" />
      <Path d="M50 20h58l22 22v84H50z" fill={p.white} />
      <Path d="M108 20v22h22z" fill={p.a2} />
      {[52, 64, 76, 88].map((y) => <Rect key={y} x="60" y={y} width={y === 88 ? 30 : 56} height="5" rx="2.5" fill={p.a2} />)}
      <Circle cx="74" cy="110" r="12" fill={p.a} />
      <SvgText x="74" y="115" textAnchor="middle" fontSize="13" fontWeight="800" fill={p.white} fontFamily="Manrope, sans-serif">%</SvgText>
      <Rect x="120" y="66" width="46" height="60" rx="8" fill={p.ink} />
      <Rect x="126" y="72" width="34" height="12" rx="3" fill={p.mint} />
      {[0, 1, 2].map((r) => [0, 1, 2].map((c) => <Rect key={`${r}${c}`} x={127 + c * 11} y={90 + r * 11} width="8" height="8" rx="2" fill={r === 2 && c === 2 ? p.coral : p.a2} />))}
      <Spark x={160} y={34} r={5} fill={p.butter} />
    </G>
  ),
  // Портфель с графиком и двое: подросток и родитель
  broker_account: (p) => (
    <G>
      <Circle cx="100" cy="72" r="60" fill={p.blob} />
      <Ellipse cx="100" cy="132" rx="66" ry="4" fill={p.a2} opacity="0.7" />
      <Path d="M80 50v-10a8 8 0 0 1 8-8h24a8 8 0 0 1 8 8v10" fill="none" stroke={p.ink} strokeWidth="6" />
      <Rect x="44" y="50" width="112" height="76" rx="12" fill={p.a} />
      <Rect x="44" y="50" width="112" height="22" rx="11" fill={p.white} opacity="0.15" />
      <Rect x="92" y="66" width="16" height="12" rx="3" fill={p.butter} />
      <Path d="M62 112l20-14 16 8 26-22" fill="none" stroke={p.white} strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
      <Circle cx="166" cy="40" r="14" fill={p.skin} />
      <Path d="M152 38a14 14 0 0 1 28 0z" fill={p.ink} />
      <Circle cx="142" cy="28" r="10" fill={p.skin} />
      <Path d="M132 26a10 10 0 0 1 20 0z" fill={p.coral} />
      <Circle cx="176" cy="62" r="10" fill={p.mint} />
      <Path d="M171 62l3.5 3.5 6.5-7" stroke={p.white} strokeWidth="2.6" fill="none" strokeLinecap="round" strokeLinejoin="round" />
    </G>
  ),
}
