import type { CSSProperties, ReactNode } from 'react'


// ---------- Текст поверх рисунка (HTML: переносится, читается скринридером) ----------
// Координаты — в системе рисунка 600×800, переводим в проценты страницы
const pos = (x: number, y: number, w?: number): CSSProperties => ({
  left: `${(x / 600) * 100}%`,
  top: `${(y / 800) * 100}%`,
  width: w ? `${(w / 600) * 100}%` : undefined,
})

function Caption({ x, y, w, children }: { x: number; y: number; w: number; children: ReactNode }) {
  return (
    <div className="comic-caption absolute" style={pos(x, y, w)}>
      {children}
    </div>
  )
}

function Bubble({ x, y, w, tail = 'left', tone = 'white', children }: {
  x: number
  y: number
  w: number
  tail?: 'left' | 'right' | 'none'
  tone?: 'white' | 'danger'
  children: ReactNode
}) {
  return (
    <div className={`comic-bubble absolute ${tone === 'danger' ? 'comic-bubble-danger' : ''} ${tail !== 'none' ? `comic-tail-${tail}` : ''}`} style={pos(x, y, w)}>
      {children}
    </div>
  )
}

function Push({ x, y, w, title, text, tone = 'brand' }: { x: number; y: number; w: number; title: string; text: string; tone?: 'brand' | 'danger' | 'ok' }) {
  const color = tone === 'danger' ? '#f0443a' : tone === 'ok' ? '#22b07d' : '#2b3cff'
  return (
    <div className="comic-push absolute" style={pos(x, y, w)}>
      <span className="comic-push-dot" style={{ background: color }} />
      <span>
        <b>{title}</b>
        <br />
        {text}
      </span>
    </div>
  )
}

function Sfx({ x, y, size, rotate = -8, color = '#ff5fa2', children }: { x: number; y: number; size: number; rotate?: number; color?: string; children: ReactNode }) {
  return (
    <div className="comic-sfx absolute" style={{ ...pos(x, y), fontSize: `${(size / 600) * 100}cqw`, transform: `rotate(${rotate}deg)`, color }}>
      {children}
    </div>
  )
}

// Рисунок страницы — рисованная 2D-картинка со Снежей (assets/comic/comic_NN.webp, 3:4); пустые окна на ней — под текст ниже
const ART = import.meta.glob('../../assets/comic/*.webp', { eager: true, import: 'default' }) as Record<string, string>

function Art({ n, label }: { n: number; label: string }) {
  const src = ART[`../../assets/comic/comic_${String(n).padStart(2, '0')}.webp`]
  return <img src={src} alt={label} draggable={false} decoding="async" className="absolute inset-0 size-full select-none object-cover" />
}

export interface ComicPageDef {
  id: string
  label: string // что на странице — для скринридера
  render: (go: { scenarios: () => void }) => ReactNode
}

const INK = '#16171d'

