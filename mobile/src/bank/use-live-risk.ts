// Риск «прямо сейчас» для главной, «Заботы», «Что видит банк» и окон сценария.
// Без сети — считается на телефоне. На стенде — GET /api/risk/{герой}/live после каждого изменения счёта;
// до первого ответа — расчёт по копии счёта, дальше — последний ответ сервера (без мигания между ними).
import { useEffect, useMemo, useState } from 'react'

import { api } from '@/api/client'
import { liveRisk } from '@/engine/risk'
import type { LiveRisk } from '@/engine/types'
import { useAccount, useApp } from '@/store/app-store'

export function useLiveRisk(): LiveRisk | null {
  const acc = useAccount()
  const stand = useApp((s) => s.mode === 'stand')
  const computed = useMemo(() => (acc ? liveRisk(acc) : null), [acc])
  const [server, setServer] = useState<LiveRisk | null>(null)

  useEffect(() => {
    if (!stand || !acc) return
    let alive = true
    api
      .liveRisk(acc.persona.id)
      .then((risk) => alive && setServer(risk))
      .catch(() => {})
    return () => {
      alive = false
    }
  }, [acc, stand])

  if (!stand) return computed
  return server && acc && server.persona_id === acc.persona.id ? server : computed
}
