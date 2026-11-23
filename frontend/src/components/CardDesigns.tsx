import Modal from './Modal'

// Дизайны карты для герой-зоны. Пока — градиенты по цветам радуги; когда будут готовые дизайны, заменим список.
export const CARD_DESIGNS: string[] = [
  'linear-gradient(135deg, #ff4d5e 0%, #ff9a8b 100%)',
  'linear-gradient(135deg, #ff6a00 0%, #ffb347 100%)',
  'linear-gradient(135deg, #f0a500 0%, #ffd54f 100%)',
  'linear-gradient(135deg, #12a46a 0%, #5fd39c 100%)',
  'linear-gradient(135deg, #0a9fd8 0%, #5fdcff 100%)',
  'linear-gradient(135deg, #2b3cff 0%, #2ec5ff 100%)',
  'linear-gradient(135deg, #6a3df5 0%, #c56bff 100%)',
]

// Выбор хранится только в браузере, у каждого героя свой: это настройка вида, на сервер не уходит
const key = (personaId: string) => `start-card-design:${personaId}`

export function loadCardDesign(personaId: string): string | null {
  try {
    return localStorage.getItem(key(personaId))
  } catch {
    return null
  }
}

export function saveCardDesign(personaId: string, design: string | null) {
  try {
    if (design) localStorage.setItem(key(personaId), design)
    else localStorage.removeItem(key(personaId))
  } catch {
    // без хранилища (приватный режим) — выбор живёт до перезагрузки
  }
}

export function CardDesignModal({ base, current, onPick, onClose }: { base: string; current: string; onPick: (design: string | null) => void; onClose: () => void }) {
  const all: [string | null, string][] = [[null, base], ...CARD_DESIGNS.map((d): [string | null, string] => [d, d])]
  return (
    <Modal title="" onClose={onClose} width="max-w-[560px]">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {all.map(([value, bg]) => (
          <button
            key={bg}
            onClick={() => onPick(value)}
            aria-label="Дизайн карты"
            aria-pressed={current === bg}
            className={`aspect-[1.586] rounded-2xl transition hover:-translate-y-0.5 ${current === bg ? 'ring-4 ring-brand ring-offset-2 ring-offset-surface' : ''}`}
            style={{ background: bg, boxShadow: 'var(--shadow-card)' }}
          />
        ))}
      </div>
    </Modal>
  )
}