// Эффекты поверх рисунка первой страницы: конфетти, искры у свечей и телефона, «дзынь» — праздник, который обрывает пуш
const CONFETTI: [number, number, number, string][] = [
  [236, 70, 20, '#ff7d6e'],
  [262, 46, -30, '#ffc95c'],
  [300, 64, 50, '#68c8f2'],
  [338, 40, -20, '#52c793'],
  [380, 66, 35, '#ffb1b8'],
  [430, 58, 40, '#52c793'],
  [468, 92, -15, '#68c8f2'],
  [520, 60, 65, '#ff7d6e'],
  [548, 118, 10, '#ffc95c'],
  [500, 170, -40, '#5566ff'],
  [452, 210, 25, '#52c793'],
  [540, 230, -60, '#ff7d6e'],
  [500, 262, 15, '#ffb1b8'],
  [70, 170, 30, '#68c8f2'],
  [118, 200, -25, '#ffc95c'],
  [84, 262, 55, '#ff7d6e'],
  [150, 300, -10, '#52c793'],
  [64, 340, 20, '#5566ff'],
  [210, 250, 45, '#ffb1b8'],
  [182, 380, -35, '#ffc95c'],
  [110, 392, 70, '#ff7d6e'],
  [60, 430, -45, '#68c8f2'],
  [268, 430, 25, '#ff7d6e'],
  [292, 486, -55, '#52c793'],
  [70, 520, 15, '#ffb1b8'],
  [528, 520, 30, '#68c8f2'],
  [500, 600, -20, '#ffc95c'],
  [540, 660, 50, '#ff7d6e'],
  [470, 700, -30, '#52c793'],
  [548, 740, 20, '#ffb1b8'],
  [60, 620, 40, '#ffc95c'],
  [48, 700, -20, '#5566ff'],
  [300, 720, 60, '#ffc95c'],
]
const SPARKS: [number, number, number][] = [[96, 430, 9], [262, 420, 11], [180, 372, 7], [130, 330, 10], [70, 380, 8], [236, 352, 6], [470, 220, 9], [90, 120, 7]]
// Вторая страница: манга-«уныние» — тень сверху кадра, вертикальные штрихи вокруг головы, капля пота
function GloomFx() {
  const lines: [number, number][] = [[84, 70], [104, 110], [124, 84], [144, 130], [164, 96], [184, 120], [204, 76], [224, 104], [246, 140], [270, 92], [480, 126], [500, 96], [520, 140], [540, 84], [560, 112]]
  return (
    <svg viewBox="0 0 600 800" className="pointer-events-none absolute inset-0 size-full" aria-hidden>
      <defs>
        <linearGradient id="gloom-tone" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#3a3f8f" stopOpacity="0.5" />
          <stop offset="1" stopColor="#3a3f8f" stopOpacity="0" />
        </linearGradient>
      </defs>
      <rect x="26" y="183" width="548" height="240" fill="url(#gloom-tone)" />
      <g className="comic-gloom" stroke="#232a66" strokeWidth="3.4" strokeLinecap="round" opacity="0.95">
        {lines.map(([x, h], i) => <line key={i} x1={x} y1={186} x2={x} y2={186 + h} style={{ animationDelay: `${(i % 5) * 0.3}s` }} />)}
      </g>
      <path className="comic-drop" d="M452 300c-9 13-11 19-11 24a11 11 0 0 0 22 0c0-5-2-11-11-24z" fill="#cfe6ff" stroke="#1d2150" strokeWidth="2.2" />
    </svg>
  )
}

function BirthdayFx() {
  const star = (x: number, y: number, r: number) => `M${x} ${y - r}Q${x} ${y} ${x + r} ${y}Q${x} ${y} ${x} ${y + r}Q${x} ${y} ${x - r} ${y}Q${x} ${y} ${x} ${y - r}z`
  return (
    <svg viewBox="0 0 600 800" className="pointer-events-none absolute inset-0 size-full" aria-hidden>
      {/* пустые пунктирные окна генерации закрываем фоном и дорисовываем рамку кадра */}
      <rect x="14" y="10" width="206" height="268" fill="#e5e7fe" />
      <rect x="560" y="0" width="40" height="64" fill="#e5e7fe" />
      <rect x="434" y="278" width="140" height="202" fill="#e3e4ff" />
      <path d="M46 37H222M46 37V280M555 270V486" stroke="#1d2150" strokeWidth="3.4" fill="none" />
      {/* лучи праздника от торта */}
      <g stroke="#ffc95c" strokeWidth="3" strokeLinecap="round" opacity="0.85">
        {Array.from({ length: 9 }, (_, i) => {
          const a = (-170 + i * 20) * (Math.PI / 180)
          return <line key={i} x1={180 + Math.cos(a) * 92} y1={478 + Math.sin(a) * 92} x2={180 + Math.cos(a) * 124} y2={478 + Math.sin(a) * 124} />
        })}
      </g>
      {/* вибрация телефона */}
      <g stroke="#1d2150" strokeWidth="3" strokeLinecap="round" fill="none">
        <path d="M234 352q-8 10 0 20M222 346q-12 16 0 32" />
        <path d="M330 340q8 10 0 20M342 334q12 16 0 32" />
      </g>
      <g className="comic-confetti">
        {CONFETTI.map(([x, y, r, c], i) => (
          <rect key={i} x={x - 6} y={y - 3} width="12" height="6" rx="1.5" fill={c} stroke="#1d2150" strokeWidth="1.2" transform={`rotate(${r} ${x} ${y})`} style={{ animationDelay: `${(i % 6) * 0.35}s` }} />
        ))}
      </g>
      <g className="comic-sparks">
        {SPARKS.map(([x, y, r], i) => (
          <path key={i} d={star(x, y, r)} fill="#fff6c8" stroke="#e3a336" strokeWidth="1.4" style={{ animationDelay: `${i * 0.27}s` }} />
        ))}
      </g>
    </svg>
  )
}

