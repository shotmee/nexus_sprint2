// Аватар героя (внутренний план команды, 1.8): плоская заглушка из SVG-слоёв — фон, волосы сзади, одежда, лицо, глаза,
// макияж, волосы спереди, аксессуар. Объёмную (3D) версию рисует команда к финалу; коды предметов
// (content/avatar.json) останутся теми же, поменяется только отрисовка.
import type { AvatarSelection } from '../api/types'

const SKIN: Record<string, string> = { skin_light: '#f3d2b5', skin_dark: '#8d5a3b' }
const HAIR: Record<string, string> = { hair_chestnut: '#6b3a1f', hair_blue: '#2f6bff' }
const IRIS: Record<string, string> = { eyes_brown: '#5a3418', eyes_ice: '#6fd0ff' }

export default function Avatar({ selected, uid, className = '' }: { selected: AvatarSelection; uid: string; className?: string }) {
  const skin = SKIN[selected.skin] ?? SKIN.skin_light
  const hair = HAIR[selected.hair_color] ?? HAIR.hair_chestnut
  const iris = IRIS[selected.eye_color] ?? IRIS.eyes_brown
  const long = selected.hair === 'hair_long'
  const u = `av-${uid}`

  return (
    <svg viewBox="0 0 120 120" className={className} aria-hidden>
      <defs>
        <linearGradient id={`${u}-bg`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#2b5cff" />
          <stop offset="1" stopColor="#5b8cff" />
        </linearGradient>
        <linearGradient id={`${u}-sky`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#bfe3ff" />
          <stop offset="1" stopColor="#e9f5ff" />
        </linearGradient>
        <clipPath id={`${u}-clip`}>
          <rect width="120" height="120" rx="28" />
        </clipPath>
      </defs>
      <g clipPath={`url(#${u}-clip)`}>
        {/* Фон */}
        {selected.background === 'bg_mountains' ? (
          <>
            <rect width="120" height="120" fill={`url(#${u}-sky)`} />
            <path d="M-5 92 L28 48 L50 74 L74 40 L125 96 L125 125 L-5 125 Z" fill="#4d7bd6" />
            <path d="M28 48 L36 58 L31 57 L25 62 L21 57 Z M74 40 L84 53 L78 51 L72 56 L67 50 Z" fill="#fff" />
          </>
        ) : (
          <rect width="120" height="120" fill={`url(#${u}-bg)`} />
        )}

        {/* Волосы сзади — только у длинных */}
        {long && <path d="M30 52 Q30 26 60 24 Q90 26 90 52 L94 98 Q60 106 26 98 Z" fill={hair} />}

        {/* Одежда */}
        {selected.outfit === 'outfit_leopard' ? (
          <>
            <path d="M18 124 Q18 90 60 86 Q102 90 102 124 Z" fill="#f5f8ff" />
            {[[34, 104], [50, 112], [66, 114], [88, 114], [60, 98], [42, 118], [94, 106]].map(([x, y]) => (
              <circle key={`${x}-${y}`} cx={x} cy={y} r="3.2" fill="none" stroke="#2f6bff" strokeWidth="1.8" />
            ))}
          </>
        ) : (
          <>
            <path d="M18 124 Q18 90 60 86 Q102 90 102 124 Z" fill="#3a4a6b" />
            <path d="M44 88 Q60 100 76 88" fill="none" stroke="#2a3854" strokeWidth="4" strokeLinecap="round" />
            <path d="M54 96 L53 108 M66 96 L67 108" stroke="#e8edf7" strokeWidth="1.8" strokeLinecap="round" />
          </>
        )}

        {/* Шея и лицо */}
        <rect x="52" y="70" width="16" height="18" rx="6" fill={skin} />
        <circle cx="34" cy="54" r="5" fill={skin} />
        <circle cx="86" cy="54" r="5" fill={skin} />
        <ellipse cx="60" cy="52" rx="26" ry="28" fill={skin} />

        {/* Глаза */}
        {[48, 72].map((x) => (
          <g key={x}>
            <circle cx={x} cy="54" r="4.6" fill={iris} />
            <circle cx={x} cy="54" r="2" fill="#16171d" />
            {selected.eye_shape === 'eyes_star' ? (
              <path d={`M${x + 1.6} 50.4 l0.7 1.5 1.5 0.7 -1.5 0.7 -0.7 1.5 -0.7 -1.5 -1.5 -0.7 1.5 -0.7 Z`} fill="#fff" />
            ) : (
              <circle cx={x + 1.6} cy="52.4" r="1.2" fill="#fff" />
            )}
          </g>
        ))}

        {/* Макияж */}
        {selected.makeup === 'makeup_freckles' &&
          [[42, 63], [46, 65], [44, 61], [74, 63], [78, 65], [76, 61]].map(([x, y]) => (
            <circle key={`${x}-${y}`} cx={x} cy={y} r="0.9" fill="#a0603a" opacity="0.8" />
          ))}

        {/* Рот */}
        <path d="M53 66 Q60 71 67 66" fill="none" stroke="#7a3b2e" strokeWidth="2" strokeLinecap="round" />

        {/* Волосы спереди */}
        {long ? (
          <path d="M33 50 Q33 24 60 24 Q87 24 87 50 Q80 36 64 34 Q50 40 38 42 Q35 46 33 50 Z" fill={hair} />
        ) : (
          <path d="M34 48 Q32 22 60 22 Q88 22 86 48 Q84 38 76 34 Q66 30 52 34 Q40 36 34 48 Z" fill={hair} />
        )}

        {/* Аксессуар: значок «Защитник» */}
        {selected.accessory === 'accessory_badge' && (
          <g transform="translate(78 100)">
            <circle r="7" fill="#fff" stroke="#2f6bff" strokeWidth="2" />
            <path d="M0 -3.6 L3.2 -2.2 V0.6 Q3.2 3 0 4.2 Q-3.2 3 -3.2 0.6 V-2.2 Z" fill="#2f6bff" />
          </g>
        )}
      </g>
    </svg>
  )
}
