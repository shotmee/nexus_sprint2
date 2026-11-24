// Сгенерировано docs/brand/mascot/build_mascot.py из content/mascot.json — руками не править.

export const SNEZHA_NAME = "Снежа"
export const SNEZHA_TIMING = {"show_ms": 3500, "shrink_ms": 450, "corner_ms": 2500} as const
export const SNEZHA_STILL_BELOW = 40
// Пропорции холстов (ширина / высота): body — стоя, общий для этих эмоций; sit — сидя; head — голова
export const SNEZHA_ASPECT = {"body": 0.7833, "head": 1.0, "sit": 1.3214} as const

export const SNEZHA_EMOTIONS = {
  hello: { title: "Привет", crop: 'body', ms: 2583, anim: require('../../assets/images/mascot/hello.webp') as number | null, still: require('../../assets/images/mascot/hello.png') as number },
  wait: { title: "Ожидание", crop: 'head', ms: 2583, anim: require('../../assets/images/mascot/wait.webp') as number | null, still: require('../../assets/images/mascot/wait.png') as number },
  think: { title: "Думает", crop: 'body', ms: 2917, anim: require('../../assets/images/mascot/think.webp') as number | null, still: require('../../assets/images/mascot/think.png') as number },
  surprise: { title: "Удивление", crop: 'body', ms: 2000, anim: require('../../assets/images/mascot/surprise.webp') as number | null, still: require('../../assets/images/mascot/surprise.png') as number },
  stop: { title: "Стоп", crop: 'body', ms: 2000, anim: require('../../assets/images/mascot/stop.webp') as number | null, still: require('../../assets/images/mascot/stop.png') as number },
  support: { title: "Поддержка", crop: 'sit', ms: 2583, anim: require('../../assets/images/mascot/support.webp') as number | null, still: require('../../assets/images/mascot/support.png') as number },
  joy: { title: "Радость", crop: 'body', ms: 2875, anim: require('../../assets/images/mascot/joy.webp') as number | null, still: require('../../assets/images/mascot/joy.png') as number },
  celebrate: { title: "Праздник", crop: 'body', ms: 2833, anim: require('../../assets/images/mascot/celebrate.webp') as number | null, still: require('../../assets/images/mascot/celebrate.png') as number },
  sad: { title: "Грусть", crop: 'body', ms: 2000, anim: require('../../assets/images/mascot/sad.webp') as number | null, still: require('../../assets/images/mascot/sad.png') as number },
  wink: { title: "Подмигивание", crop: 'body', ms: 2167, anim: require('../../assets/images/mascot/wink.webp') as number | null, still: require('../../assets/images/mascot/wink.png') as number },
  sit: { title: "Сидит", crop: 'sit', ms: 0, anim: null as number | null, still: require('../../assets/images/mascot/sit.png') as number },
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
