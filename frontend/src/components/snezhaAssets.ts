// Сгенерировано docs/brand/mascot/build_mascot.py из content/mascot.json — руками не править.
import helloStill from '../assets/mascot/hello.png'
import helloAnim from '../assets/mascot/hello.webp'
import waitStill from '../assets/mascot/wait.png'
import waitAnim from '../assets/mascot/wait.webp'
import thinkStill from '../assets/mascot/think.png'
import thinkAnim from '../assets/mascot/think.webp'
import surpriseStill from '../assets/mascot/surprise.png'
import surpriseAnim from '../assets/mascot/surprise.webp'
import stopStill from '../assets/mascot/stop.png'
import stopAnim from '../assets/mascot/stop.webp'
import supportStill from '../assets/mascot/support.png'
import supportAnim from '../assets/mascot/support.webp'
import joyStill from '../assets/mascot/joy.png'
import joyAnim from '../assets/mascot/joy.webp'
import celebrateStill from '../assets/mascot/celebrate.png'
import celebrateAnim from '../assets/mascot/celebrate.webp'
import sadStill from '../assets/mascot/sad.png'
import sadAnim from '../assets/mascot/sad.webp'
import winkStill from '../assets/mascot/wink.png'
import winkAnim from '../assets/mascot/wink.webp'
import sitStill from '../assets/mascot/sit.png'

export const SNEZHA_NAME = "Снежа"
export const SNEZHA_TIMING = {"show_ms": 3500, "shrink_ms": 450, "corner_ms": 2500} as const
export const SNEZHA_STILL_BELOW = 40
// Пропорции холстов (ширина / высота): body — стоя, общий для этих эмоций; sit — сидя; head — голова
export const SNEZHA_ASPECT = {"body": 0.7833, "head": 1.0, "sit": 1.3214} as const

export const SNEZHA_EMOTIONS = {
  hello: { title: "Привет", crop: 'body', ms: 2583, anim: helloAnim as string | null, still: helloStill as string },
  wait: { title: "Ожидание", crop: 'head', ms: 2583, anim: waitAnim as string | null, still: waitStill as string },
  think: { title: "Думает", crop: 'body', ms: 2917, anim: thinkAnim as string | null, still: thinkStill as string },
  surprise: { title: "Удивление", crop: 'body', ms: 2000, anim: surpriseAnim as string | null, still: surpriseStill as string },
  stop: { title: "Стоп", crop: 'body', ms: 2000, anim: stopAnim as string | null, still: stopStill as string },
  support: { title: "Поддержка", crop: 'sit', ms: 2583, anim: supportAnim as string | null, still: supportStill as string },
  joy: { title: "Радость", crop: 'body', ms: 2875, anim: joyAnim as string | null, still: joyStill as string },
  celebrate: { title: "Праздник", crop: 'body', ms: 2833, anim: celebrateAnim as string | null, still: celebrateStill as string },
  sad: { title: "Грусть", crop: 'body', ms: 2000, anim: sadAnim as string | null, still: sadStill as string },
  wink: { title: "Подмигивание", crop: 'body', ms: 2167, anim: winkAnim as string | null, still: winkStill as string },
  sit: { title: "Сидит", crop: 'sit', ms: 0, anim: null as string | null, still: sitStill as string },
} as const

export type SnezhaEmotion = keyof typeof SNEZHA_EMOTIONS

// Событие продукта → эмоция
export const SNEZHA_EVENTS = {
  hero_select: 'hello',
  first_visit: 'hello',
  assistant: 'wait',
  chat_header: 'wait',
  push: 'wait',
  assistant_typing: 'think',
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
} as const satisfies Record<string, SnezhaEmotion>

export type SnezhaEvent = keyof typeof SNEZHA_EVENTS
