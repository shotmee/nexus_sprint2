import Icon from './Icon'

// Свои люди героя — те же, что «Переводили раньше» в окне перевода. Клик — перевод этому человеку.
const COLORS = ['var(--color-story-butter)', 'var(--color-story-sky)', 'var(--color-story-coral)', 'var(--color-story-mint)', 'var(--color-brand)']

export default function FrequentRecipients({ names, onPick, onNew }: { names: string[]; onPick: (name: string) => void; onNew: () => void }) {
  return (
    <div className="card flex flex-col p-6">
      <h3 className="text-[18px] font-bold">Частые получатели</h3>
      <div className="mt-4 flex flex-1 flex-wrap items-center gap-x-6 gap-y-4">
        {names.slice(0, 5).map((n, i) => (
          <button key={n} onClick={() => onPick(n)} className="group flex w-[68px] flex-col items-center gap-1.5 text-sm" title={`Перевести: ${n}`}>
            <span className="grid size-12 place-items-center rounded-full text-lg font-bold text-white transition group-hover:scale-105" style={{ background: COLORS[i % COLORS.length] }}>
              {n[0]}
            </span>
            <span className="w-full truncate text-center">{n.split(' (')[0]}</span>
          </button>
        ))}
        <button onClick={onNew} className="group flex w-[64px] flex-col items-center gap-1.5 text-sm text-muted">
          <span className="grid size-12 place-items-center rounded-full border-2 border-dashed border-line transition group-hover:border-brand group-hover:text-brand">
            <Icon name="plus" size={18} />
          </span>
          По номеру
        </button>
      </div>
    </div>
  )
}
