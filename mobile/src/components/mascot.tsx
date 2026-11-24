// Снежа в круге — шапка главной, вкладка «Забота», шапка чата, уведомления (эмоция «ожидание», только голова).
// Тревога — красное кольцо вокруг. То же на сайте — frontend/src/components/Assistant.tsx (Mascot).
import { SnezhaHead } from './snezha'

export function Mascot({ size = 44, mood = 'calm' }: { size?: number; mood?: 'calm' | 'alert' }) {
  return <SnezhaHead size={size} alert={mood === 'alert'} />
}
