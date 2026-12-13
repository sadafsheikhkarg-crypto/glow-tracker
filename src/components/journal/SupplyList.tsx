import { useState } from 'react'
import { Check, Package, Plus, ShoppingBag, X } from 'lucide-react'
import { Card } from '../ui/Card'
import { SUPPLIES, SUPPLY_STATUSES, needsRestock } from '../../data/journal'
import type { SupplyStatus } from '../../data/types'
import { useShopping, useSupplies } from '../../hooks/useAppData'
import { uid } from '../../lib/util'

const STATUS_CLS: Record<SupplyStatus, string> = {
  voll: 'bg-mint-100 text-mint-600 border-mint-200',
  halb: 'bg-lav-100 text-lav-600 border-lav-200',
  'fast leer': 'bg-amber-100 text-amber-800 border-amber-200',
  leer: 'bg-blush-200 text-blush-600 border-blush-300',
}

export function SupplyList() {
  const [status, setStatus] = useSupplies()
  const [custom, setCustom] = useShopping()
  const [newItem, setNewItem] = useState('')

  const toBuy = SUPPLIES.filter((s) => needsRestock(status[s.id]))
  const groups = ['Skincare', 'Tee', 'Ernährung'] as const

  const addCustom = () => {
    const name = newItem.trim()
    if (!name) return
    setCustom((c) => [...c, { id: uid(), name, done: false }])
    setNewItem('')
  }

  return (
    <>
      <Card
        title="Einkaufsliste"
        subtitle="„Fast leer“ und „leer“ landen automatisch hier"
        icon={ShoppingBag}
        tone="blush"
        action={<span className="text-xs font-bold text-blush-600">{toBuy.length + custom.filter((c) => !c.done).length}</span>}
      >
        {toBuy.length === 0 && custom.length === 0 && (
          <p className="text-sm text-ink-soft">Alles da – nichts zu besorgen. 🛍️</p>
        )}
        <ul className="space-y-1.5">
          {toBuy.map((s) => (
            <li key={s.id} className="flex items-center gap-2 rounded-2xl bg-white px-3 py-2">
              <span className={`rounded-full border px-2 py-0.5 text-[10px] font-bold ${STATUS_CLS[status[s.id]]}`}>
                {status[s.id]}
              </span>
              <span className="min-w-0 flex-1 truncate text-sm font-semibold text-ink">{s.name}</span>
              <button
                type="button"
                onClick={() => setStatus((st) => ({ ...st, [s.id]: 'voll' }))}
                className="flex shrink-0 items-center gap-1 rounded-full bg-mint-100 px-2.5 py-1 text-[11px] font-bold text-mint-600"
              >
                <Check size={12} /> Gekauft
              </button>
            </li>
          ))}
          {custom.map((c) => (
            <li key={c.id} className="flex items-center gap-2 rounded-2xl bg-white px-3 py-2">
              <button
                type="button"
                aria-label={c.done ? 'Als offen markieren' : 'Als gekauft markieren'}
                onClick={() => setCustom((list) => list.map((x) => (x.id === c.id ? { ...x, done: !x.done } : x)))}
                className={`grid h-5 w-5 shrink-0 place-items-center rounded-full border-2 ${
                  c.done ? 'border-mint-400 bg-mint-400 text-white' : 'border-blush-300'
                }`}
              >
                {c.done && <Check size={11} strokeWidth={3} />}
              </button>
              <span className={`min-w-0 flex-1 truncate text-sm font-semibold ${c.done ? 'text-ink-faint line-through' : 'text-ink'}`}>
                {c.name}
              </span>
              <button
                type="button"
                aria-label="Entfernen"
                onClick={() => setCustom((list) => list.filter((x) => x.id !== c.id))}
                className="text-blush-400"
              >
                <X size={15} />
              </button>
            </li>
          ))}
        </ul>
        <div className="mt-2 flex gap-2">
          <input
            value={newItem}
            onChange={(e) => setNewItem(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && addCustom()}
            placeholder="Weiteren Artikel hinzufügen"
            className="min-w-0 flex-1 rounded-2xl border border-blush-100 bg-white px-3 py-2 text-sm outline-none focus:border-blush-300"
          />
          <button
            type="button"
            onClick={addCustom}
            aria-label="Hinzufügen"
            className="grid w-10 place-items-center rounded-2xl bg-blush-400 text-white"
          >
            <Plus size={18} />
          </button>
        </div>
        {custom.some((c) => c.done) && (
          <button
            type="button"
            onClick={() => setCustom((list) => list.filter((x) => !x.done))}
            className="mt-2 text-[11px] font-bold text-blush-500"
          >
            Erledigte entfernen
          </button>
        )}
      </Card>

      <Card title="Vorrat" subtitle="Tippe auf den Füllstand" icon={Package}>
        <div className="space-y-4">
          {groups.map((g) => (
            <div key={g}>
              <p className="mb-1.5 text-xs font-bold uppercase tracking-wide text-ink-faint">{g}</p>
              <ul className="space-y-2">
                {SUPPLIES.filter((s) => s.group === g).map((s) => {
                  const current = status[s.id] ?? 'voll'
                  return (
                    <li key={s.id} className="rounded-2xl border border-blush-100 bg-white px-3 py-2">
                      <p className="text-sm font-semibold text-ink">{s.name}</p>
                      <div className="mt-1.5 grid grid-cols-4 gap-1">
                        {SUPPLY_STATUSES.map((st) => (
                          <button
                            key={st}
                            type="button"
                            onClick={() => setStatus((prev) => ({ ...prev, [s.id]: st }))}
                            aria-pressed={current === st}
                            className={`rounded-xl border px-1 py-1 text-[10px] font-bold transition ${
                              current === st ? STATUS_CLS[st] : 'border-blush-50 bg-blush-50/50 text-ink-faint'
                            }`}
                          >
                            {st}
                          </button>
                        ))}
                      </div>
                    </li>
                  )
                })}
              </ul>
            </div>
          ))}
        </div>
      </Card>
    </>
  )
}
