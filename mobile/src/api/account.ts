// Счёт героя со стенда в той же форме, что у офлайн-движка (engine/types: Account), — экраны не знают, откуда данные.
import type { Account } from '@/engine/types'

import { api } from './client'

/**
 * Загружает героя, операции, цели и прогресс. Поля, которых нет в API (последний перехват для «Что видит банк»,
 * пауза исходящих, пакеты скриншотов), берутся из прежней копии счёта — их заполняют ответы на действия клиента.
 */
export async function fetchAccount(personaId: string, prev?: Account | null): Promise<Account> {
  const [persona, transactions, goals, progress] = await Promise.all([
    api.persona(personaId),
    api.transactions(personaId),
    api.goals(personaId),
    api.getProgress(personaId),
  ])
  return {
    persona,
    transactions: [...transactions].sort((a, b) => a.ts.localeCompare(b.ts)),
    outgoingPausedUntil: prev?.outgoingPausedUntil ?? null,
    xp: progress.xp,
    done: progress.done,
    lastIntercept: prev?.lastIntercept ?? null,
    goals,
    evidence: prev?.evidence ?? {},
  }
}
