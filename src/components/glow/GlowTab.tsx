import { useState } from 'react'
import {
  Bed,
  Coffee,
  CupSoda,
  Droplet,
  GlassWater,
  Hand,
  Leaf,
  Milk,
  Minus,
  Plus,
  RotateCcw,
  Salad,
  Sparkles,
  Undo2,
} from 'lucide-react'
import { Card } from '../ui/Card'
import { CheckRow } from '../ui/CheckRow'
import { Button, Chip, Notice } from '../ui/Controls'
import {
  ANCHORS,
  CAFFEINE_CUTOFF_HOUR,
  DRINKS,
  DRINK_ORDER,
  HYDRATION_GOAL_ML,
  NUTRITION_CHECKS,
  PILLOW_PER_WEEK,
  POT_GLASSES,
  POT_GLASS_ML,
  POT_REMINDER_HOUR,
  POT_TEAS,
  PROTEIN_GOAL,
  PROTEIN_SOURCES,
  QUICK_ADD,
  SLEEP_GOAL,
} from '../../data/glow'
import type { DrinkEntry, DrinkId, PotTea } from '../../data/types'
import {
  EMPTY_HYDRATION,
  EMPTY_NUTRITION,
  useDay,
  useHydration,
  useNutrition,
  usePillow,
  usePot,
} from '../../hooks/useAppData'
import { addDays, dateKey, daysBetween, formatShort, formatTime, weekKeys } from '../../lib/date'
import { toggleIn, uid } from '../../lib/util'

const QUICK_ICONS = [GlassWater, Coffee, CupSoda]

