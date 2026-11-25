// Сгенерировано docs/brand/mascot/build_mascot.py из content/mascot.json — руками не править.

export const SNEZHA_NAME = "Снежа"
export const SNEZHA_TIMING = {"show_ms": 3500, "shrink_ms": 450} as const
// Пропорции холстов (ширина / высота): body — стоя, общий для этих эмоций; sit — сидя. У «по пояс» — своя у каждой эмоции
export const SNEZHA_ASPECT = {"body": 0.7833, "sit": 1.3214} as const

export const SNEZHA_EMOTIONS = {
  hello: { title: "Привет", crop: 'body', ms: 2583, anim: require('../../assets/images/mascot/hello.webp') as number | null, still: require('../../assets/images/mascot/hello.png') as number, bust: { anim: require('../../assets/images/mascot/hello_bust.webp') as number, still: require('../../assets/images/mascot/hello_bust.png') as number, aspect: 0.8375 } as { anim: number; still: number; aspect: number } | null },
  think: { title: "Думает", crop: 'body', ms: 2917, anim: require('../../assets/images/mascot/think.webp') as number | null, still: require('../../assets/images/mascot/think.png') as number, bust: { anim: require('../../assets/images/mascot/think_bust.webp') as number, still: require('../../assets/images/mascot/think_bust.png') as number, aspect: 0.7812 } as { anim: number; still: number; aspect: number } | null },
  surprise: { title: "Удивление", crop: 'body', ms: 2000, anim: require('../../assets/images/mascot/surprise.webp') as number | null, still: require('../../assets/images/mascot/surprise.png') as number, bust: { anim: require('../../assets/images/mascot/surprise_bust.webp') as number, still: require('../../assets/images/mascot/surprise_bust.png') as number, aspect: 0.5938 } as { anim: number; still: number; aspect: number } | null },
  stop: { title: "Стоп", crop: 'body', ms: 2000, anim: require('../../assets/images/mascot/stop.webp') as number | null, still: require('../../assets/images/mascot/stop.png') as number, bust: { anim: require('../../assets/images/mascot/stop_bust.webp') as number, still: require('../../assets/images/mascot/stop_bust.png') as number, aspect: 0.775 } as { anim: number; still: number; aspect: number } | null },
  support: { title: "Поддержка", crop: 'sit', ms: 2583, anim: require('../../assets/images/mascot/support.webp') as number | null, still: require('../../assets/images/mascot/support.png') as number, bust: null as { anim: number; still: number; aspect: number } | null },
  joy: { title: "Радость", crop: 'body', ms: 2875, anim: require('../../assets/images/mascot/joy.webp') as number | null, still: require('../../assets/images/mascot/joy.png') as number, bust: { anim: require('../../assets/images/mascot/joy_bust.webp') as number, still: require('../../assets/images/mascot/joy_bust.png') as number, aspect: 1.3 } as { anim: number; still: number; aspect: number } | null },
  celebrate: { title: "Праздник", crop: 'body', ms: 2833, anim: require('../../assets/images/mascot/celebrate.webp') as number | null, still: require('../../assets/images/mascot/celebrate.png') as number, bust: { anim: require('../../assets/images/mascot/celebrate_bust.webp') as number, still: require('../../assets/images/mascot/celebrate_bust.png') as number, aspect: 1.6625 } as { anim: number; still: number; aspect: number } | null },
  sad: { title: "Грусть", crop: 'body', ms: 2000, anim: require('../../assets/images/mascot/sad.webp') as number | null, still: require('../../assets/images/mascot/sad.png') as number, bust: { anim: require('../../assets/images/mascot/sad_bust.webp') as number, still: require('../../assets/images/mascot/sad_bust.png') as number, aspect: 0.6438 } as { anim: number; still: number; aspect: number } | null },
  wink: { title: "Подмигивание", crop: 'body', ms: 2167, anim: require('../../assets/images/mascot/wink.webp') as number | null, still: require('../../assets/images/mascot/wink.png') as number, bust: { anim: require('../../assets/images/mascot/wink_bust.webp') as number, still: require('../../assets/images/mascot/wink_bust.png') as number, aspect: 0.7875 } as { anim: number; still: number; aspect: number } | null },
  sit: { title: "Сидит", crop: 'sit', ms: 0, anim: null as number | null, still: require('../../assets/images/mascot/sit.png') as number, bust: null as { anim: number; still: number; aspect: number } | null },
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
