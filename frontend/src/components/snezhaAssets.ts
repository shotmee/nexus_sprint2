// Сгенерировано docs/brand/mascot/build_mascot.py из content/mascot.json — руками не править.
import helloStill from '../assets/mascot/hello.png'
import helloAnim from '../assets/mascot/hello.webp'
import helloBustStill from '../assets/mascot/hello_bust.png'
import helloBustAnim from '../assets/mascot/hello_bust.webp'
import thinkStill from '../assets/mascot/think.png'
import thinkAnim from '../assets/mascot/think.webp'
import thinkBustStill from '../assets/mascot/think_bust.png'
import thinkBustAnim from '../assets/mascot/think_bust.webp'
import surpriseStill from '../assets/mascot/surprise.png'
import surpriseAnim from '../assets/mascot/surprise.webp'
import surpriseBustStill from '../assets/mascot/surprise_bust.png'
import surpriseBustAnim from '../assets/mascot/surprise_bust.webp'
import stopStill from '../assets/mascot/stop.png'
import stopAnim from '../assets/mascot/stop.webp'
import stopBustStill from '../assets/mascot/stop_bust.png'
import stopBustAnim from '../assets/mascot/stop_bust.webp'
import supportStill from '../assets/mascot/support.png'
import supportAnim from '../assets/mascot/support.webp'
import joyStill from '../assets/mascot/joy.png'
import joyAnim from '../assets/mascot/joy.webp'
import joyBustStill from '../assets/mascot/joy_bust.png'
import joyBustAnim from '../assets/mascot/joy_bust.webp'
import celebrateStill from '../assets/mascot/celebrate.png'
import celebrateAnim from '../assets/mascot/celebrate.webp'
import celebrateBustStill from '../assets/mascot/celebrate_bust.png'
import celebrateBustAnim from '../assets/mascot/celebrate_bust.webp'
import sadStill from '../assets/mascot/sad.png'
import sadAnim from '../assets/mascot/sad.webp'
import sadBustStill from '../assets/mascot/sad_bust.png'
import sadBustAnim from '../assets/mascot/sad_bust.webp'
import winkStill from '../assets/mascot/wink.png'
import winkAnim from '../assets/mascot/wink.webp'
import winkBustStill from '../assets/mascot/wink_bust.png'
import winkBustAnim from '../assets/mascot/wink_bust.webp'
import sitStill from '../assets/mascot/sit.png'

export const SNEZHA_NAME = "Снежа"
export const SNEZHA_TIMING = {"show_ms": 3500, "shrink_ms": 450} as const
// Пропорции холстов (ширина / высота): body — стоя, общий для этих эмоций; sit — сидя. У «по пояс» — своя у каждой эмоции
export const SNEZHA_ASPECT = {"body": 0.7833, "sit": 1.3214} as const

export const SNEZHA_EMOTIONS = {
  hello: { title: "Привет", crop: 'body', ms: 2583, anim: helloAnim as string | null, still: helloStill as string, bust: { anim: helloBustAnim as string, still: helloBustStill as string, aspect: 0.8111, cx: 0.6917 } as { anim: string; still: string; aspect: number; cx: number } | null },
  think: { title: "Думает", crop: 'body', ms: 2958, anim: thinkAnim as string | null, still: thinkStill as string, bust: { anim: thinkBustAnim as string, still: thinkBustStill as string, aspect: 0.7806, cx: 0.5399 } as { anim: string; still: string; aspect: number; cx: number } | null },
  surprise: { title: "Удивление", crop: 'body', ms: 2000, anim: surpriseAnim as string | null, still: surpriseStill as string, bust: { anim: surpriseBustAnim as string, still: surpriseBustStill as string, aspect: 0.5938, cx: 0.4584 } as { anim: string; still: string; aspect: number; cx: number } | null },
  stop: { title: "Стоп", crop: 'body', ms: 2000, anim: stopAnim as string | null, still: stopStill as string, bust: { anim: stopBustAnim as string, still: stopBustStill as string, aspect: 0.775, cx: 0.4019 } as { anim: string; still: string; aspect: number; cx: number } | null },
  support: { title: "Поддержка", crop: 'sit', ms: 2583, anim: supportAnim as string | null, still: supportStill as string, bust: null as { anim: string; still: string; aspect: number; cx: number } | null },
  joy: { title: "Радость", crop: 'body', ms: 2917, anim: joyAnim as string | null, still: joyStill as string, bust: { anim: joyBustAnim as string, still: joyBustStill as string, aspect: 1.3, cx: 0.2513 } as { anim: string; still: string; aspect: number; cx: number } | null },
  celebrate: { title: "Праздник", crop: 'body', ms: 2792, anim: celebrateAnim as string | null, still: celebrateStill as string, bust: { anim: celebrateBustAnim as string, still: celebrateBustStill as string, aspect: 1.6625, cx: 0.385 } as { anim: string; still: string; aspect: number; cx: number } | null },
  sad: { title: "Грусть", crop: 'body', ms: 2000, anim: sadAnim as string | null, still: sadStill as string, bust: { anim: sadBustAnim as string, still: sadBustStill as string, aspect: 0.6438, cx: 0.4963 } as { anim: string; still: string; aspect: number; cx: number } | null },
  wink: { title: "Подмигивание", crop: 'body', ms: 2167, anim: winkAnim as string | null, still: winkStill as string, bust: { anim: winkBustAnim as string, still: winkBustStill as string, aspect: 0.7875, cx: 0.5715 } as { anim: string; still: string; aspect: number; cx: number } | null },
  sit: { title: "Сидит", crop: 'sit', ms: 0, anim: null as string | null, still: sitStill as string, bust: null as { anim: string; still: string; aspect: number; cx: number } | null },
} as const

export type SnezhaEmotion = keyof typeof SNEZHA_EMOTIONS

// Событие продукта → эмоция
export const SNEZHA_EVENTS = {
  hero_select: 'hello',
  first_visit: 'hello',
  incoming_stranger: 'surprise',
  transfer_intercepted: 'stop',
  sos_open: 'support',
  lesson_done: 'joy',
  quiz_right: 'joy',
  xp_gained: 'joy',
  avatar_item: 'joy',
  quest_good: 'celebrate',
  safe_exit_done: 'celebrate',
  scenario_done: 'celebrate',
  quest_bad: 'sad',
  quiz_wrong: 'sad',
  shield_risky: 'surprise',
  shield_safe: 'wink',
  lesson_hint: 'wink',
  empty: 'sit',
  landing: 'hello',
  login: 'hello',
  how_it_works: 'think',
  shield_checking: 'think',
  pressure: 'stop',
  threat: 'support',
  after_cancel: 'support',
  level_up: 'celebrate',
  goal_reached: 'celebrate',
  goal_deposit: 'joy',
  birthday: 'celebrate',
  bridge: 'hello',
  pushkin: 'hello',
  tour_start: 'hello',
  tour_step: 'wink',
  tour_end: 'joy',
  error: 'sad',
  loading: 'think',
} as const satisfies Record<string, SnezhaEmotion>

export type SnezhaEvent = keyof typeof SNEZHA_EVENTS
