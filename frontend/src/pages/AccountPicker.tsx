import { useEffect, useLayoutEffect, useRef, useState, type DependencyList, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'

import { api, openSession } from '../api/client'
import type { PersonaCard, ScenarioInfo } from '../api/types'
import { PAGES } from '../components/comic/Pages'
import FlipDeck, { goToSlide, type Slide } from '../components/FlipDeck'
import Icon from '../components/Icon'
import Logo from '../components/Logo'
import PersonaAvatar from '../components/PersonaAvatar'
import { emotionFor, playFor, Snezha, SnezhaError } from '../components/Snezha'
import ThemeToggle from '../components/ThemeToggle'
import { PERSONA_TAGS } from '../lib'


// Страницы комикса без обложек: роль обложки играет первый экран
const COMIC = PAGES.filter((p) => p.id !== 'cover' && p.id !== 'back')

// Широкий экран — показываем комикс разворотами по две страницы, узкий — по одной
function useSpread() {
  const query = '(min-width: 900px) and (min-aspect-ratio: 1/1)'
  const [wide, setWide] = useState(() => window.matchMedia(query).matches)
  useEffect(() => {
    const mq = window.matchMedia(query)
    const on = () => setWide(mq.matches)
    mq.addEventListener('change', on)
    return () => mq.removeEventListener('change', on)
  }, [])
  return wide
}

// Главная: весь сайт — колода экранов, которые при прокрутке переворачиваются справа налево
export default function AccountPicker() {
  const spread = useSpread()
  const toScenarios = () => goToSlide('scenarios')
  // Долистали до выбора героя — назад к истории не листается: в колоде остаётся только этот экран
  // (до перезагрузки страницы или нового захода на главную)
  const [locked, setLocked] = useState(false)
  useEffect(() => {
    if (locked) window.scrollTo({ top: 0, behavior: 'instant' })
  }, [locked])

  const comicSlides: Slide[] = []
  const step = spread ? 2 : 1
  for (let i = 0; i < COMIC.length; i += step) {
    const pages = COMIC.slice(i, i + step)
    comicSlides.push({
      id: `comic-${i}`,
      label: pages.map((p) => p.label).join('. '),
      node: (
        <div className={spread && pages.length === 2 ? 'comic-spread' : 'comic-single'}>
          {pages.map((p) => (
            <div key={p.id} className="comic-sheet">
              <div className="comic-page" aria-label={p.label}>
                {p.render({ scenarios: toScenarios })}
              </div>
            </div>
          ))}
        </div>
      ),
    })
  }

  const slides: Slide[] = [
    { id: 'hero', label: 'Главная', node: <Hero /> },
    ...comicSlides,
    { id: 'why', label: 'Почему ВТБ и почему сейчас', node: <WhyNow /> },
    { id: 'features', label: 'Что умеет «Старт»', node: <Features /> },
    { id: 'how', label: 'Как это работает', node: <Algorithm /> },
    { id: 'scenarios', label: 'Сценарии', node: <Scenarios /> },
  ]
  const shown = locked ? slides.slice(slides.findIndex((s) => s.id === 'scenarios')) : slides

  return (
    <div className="min-h-screen">
      <header className="fixed inset-x-0 top-0 z-[60] border-b border-line bg-page/95 sm:bg-page/85 sm:backdrop-blur">
        <div className="mx-auto flex max-w-[1180px] items-center gap-3 px-4 py-3 sm:px-8">
          <button onClick={() => goToSlide('hero')} aria-label="В начало"><Logo size={34} /></button>
          <ThemeToggle />
          <div className="ml-auto flex items-center gap-1 sm:gap-2">
            {!locked && (
              <button onClick={() => goToSlide('how')} className="chip hidden hover:bg-line sm:inline-flex">Как это работает</button>
            )}
            <button onClick={toScenarios} className="chip bg-brand text-white hover:brightness-110">
              <Icon name="play" size={14} /> Сценарии
            </button>
          </div>
        </div>
      </header>
      <main>
        <FlipDeck
          key={spread ? 'spread' : 'single'}
          slides={shown}
          lockAt={locked ? undefined : 'scenarios'}
          onLock={() => setLocked(true)}
        />
      </main>
    </div>
  )
}

// Экран с обычным содержимым: по центру, а если не влез (телефон) — прокручивается внутри
function Screen({ children }: { children: ReactNode }) {
  return (
    <div className="deck-scroll">
      <div className="mx-auto w-full max-w-[1180px] px-4 sm:px-8">{children}</div>
    </div>
  )
}

// Экран без прокрутки (первый экран и выбор героя): содержимое помещается или целиком уменьшается до высоты окна
function FitScreen({ children, deps = [] }: { children: ReactNode; deps?: DependencyList }) {
  const ref = useFitHeight(deps)
  return (
    <Screen>
      <div ref={ref} className="deck-fit">{children}</div>
    </Screen>
  )
}

function SectionTitle({ eyebrow, title, text }: { eyebrow: string; title: string; text?: string }) {
  return (
    <div className="max-w-[760px]">
      <p className="text-sm font-bold uppercase tracking-[0.14em] text-brand">{eyebrow}</p>
      <h2 className="mt-3 text-[28px] font-extrabold leading-[1.1] tracking-tight sm:text-[40px]">{title}</h2>
      {text && <p className="mt-3 text-[17px] leading-relaxed text-muted">{text}</p>}
    </div>
  )
}

// ---------- Первый экран ----------
function Hero() {
  return (
    <FitScreen>
      <div className="flex flex-col items-center text-center">
        {/* Первый экран: Снежа машет (событие landing) */}
        <Snezha emotion={emotionFor('landing')} crop="bust" fade playMs={playFor(emotionFor('landing'), 6000)} className="landing-snezha" />
        <Snezha emotion={emotionFor('landing')} crop="bust" playMs={playFor(emotionFor('landing'), 6000)} className="landing-snezha-side" />
        <p className="text-sm font-bold uppercase tracking-[0.14em] text-brand">Раздел ВТБ Онлайн для 14–22 лет</p>
        <h1 className="mt-4 text-[38px] font-extrabold leading-[1.05] tracking-tight sm:text-[68px]">
          В 14 детский банк заканчивается.
          <br />
          <span className="bg-gradient-to-r from-logo-a to-logo-b bg-clip-text text-transparent">Вербовщики — нет.</span>
        </h1>
        <p className="mt-5 max-w-[620px] text-lg leading-relaxed text-muted">
          «Старт» — буфер между детским и взрослым банком: защищает подростка, когда его пытаются использовать, и учит обращаться с первыми деньгами.
        </p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <button onClick={() => goToSlide('comic-0')} className="btn-primary">Прочитать историю</button>
          <button onClick={() => goToSlide('scenarios')} className="btn-ghost"><Icon name="play" size={16} /> Сразу к сценариям</button>
        </div>
        <p className="mt-12 flex items-center gap-2 text-sm font-semibold text-muted">
          <Icon name="chevron" size={16} className="rotate-90 animate-bounce" /> Прокручивайте — страницы перелистываются
        </p>
      </div>
    </FitScreen>
  )
}

// ---------- Почему ВТБ и почему сейчас ----------
function WhyNow() {
  const stats = [
    ['×4', 'выросла у ВТБ доля выявленных дропов 14–17 лет', 'I кв. 2026 к I кв. 2025, по данным СМИ; по рынку ЦБ видит снижение'],
    ['> 50%', 'людей в базе дропов ЦБ моложе 25 лет', 'Банк России, сент. 2026, по данным СМИ'],
    ['45%', 'молодых людей знают, что уголовная ответственность наступает с 16 лет', 'опрос команды: 18–22 лет, n = 231'],
  ]
  return (
    <Screen>
      <SectionTitle
        eyebrow="Почему ВТБ и почему сейчас"
        title="Банк под прицелом вербовщиков — а молодёжи у него всё больше"
        text="У ВТБ больше 4 млн клиентов 14–25 лет, а с 2026 года он ещё и оператор «Пушкинской карты». «Старт» защищает их там, где они уже есть."
      />
      <div className="mt-6 grid gap-2.5 sm:mt-8 sm:gap-4 md:grid-cols-3">
        {stats.map(([n, text, src]) => (
          <div key={text} className="card flex items-center gap-4 p-4 sm:block sm:p-6">
            <div className="w-[96px] shrink-0 whitespace-nowrap bg-gradient-to-r from-logo-a to-logo-b bg-clip-text text-[34px] font-extrabold leading-none text-transparent sm:w-auto sm:text-[48px]">{n}</div>
            <div>
              <p className="text-[14px] font-semibold leading-snug sm:mt-3 sm:text-[16px]">{text}</p>
              <p className="mt-1 text-xs text-muted sm:mt-3">{src}</p>
            </div>
          </div>
        ))}
      </div>
    </Screen>
  )
}

// ---------- Что умеет «Старт» ----------
function Features() {
  const items = [
    ['/landing/intercept.webp', 'Экран «Перевод остановлен» с причинами и кнопками', 'Перехват с объяснением', 'Деньги незнакомца пытаются переслать дальше — перевод останавливается, а банк объясняет почему и что грозит.'],
    ['/landing/sos.webp', '«Безопасный выход»: шаги с кнопками и юридическим основанием', '«Безопасный выход»', 'Чужие деньги уже пришли: вернуть через банк одной кнопкой, приложить скриншоты, получить черновик обращения.'],
    ['/landing/shield.webp', 'Щит: проверка сообщения вербовщика', 'Щит', 'Текст или скриншот из мессенджера — модель покажет, похоже ли это на вербовку или мошенничество.'],
  ]
  return (
    <Screen>
      <SectionTitle eyebrow="Что умеет «Старт»" title="Помогает тогда, когда это действительно нужно" />
      <div className="deck-row mt-6 sm:mt-8 md:grid md:grid-cols-3">
        {items.map(([img, alt, title, text]) => (
          <div key={title} className="card flex w-[78vw] max-w-[340px] shrink-0 snap-center flex-col overflow-hidden md:w-auto md:max-w-none">
            <div className="grid h-[min(32vh,300px)] place-items-center overflow-hidden bg-page px-6 pt-6">
              <img src={img} alt={alt} className="h-full w-auto rounded-t-2xl object-cover object-top" style={{ boxShadow: 'var(--shadow-card)' }} />
            </div>
            <div className="p-5">
              <h3 className="text-lg font-extrabold">{title}</h3>
              <p className="mt-1.5 text-[14px] leading-relaxed text-muted">{text}</p>
            </div>
          </div>
        ))}
      </div>
      <p className="mt-5 text-[15px] text-muted">
        А ещё: истории по событию с XP и уровнями, квест «А что было бы, если…», копилка и цели, помощница Снежа.
      </p>
    </Screen>
  )
}

// ---------- Алгоритм ----------
function Algorithm() {
  return (
    <Screen>
      {/* «Как это работает»: Снежа думает (событие how_it_works) */}
      <div className="flex items-end justify-between gap-4">
        <SectionTitle eyebrow="Как это работает" title="Два этапа: заметить и остановить" />
        <Snezha emotion={emotionFor('how_it_works')} crop="bust" fade playMs={playFor(emotionFor('how_it_works'), 6000)} className="how-snezha" />
      </div>
      <div className="mt-8 grid items-stretch gap-4 md:grid-cols-[1fr_auto_1fr]">
        <div className="card p-6 sm:p-8">
          <div className="text-sm font-bold text-sky">Этап 1 · Зачисление</div>
          <h3 className="mt-2 text-xl font-bold">Сравниваем с обычным поведением</h3>
          <p className="mt-3 text-[15px] leading-relaxed text-muted">
            Банк знает ваш профиль: от кого обычно приходят деньги и сколько. 30 000 ₽ от незнакомца — в 20 раз больше обычного —
            банк помечает и предупреждает: «не тратьте и не переводите». Не блокирует: запретить получить деньги нельзя.
          </p>
        </div>
        <div className="hidden place-items-center md:grid">
          <Icon name="next" className="text-muted" />
        </div>
        <div className="rounded-[28px] p-6 text-white sm:p-8" style={{ background: 'linear-gradient(135deg, #2b3cff, #2ec5ff)' }}>
          <div className="text-sm font-bold text-white/85">Этап 2 · Перевод</div>
          <h3 className="mt-2 text-xl font-bold">Банк останавливает — «Старт» объясняет</h3>
          <p className="mt-3 text-[15px] leading-relaxed text-white/90">
            Перевод чужих денег останавливает антифрод банка, как и сейчас. «Старт» заменяет непонятное окно экраном: почему
            остановили, чем грозит и как выйти. Рядом в теневом режиме работает модель CatBoost — ищет транзиты, которые антифрод
            пропустил. В демо её оценка от 0,7 играет роль остановки антифрода.
          </p>
        </div>
      </div>
      <div className="mt-4 grid gap-4 sm:grid-cols-3">
        {[
          ['shield', 'Решают модели', 'Языковая модель только объясняет; без неё — готовые тексты.'],
          ['eye', 'Честно про данные', 'Демо на синтетике. В банке модели дообучаются на подтверждённых случаях.'],
          ['lock', 'В контуре банка', 'Рассчитан на работу внутри банка: модели on-prem, без облачных сервисов.'],
        ].map(([icon, title, text]) => (
          <div key={title} className="card flex gap-3 p-5">
            <Icon name={icon} className="mt-0.5 shrink-0 text-brand" />
            <div>
              <div className="font-bold">{title}</div>
              <div className="mt-1 text-sm leading-relaxed text-muted">{text}</div>
            </div>
          </div>
        ))}
      </div>
    </Screen>
  )
}

// Экран без прокрутки: если содержимое выше окна (ноутбук с вкладками и панелями браузера, маленький телефон),
// оно целиком уменьшается (CSS zoom) до высоты окна. Высоту берём у .deck-content — она зависит только от окна
function useFitHeight(deps: DependencyList) {
  const ref = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const el = ref.current
    const scroll = el?.closest('.deck-scroll') as HTMLElement | null
    const content = el?.closest('.deck-content') as HTMLElement | null
    if (!el || !scroll || !content) return
    const fit = () => {
      el.style.zoom = ''
      const pad = (node: HTMLElement) => {
        const cs = getComputedStyle(node)
        return parseFloat(cs.paddingTop) + parseFloat(cs.paddingBottom)
      }
      const avail = content.clientHeight - pad(content) - pad(scroll)
      const natural = el.offsetHeight
      if (natural > avail) el.style.zoom = String(Math.max(0.5, (avail / natural) * 0.995))
    }
    fit()
    const ro = new ResizeObserver(fit)
    ro.observe(content)
    document.fonts?.ready.then(fit)
    return () => ro.disconnect()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
  return ref
}

// ---------- Сценарии: вход в кабинет ----------
function Scenarios() {
  const navigate = useNavigate()
  const [personas, setPersonas] = useState<PersonaCard[]>([])
  const [scenarios, setScenarios] = useState<ScenarioInfo[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    // Карточки героев публичные (имя, возраст, описание) — данные счёта открываются только после выбора героя
    Promise.all([api.personas(), api.scenarios()])
      .then(([p, s]) => {
        setPersonas(p)
        setScenarios(s)
      })
      .catch(() => setError('Не удалось подключиться к серверу. Запустите бэкенд: uvicorn app.main:app'))
  }, [])

  const steps = (n: number) => `${n} ${n % 10 >= 2 && n % 10 <= 4 && (n < 10 || n > 20) ? 'шага' : 'шагов'}`
  // Экран помещается без прокрутки: на широком экране — заголовок слева и Снежа справа, ниже карточки 3 + 2;
  // на телефоне — заголовок, Снежа и компактный список героев (index.css, раздел «Экран выбора героя»)
  return (
    <FitScreen deps={[personas.length, scenarios.length, error]}>
      <div className="scn-head">
        <div className="scn-intro">
          <p className="text-sm font-bold uppercase tracking-[0.14em] text-brand">Попробуйте сами</p>
          <h2 className="scn-title mt-1.5">Выберите героя</h2>
          <p className="scn-lead">Нажмите «Проиграть сценарий» в кабинете — или пополняйте, переводите и платите сами.</p>
        </div>
        {/* Выбор героя: Снежа машет и подсказывает, с кого начать (событие hero_select) */}
        <div className="scn-snezha">
          <Snezha emotion={emotionFor('hero_select')} crop="bust" fade playMs={playFor(emotionFor('hero_select'), 5000)} className="scn-snezha-img" />
          <p className="scn-say">
            <span className="hidden lg:inline">Я Снежа, помощница «Старта». Впервые здесь? Начните с Артёма — за 2 минуты он покажет всю идею</span>
            <span className="lg:hidden">Я Снежа! Впервые здесь? Начните с Артёма — он покажет всю идею</span>
          </p>
        </div>
      </div>
      {error && <SnezhaError text={error} className="mt-4" />}
      <div className="scn-grid">
        {personas.map((p, i) => {
          const scenario = scenarios.find((s) => s.persona === p.id)
          return (
            <button
              key={p.id}
              onClick={async () => {
                // Выбор героя открывает его сессию (Б5). Счёт, пройденные истории и сценарий сохраняются между входами;
                // начать с чистого листа — кнопка «Сбросить аккаунт» в кабинете
                try {
                  await openSession(p.id)
                } catch {
                  return setError('Не удалось открыть кабинет. Обновите страницу и попробуйте ещё раз.')
                }
                navigate(`/u/${p.id}`)
              }}
              className={`scn-card scn-${p.id} ${i === 3 ? 'scn-row2-a' : i === 4 ? 'scn-row2-b' : ''}`}
              aria-label={`Войти за героя: ${p.name}, ${p.age}`}
            >
              <span className="scn-top">
                <PersonaAvatar id={p.id} name={p.name} className="scn-avatar" />
                <span className="min-w-0 flex-1">
                  <span className="scn-name">{p.name}, {p.age}</span>
                  <span className="scn-meta">
                    <span className="scn-tag">{PERSONA_TAGS[p.id]}</span>
                    {scenario && <span className="scn-steps">{steps(scenario.steps_count)}</span>}
                  </span>
                </span>
              </span>
              <span className="scn-bottom">
                {scenario && <span className="scn-bubble">{scenario.title}</span>}
                <span className="scn-go" aria-hidden><Icon name="send" size={18} /></span>
              </span>
            </button>
          )
        })}
      </div>
      {/* Логотип команды: на светлой теме — с тёмной надписью, на тёмной — с белой (index.css, .logo-on-*) */}
      <div className="scn-foot">
        <img src="/brand/nexus-horizontal.png" alt="nexus" width={106} height={32} className="logo-on-light h-8 w-auto" />
        <img src="/brand/nexus-horizontal-on-dark.png" alt="nexus" width={106} height={32} className="logo-on-dark h-8 w-auto" />
        <p className="text-xs text-muted">
          <span className="hidden sm:inline">«Старт» — концепт молодёжного раздела для ВТБ Онлайн, команда nexus. </span>
          Данные в демо синтетические. Это не юридическая консультация.
        </p>
      </div>
    </FitScreen>
  )
}