export function GlowTab({ now }: { now: Date }) {
  const today = dateKey(now)
  const hour = now.getHours()
  const afterCutoff = hour >= CAFFEINE_CUTOFF_HOUR

  const [hydration, setHydration] = useHydration()
  const [day, updateDay] = useDay(hydration, setHydration, today, EMPTY_HYDRATION)
  const [pot, setPot] = usePot()
  const [nutrition, setNutrition] = useNutrition()
  const [food, updateFood] = useDay(nutrition, setNutrition, today, EMPTY_NUTRITION)
  const [pillow, setPillow] = usePillow()

  const [drink, setDrink] = useState<DrinkId>(afterCutoff ? 'boricha' : 'water')
  const [potType, setPotType] = useState<PotTea>(pot?.type ?? 'boricha')
  const [proteinSlot, setProteinSlot] = useState<number | null>(null)

  const total = day.entries.reduce((a, e) => a + e.ml, 0)
  const pct = Math.min(100, Math.round((total / HYDRATION_GOAL_ML) * 100))

  const addEntry = (ml: number, d: DrinkId, extra: Partial<DrinkEntry> = {}) =>
    updateDay((h) => ({ entries: [...h.entries, { id: uid(), ml, drink: d, at: new Date().toISOString(), ...extra }] }))

  const undoLast = () => {
    const last = day.entries.at(-1)
    if (!last) return
    if (last.fromPot) setPot((p) => (p ? { ...p, glassesLeft: Math.min(POT_GLASSES, p.glassesLeft + 1) } : p))
    updateDay((h) => ({ entries: h.entries.filter((e) => e.id !== last.id) }))
  }

  const toggleAnchor = (id: string) => {
    const anchor = ANCHORS.find((a) => a.id === id)!
    const existing = day.entries.find((e) => e.anchor === id)
    if (existing) updateDay((h) => ({ entries: h.entries.filter((e) => e.id !== existing.id) }))
    else addEntry(anchor.ml, anchor.drink, { anchor: id })
  }

  const brewPot = () => setPot({ type: potType, glassesLeft: POT_GLASSES, brewedAt: new Date().toISOString() })
  const pourFromPot = () => {
    if (!pot || pot.glassesLeft <= 0) return
    setPot({ ...pot, glassesLeft: pot.glassesLeft - 1 })
    addEntry(POT_GLASS_ML, pot.type, { fromPot: true })
  }
  const potAgeDays = pot ? daysBetween(dateKey(new Date(pot.brewedAt)), today) : 0
  const needsRebrew = !pot || pot.glassesLeft <= 1 || potAgeDays >= 2

  // Protein
  const proteinGrams = food.protein.reduce(
    (a, p) => a + (p ? (PROTEIN_SOURCES.find((s) => s.name === p)?.grams ?? 20) : 0),
    0,
  )
  const proteinCount = food.protein.filter(Boolean).length
  const setProtein = (slot: number, value: string | null) => {
    updateFood((f) => {
      const protein = [...f.protein]
      protein[slot] = value
      return { ...f, protein }
    })
    setProteinSlot(null)
  }

  // Lifestyle
  const thisWeek = weekKeys(now)
  const pillowThisWeek = pillow.filter((d) => thisWeek.includes(d)).length
  const lastPillow = [...pillow].sort().at(-1)
  const daysSincePillow = lastPillow ? daysBetween(lastPillow, today) : null
  const handsStreak = (() => {
    let n = 0
    let d = food.handsOff ? now : addDays(now, -1)
    for (let i = 0; i < 730; i++) {
      if (!nutrition[dateKey(d)]?.handsOff) break
      n++
      d = addDays(d, -1)
    }
    return n
  })()

  const selectedInfo = DRINKS[drink]

  return (
    <div className="space-y-4">
      {/* Tagesziel */}
      <Card tone="blush">
        <div className="flex items-center gap-4">
          <div
            className="relative grid h-24 w-24 shrink-0 place-items-center rounded-full"
            style={{ background: `conic-gradient(#ef8aa6 ${pct * 3.6}deg, #ffe6ec 0deg)` }}
            aria-label={`${pct} Prozent des Tagesziels`}
          >
            <div className="grid h-[78px] w-[78px] place-items-center rounded-full bg-white">
              <div className="text-center leading-tight">
                <Droplet size={16} className="mx-auto text-blush-400" />
                <p className="text-lg font-extrabold text-ink">{pct}%</p>
              </div>
            </div>
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-xs font-semibold text-blush-500">Flüssigkeit heute</p>
            <p className="text-2xl font-extrabold text-ink">
              {(total / 1000).toFixed(2).replace('.', ',')} <span className="text-sm font-bold text-ink-soft">/ 2 L</span>
            </p>
            <p className="text-xs text-ink-soft">
              {total >= HYDRATION_GOAL_ML ? 'Ziel erreicht – glowy! ✨' : `Noch ${HYDRATION_GOAL_ML - total} ml`}
            </p>
          </div>
        </div>

        <div className="no-scrollbar -mx-1 mt-4 flex gap-1.5 overflow-x-auto px-1 pb-1">
          {DRINK_ORDER.map((id) => (
            <Chip key={id} active={drink === id} onClick={() => setDrink(id)}>
              <span className="flex items-center gap-1.5">
                <i className={`h-2 w-2 rounded-full ${DRINKS[id].dot}`} />
                {DRINKS[id].name}
              </span>
            </Chip>
          ))}
        </div>

        {afterCutoff && selectedInfo.caffeine && (
          <div className="mt-2">
            <Notice icon={<Coffee size={13} />}>
              Ab {CAFFEINE_CUTOFF_HOUR}:00 Uhr lieber koffeinfrei: Boricha oder Maisseidentee statt grünem Tee – für
              besseren Schlaf und erholte Haut.
              <span className="mt-1.5 flex gap-1.5">
                <button type="button" className="font-bold underline" onClick={() => setDrink('boricha')}>
                  Boricha wählen
                </button>
                <button type="button" className="font-bold underline" onClick={() => setDrink('oksusu')}>
                  Maisseidentee wählen
                </button>
              </span>
            </Notice>
          </div>
        )}

        <div className="mt-3 grid grid-cols-3 gap-2">
          {QUICK_ADD.map((q, i) => {
            const Icon = QUICK_ICONS[i]
            return (
              <button
                key={q.ml}
                type="button"
                onClick={() => addEntry(q.ml, drink)}
                className="flex flex-col items-center gap-1 rounded-2xl border border-blush-200 bg-white py-3 shadow-soft transition active:scale-95"
              >
                <Icon size={22} className="text-blush-500" />
                <span className="text-base font-extrabold text-ink">+{q.ml}</span>
                <span className="text-[11px] font-semibold text-ink-soft">ml {q.label}</span>
              </button>
            )
          })}
        </div>

        {day.entries.length > 0 && (
          <div className="mt-3">
            <div className="no-scrollbar flex gap-1.5 overflow-x-auto pb-1">
              {[...day.entries].reverse().map((e) => (
                <span
                  key={e.id}
                  className="flex shrink-0 items-center gap-1 rounded-full bg-white px-2.5 py-1 text-[11px] font-semibold text-ink-soft"
                >
                  <i className={`h-1.5 w-1.5 rounded-full ${DRINKS[e.drink].dot}`} />
                  {formatTime(e.at)} · {e.ml} ml
                </span>
              ))}
            </div>
            <button
              type="button"
              onClick={undoLast}
              className="mt-1 flex items-center gap-1 text-[11px] font-bold text-blush-500"
            >
              <Undo2 size={12} /> Letzten Eintrag zurücknehmen
            </button>
          </div>
        )}
      </Card>

      {/* Kanne */}
      <Card title="Tee-Kanne (1 L)" subtitle="Aufbrühen, abkühlen, über den Tag verteilen" icon={Milk} tone="lav">
        <div className="mb-3 flex gap-1.5">
          {POT_TEAS.map((t) => (
            <Chip key={t} tone="lav" active={potType === t} onClick={() => setPotType(t)}>
              {DRINKS[t].name}
            </Chip>
          ))}
        </div>
        {pot ? (
          <div className="rounded-2xl bg-white p-3">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-bold text-ink">{DRINKS[pot.type].name}</p>
                <p className="text-[11px] text-ink-soft">
                  aufgebrüht {formatShort(dateKey(new Date(pot.brewedAt)))} um {formatTime(pot.brewedAt)}
                </p>
              </div>
              <p className="text-right">
                <span className="text-2xl font-extrabold text-lav-600">{pot.glassesLeft}</span>
                <span className="text-xs font-semibold text-ink-soft"> / {POT_GLASSES} Gläser</span>
              </p>
            </div>
            <div className="mt-2 flex gap-1">
              {Array.from({ length: POT_GLASSES }, (_, i) => (
                <span
                  key={i}
                  className={`h-3 flex-1 rounded-full ${i < pot.glassesLeft ? 'bg-lav-300' : 'bg-lav-100'}`}
                />
              ))}
            </div>
            <div className="mt-3 flex gap-2">
              <Button variant="lav" className="flex-1" onClick={pourFromPot} disabled={pot.glassesLeft <= 0}>
                <GlassWater size={16} /> Glas einschenken
              </Button>
              <Button variant="ghost" onClick={brewPot}>
                <RotateCcw size={16} /> Neu
              </Button>
            </div>
          </div>
        ) : (
          <Button variant="lav" className="w-full" onClick={brewPot}>
            <Leaf size={16} /> 1 L Kanne aufgebrüht
          </Button>
        )}
        {pot && potAgeDays >= 2 && (
          <div className="mt-2">
            <Notice>Der Tee steht schon seit {potAgeDays} Tagen – lieber frisch aufbrühen.</Notice>
          </div>
        )}
        {hour >= POT_REMINDER_HOUR && needsRebrew && (
          <div className="mt-2">
            <Notice tone="lav" icon={<Leaf size={13} />}>
              Abend-Erinnerung: Jetzt eine neue Kanne {DRINKS[potType].name} aufsetzen, dann ist sie morgen früh kalt
              und fertig.
            </Notice>
          </div>
        )}
      </Card>

      {/* Trink-Anker */}
      <Card title="Alltags-Trink-Anker" subtitle="Abhaken zählt automatisch zum Tagesziel" icon={Sparkles}>
        <div className="space-y-2">
          {ANCHORS.map((a) => {
            const checked = day.entries.some((e) => e.anchor === a.id)
            const early = a.fromHour !== undefined && hour < a.fromHour && !checked
            return (
              <CheckRow
                key={a.id}
                checked={checked}
                onToggle={() => toggleAnchor(a.id)}
                title={a.label}
                subtitle={`${a.when} · ${a.ml} ml ${DRINKS[a.drink].name}${early ? ' · noch nicht dran' : ''}`}
              />
            )
          })}
        </div>
      </Card>

      {/* Getränke-Wissen */}
      <Card title="Koreanische Tees & Co." icon={Leaf} tone="mint">
        <ul className="space-y-2">
          {DRINK_ORDER.map((id) => {
            const d = DRINKS[id]
            const discouraged = afterCutoff && d.caffeine
            return (
              <li key={id} className={`rounded-2xl bg-white p-3 ${discouraged ? 'opacity-60' : ''}`}>
                <div className="flex items-center justify-between gap-2">
                  <p className="text-sm font-bold text-ink">
                    <i className={`mr-1.5 inline-block h-2 w-2 rounded-full ${d.dot}`} />
                    {d.name}
                    {d.korean && <span className="font-semibold text-ink-soft"> · {d.korean}</span>}
                  </p>
                  <span
                    className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold ${
                      d.caffeine ? 'bg-amber-100 text-amber-800' : 'bg-mint-100 text-mint-600'
                    }`}
                  >
                    {d.caffeine ? 'Koffein' : 'koffeinfrei'}
                  </span>
                </div>
                <p className="mt-1 text-xs text-ink-soft">{d.description}</p>
                {d.note && <p className="mt-1 text-xs font-semibold text-amber-800">{d.note}</p>}
                {discouraged && (
                  <p className="mt-1 text-xs font-semibold text-blush-600">
                    Ab {CAFFEINE_CUTOFF_HOUR}:00 Uhr besser Boricha oder Maisseidentee.
                  </p>
                )}
              </li>
            )
          })}
        </ul>
      </Card>

      {/* Ernährung */}
      <Card title="Teller-Checkpoints" subtitle="Ohne Kalorienzählen – einfach abhaken" icon={Salad}>
        <div className="rounded-2xl border border-blush-100 bg-blush-50 p-3">
          <div className="flex items-center justify-between">
            <p className="text-sm font-bold text-ink">Protein-Bausteine</p>
            <p className="text-xs font-bold text-blush-600">{proteinCount}/3</p>
          </div>
          <p className="text-[11px] text-ink-soft">
            Ziel ca. {PROTEIN_GOAL.min}–{PROTEIN_GOAL.max} g Eiweiß/Tag · gewählt ≈ {proteinGrams} g
            {proteinGrams > 0 && proteinGrams < PROTEIN_GOAL.min ? ' – den Rest liefern Brot, Nüsse & Co.' : ''}
          </p>
          <div className="mt-2 grid grid-cols-3 gap-2">
            {food.protein.map((p, i) => (
              <button
                key={i}
                type="button"
                onClick={() => setProteinSlot(proteinSlot === i ? null : i)}
                className={`min-h-16 rounded-2xl border px-2 py-2 text-center text-[11px] font-bold leading-tight transition ${
                  p ? 'border-mint-200 bg-mint-100 text-mint-600' : 'border-dashed border-blush-300 bg-white text-ink-faint'
                } ${proteinSlot === i ? 'ring-2 ring-blush-300' : ''}`}
              >
                {p ? p : `Baustein ${i + 1}`}
              </button>
            ))}
          </div>
          {proteinSlot !== null && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {PROTEIN_SOURCES.map((s) => (
                <Chip key={s.name} tone="mint" onClick={() => setProtein(proteinSlot, s.name)}>
                  {s.name} · {s.grams} g
                </Chip>
              ))}
              {food.protein[proteinSlot] && (
                <Chip onClick={() => setProtein(proteinSlot, null)}>Entfernen</Chip>
              )}
            </div>
          )}
        </div>
        <div className="mt-2 space-y-2">
          {NUTRITION_CHECKS.map((c) => (
            <CheckRow
              key={c.id}
              checked={food.checks.includes(c.id)}
              onToggle={() => updateFood((f) => ({ ...f, checks: toggleIn(f.checks, c.id) }))}
              title={c.label}
              subtitle={c.hint}
            />
          ))}
        </div>
      </Card>

      {/* Lifestyle */}
      <Card title="Lifestyle" icon={Bed} tone="lav">
        <div className="rounded-2xl bg-white p-3">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-bold text-ink">Schlaf letzte Nacht</p>
              <p className="text-[11px] text-ink-soft">
                Ziel {SLEEP_GOAL.min}–{SLEEP_GOAL.max} Std.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                aria-label="Weniger"
                onClick={() => updateFood((f) => ({ ...f, sleepHours: Math.max(0, (f.sleepHours ?? 7.5) - 0.5) }))}
                className="grid h-8 w-8 place-items-center rounded-full bg-lav-100 text-lav-600"
              >
                <Minus size={16} />
              </button>
              <span className="w-14 text-center text-lg font-extrabold text-ink">
                {food.sleepHours === null ? '–' : `${food.sleepHours.toString().replace('.', ',')} h`}
              </span>
              <button
                type="button"
                aria-label="Mehr"
                onClick={() => updateFood((f) => ({ ...f, sleepHours: Math.min(14, (f.sleepHours ?? 7) + 0.5) }))}
                className="grid h-8 w-8 place-items-center rounded-full bg-lav-100 text-lav-600"
              >
                <Plus size={16} />
              </button>
            </div>
          </div>
          {food.sleepHours !== null && (
            <p
              className={`mt-1.5 text-xs font-semibold ${
                food.sleepHours >= SLEEP_GOAL.min ? 'text-mint-500' : 'text-blush-500'
              }`}
            >
              {food.sleepHours >= SLEEP_GOAL.min
                ? 'Schönheitsschlaf erreicht 🌙'
                : 'Heute Abend etwas früher ins Bett – Haut regeneriert nachts.'}
            </p>
          )}
        </div>

        <div className="mt-2 rounded-2xl bg-white p-3">
          <div className="flex items-center justify-between gap-2">
            <div>
              <p className="text-sm font-bold text-ink">Kissenbezug gewechselt</p>
              <p className="text-[11px] text-ink-soft">
                {PILLOW_PER_WEEK.min}–{PILLOW_PER_WEEK.max}× pro Woche · diese Woche {pillowThisWeek}×
                {daysSincePillow !== null && ` · zuletzt vor ${daysSincePillow} Tag${daysSincePillow === 1 ? '' : 'en'}`}
              </p>
            </div>
            <Button
              variant={pillow.includes(today) ? 'mint' : 'lav'}
              className="shrink-0 px-3 py-2 text-xs"
              onClick={() => setPillow((p) => toggleIn(p, today))}
            >
              {pillow.includes(today) ? 'Heute ✓' : 'Heute'}
            </Button>
          </div>
          {(daysSincePillow === null || daysSincePillow >= 4) && (
            <p className="mt-1.5 text-xs font-semibold text-blush-500">Zeit für einen frischen Kissenbezug!</p>
          )}
        </div>

        <div className="mt-2">
          <CheckRow
            checked={food.handsOff}
            onToggle={() => updateFood((f) => ({ ...f, handsOff: !f.handsOff }))}
            title="Hände aus dem Gesicht & nicht gedrückt"
            subtitle={`Serie: ${handsStreak} Tag${handsStreak === 1 ? '' : 'e'} · abends ehrlich abhaken`}
            right={<Hand size={18} className="mt-0.5 shrink-0 text-lav-400" />}
          />
        </div>
      </Card>
    </div>
  )
}