// ---------- Страницы ----------
export const PAGES: ComicPageDef[] = [
  {
    id: 'cover',
    label: 'Обложка: «Старт». Что происходит, когда вам 14',
    render: () => (
      <>
        <Art n={0} label="Снежа с телефоном на фоне лучей" />
        <div className="absolute text-center" style={{ ...pos(48, 44, 504), color: INK }}>
          <div className="comic-kicker">Комикс в 9 страницах</div>
          <div className="comic-title mt-[1%] text-white" style={{ fontSize: '13cqw' }}>СТАРТ</div>
          <div className="comic-subtitle mt-[1%]" style={{ fontSize: '3.6cqw' }}>Что происходит с деньгами, когда тебе 14</div>
        </div>
      </>
    ),
  },
  {
    id: 'birthday',
    label: 'Страница 1: Снеже 14, детский банк закончился',
    render: () => (
      <>
        <Art n={1} label="Снежа у торта со свечами смотрит в телефон" />
        <BirthdayFx />
        <Caption x={30} y={28} w={200}>Снеже исполнилось 14.</Caption>
        <Sfx x={70} y={126} size={96} rotate={-10} color="#ff5fa2">14!</Sfx>
        <Sfx x={404} y={92} size={29} rotate={10} color="#ffc95c">ДЗЫНЬ!</Sfx>
        <Push x={392} y={312} w={190} title="Детский банк" text="Вам 14 — детский режим завершён" />
      </>
    ),
  },
  {
    id: 'alone',
    label: 'Страница 2: взрослые функции недоступны, родители уже не видят',
    render: () => (
      <>
        <Art n={2} label="Снежа одна с телефоном, родители далеко за окном и видят только уведомления" />
        <GloomFx />
        <Caption x={40} y={40} w={520}>Дальше — сама. Для взрослого банка ещё рано, а родителю приходят только уведомления.</Caption>
        <Bubble x={452} y={190} w={118} tail="none">…и что мне теперь можно?</Bubble>
      </>
    ),
  },
  {
    id: 'attack',
    label: 'Страница 3: на подростка сыплются предложения мошенников',
    render: () => (
      <>
        <Art n={3} label="Снежа в центре, на неё летят сообщения мошенников и вербовщиков" />
        <Caption x={44} y={30} w={196}>А вот они — уже тут.</Caption>
        <Bubble x={44} y={104} w={196} tone="danger" tail="none">Подработка без опыта, 3–5 тыс. в день</Bubble>
        <Bubble x={448} y={232} w={134} tone="danger" tail="none">Сдай карту в аренду — 15 000 сразу</Bubble>
        <Bubble x={16} y={444} w={146} tone="danger" tail="none">Служба безопасности банка. Назовите код</Bubble>
        <Bubble x={448} y={492} w={134} tone="danger" tail="none">Вы выиграли iPhone! Оплатите доставку</Bubble>
      </>
    ),
  },
  {
    id: 'pushkin',
    label: 'Страница 4: Снеже предлагают «выкупить» Пушкинскую карту — за этим кража или фиктивные концерты, а карту блокируют',
    render: () => (
      <>
        <Art n={4} label="«Пушкинская карта» на рыболовном крючке, Снежа растерянно держит билет" />
        <Caption x={40} y={36} w={156}>Ещё одна схема — «выкуп» Пушкинской карты.</Caption>
        <Push x={30} y={150} w={200} title="Куплю Пушкинскую" text="2 300 ₽ на ней — дам 1 500 налом" tone="danger" />
        <Bubble x={40} y={276} w={156} tail="none">Скинь номер карты и код из смс</Bubble>
        <Caption x={36} y={428} w={220}>Законно её не обналичить. Деньги спишут по коду или прогонят через фиктивные концерты, а карту заблокируют.</Caption>
        <div className="comic-stamp absolute" style={pos(50, 640, 150)}>БЛОК!</div>
      </>
    ),
  },
  {
    id: 'trap',
    label: 'Страница 5: деньги незнакомца и просьба переслать — это ст. 187 УК',
    render: () => (
      <>
        <Art n={5} label="Чужие деньги падают на телефон Снежи, из тени тянется вербовщик" />
        <Push x={40} y={36} w={196} title="+30 000 ₽" text="Перевод от «Иван К.»" tone="ok" />
        <Bubble x={368} y={402} w={196} tone="danger" tail="none">Перешли 27 000 на этот номер, 3 тыс. — твои. Только быстро!</Bubble>
        <Caption x={40} y={536} w={520}>С 16 лет переслать чужие деньги — уголовная статья. А карту банк заблокирует.</Caption>
        <div className="comic-stamp absolute" style={pos(420, 640, 130)}>ст. 187 УК</div>
      </>
    ),
  },
  {
    id: 'bridge',
    label: 'Страница 6: «Старт» — мост между детским и взрослым банком',
    render: () => (
      <>
        <Art n={6} label="Снежа на краю обрыва, через пропасть ко взрослому берегу идёт светящийся мост" />
        <Caption x={40} y={40} w={520}>Мы предлагаем «Старт» — раздел ВТБ Онлайн для 14–22 лет. Буфер между детским и взрослым банком.</Caption>
        <div className="comic-sign absolute" style={pos(44, 470, 130)}>Детский банк</div>
        <div className="comic-sign absolute" style={pos(436, 300, 130)}>Взрослый банк</div>
        <div className="comic-sign comic-sign-brand absolute" style={pos(310, 560, 130)}>СТАРТ</div>
      </>
    ),
  },
  {
    id: 'guard',
    label: 'Страница 7: банк останавливает перевод и объясняет почему',
    render: () => (
      <>
        <Art n={7} label="Щит банка останавливает перевод вербовщику, Снежа выдыхает" />
        <Push x={30} y={40} w={230} title="Перевод остановлен" text="Деньги пришли от незнакомца минуту назад" tone="danger" />
        <Caption x={44} y={430} w={168}>Теперь в момент перевода банк рядом.</Caption>
        <Bubble x={372} y={430} w={188} tail="none">Фух. Хорошо, что объяснили.</Bubble>
        <Caption x={372} y={530} w={188}>А если деньги уже пришли — «Безопасный выход» по шагам.</Caption>
      </>
    ),
  },
  {
    id: 'grow',
    label: 'Страница 8: первая зарплата, копилка и цели',
    render: () => (
      <>
        <Art n={8} label="Снежа радуется первой зарплате, рядом копилка в наушниках" />
        <Caption x={30} y={40} w={240}>А ещё «Старт» — это первое по-взрослому:</Caption>
        <Push x={24} y={240} w={232} title="+15 000 ₽ — первая зарплата" text="Почему пришло меньше? История про НДФЛ" tone="ok" />
        <Push x={24} y={378} w={240} title="Копилка: наушники" text="3 400 из 6 000 ₽ · отложить 10%" />
        <Caption x={44} y={660} w={512}>Цели, копилка, истории про деньги и XP — по событию, а не уроком.</Caption>
      </>
    ),
  },
  {
    id: 'try',
    label: 'Страница 9: попробуйте сами',
    render: (go) => (
      <>
        <Art n={9} label="Снежа протягивает телефон читателю" />
        <Caption x={44} y={40} w={512}>Это не конец истории, а старт. Проиграйте её сами — от сообщения вербовщика до «Безопасного выхода».</Caption>
        <button onClick={(e) => { e.stopPropagation(); go.scenarios() }} className="comic-cta absolute" style={pos(150, 140, 300)}>
          Посмотреть сценарии
        </button>
      </>
    ),
  },
  {
    id: 'back',
    label: 'Задняя обложка',
    render: () => (
      <>
        <Art n={10} label="Снежа машет на прощание" />
        <div className="absolute grid place-items-center text-center" style={{ ...pos(40, 40, 520), height: `${(340 / 800) * 100}%`, color: INK }}>
          <div>
            <div className="comic-title text-white" style={{ fontSize: '12cqw' }}>СТАРТ</div>
            <div className="comic-subtitle mt-[4%]">Раздел для 14–22 лет в ВТБ Онлайн. Концепт команды nexus.</div>
          </div>
        </div>
      </>
    ),
  },
]
