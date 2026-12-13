import { useState } from 'react'
import { Flame, Heart, Info, Pencil, Plus, Scale, Sparkles, Trash2 } from 'lucide-react'
import { Card } from '../ui/Card'
import { Button, Notice, ProgressBar, Toggle } from '../ui/Controls'
import { MIN_TARGET_KCAL, bmi, defaultTargetKcal, estimatedTdee, isProfileComplete } from '../../data/profile'
import { useEnergy, useEnergySettings, useProfile, useWeights } from '../../hooks/useAppData'
import { ProfileForm } from './ProfileForm'
import { dateKey, formatShort, lastNDays } from '../../lib/date'
import { average, clamp, uid } from '../../lib/util'

function WeightChart({ points, goal }: { points: { date: string; kg: number }[]; goal: number | null }) {
  if (points.length < 2) return null
  const w = 300
  const h = 90
  const kgs = points.map((p) => p.kg).concat(goal ?? [])
  const min = Math.min(...kgs) - 0.5
  const max = Math.max(...kgs) + 0.5
  const x = (i: number) => 8 + (i / (points.length - 1)) * (w - 16)
  const y = (kg: number) => 8 + ((max - kg) / (max - min)) * (h - 16)
  const path = points.map((p, i) => `${i === 0 ? 'M' : 'L'}${x(i).toFixed(1)},${y(p.kg).toFixed(1)}`).join(' ')
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="mt-3 h-24 w-full" role="img" aria-label="Gewichtsverlauf">
      {goal !== null && (
        <line x1="0" x2={w} y1={y(goal)} y2={y(goal)} stroke="#c7b8f4" strokeDasharray="4 4" />
      )}
      <path d={path} fill="none" stroke="#ef8aa6" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
      {points.map((p, i) => (
        <circle key={p.date} cx={x(i)} cy={y(p.kg)} r="3" fill="#fff" stroke="#d9638a" strokeWidth="1.5" />
      ))}
    </svg>
  )
}

export function ProfileSheet({ now }: { now: Date }) {
  const today = dateKey(now)
  const [profile, setProfile] = useProfile()
  const [editing, setEditing] = useState(false)
  const [weights, setWeights] = useWeights()
  const [energy, setEnergy] = useEnergy()
  const [energySettings, setEnergySettings] = useEnergySettings()
  const [weightInput, setWeightInput] = useState('')
  const [kcalLabel, setKcalLabel] = useState('')
  const [kcalValue, setKcalValue] = useState('')

  const sorted = [...weights].sort((a, b) => a.date.localeCompare(b.date))
  const start = profile.startWeightKg
  const goal = profile.goalWeightKg
  const current = sorted.at(-1)?.kg ?? start
  const height = profile.heightCm
  const age = profile.age
  const fmt = (n: number, d = 1) => n.toFixed(d).replace('.', ',')
  const hasGoal = start !== null && goal !== null && current !== null && start !== goal
  const tdee = current !== null && height !== null && age !== null ? estimatedTdee(current, height, age) : null
  const goalBmi = goal !== null && height !== null ? bmi(goal, height) : null

  const saveWeight = () => {
    const kg = Number(weightInput.replace(',', '.'))
    if (!Number.isFinite(kg) || kg < 30 || kg > 120) return
    setWeights((prev) => [...prev.filter((w) => w.date !== today), { date: today, kg: Math.round(kg * 10) / 10 }])
    setWeightInput('')
  }

  const todayEnergy = energy[today] ?? []
  const eaten = todayEnergy.reduce((a, e) => a + e.kcal, 0)
  const remaining = energySettings.targetKcal - eaten
  const weekAvg = average(
    lastNDays(7, now)
      .map((k) => energy[k])
      .filter((d): d is NonNullable<typeof d> => !!d && d.length > 0)
      .map((d) => d.reduce((a, e) => a + e.kcal, 0)),
  )

  const addKcal = () => {
    const kcal = Math.round(Number(kcalValue))
    if (!Number.isFinite(kcal) || kcal <= 0 || kcal > 3000) return
    setEnergy((prev) => ({
      ...prev,
      [today]: [...(prev[today] ?? []), { id: uid(), label: kcalLabel.trim() || 'Mahlzeit', kcal }],
    }))
    setKcalLabel('')
    setKcalValue('')
  }

  if (editing || !isProfileComplete(profile)) {
    return (
      <div className="space-y-4">
        {!editing && (
          <div className="rounded-3xl border border-blush-100 bg-blush-50 p-4">
            <p className="text-base font-extrabold text-ink">Willkommen ✨</p>
            <p className="mt-1 text-sm text-ink-soft">
              Trag kurz deine Eckdaten ein – sie bleiben nur auf diesem Gerät.
            </p>
          </div>
        )}
        <ProfileForm
          profile={profile}
          onSave={(p) => {
            setProfile(p)
            setEditing(false)
          }}
          onCancel={editing ? () => setEditing(false) : undefined}
        />
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <Card
        title={profile.name ? `Über ${profile.name}` : 'Über mich'}
        icon={Heart}
        tone="blush"
        action={
          <button
            type="button"
            onClick={() => setEditing(true)}
            className="flex items-center gap-1 rounded-full bg-white px-2.5 py-1 text-[11px] font-bold text-blush-600"
          >
            <Pencil size={12} /> Bearbeiten
          </button>
        }
      >
        <div className="grid grid-cols-3 gap-2 text-center">
          {[
            ['Alter', age !== null ? `${age} J.` : '–'],
            ['Größe', height !== null ? `${fmt(height / 100, 2)} m` : '–'],
            ['Aktuell', current !== null ? `${fmt(current)} kg` : '–'],
          ].map(([l, v]) => (
            <div key={l} className="rounded-2xl bg-white px-2 py-2.5">
              <p className="text-[11px] font-semibold text-ink-faint">{l}</p>
              <p className="text-base font-extrabold text-ink">{v}</p>
            </div>
          ))}
        </div>
        {profile.focus.length > 0 && (
          <>
            <p className="mt-3 text-xs font-bold text-blush-600">Fokus</p>
            <ul className="mt-1 space-y-1 text-sm text-ink">
              {profile.focus.map((f) => (
                <li key={f}>• {f}</li>
              ))}
            </ul>
          </>
        )}
      </Card>

      <Card title="Hautprofil" subtitle={profile.skinType || 'Hauttyp noch nicht eingetragen'} icon={Sparkles} tone="lav">
        {profile.skinConcerns.length > 0 && (
          <>
            <p className="text-xs font-bold text-lav-600">Themen</p>
            <ul className="mt-1 space-y-1 text-sm text-ink">
              {profile.skinConcerns.map((c) => (
                <li key={c}>• {c}</li>
              ))}
            </ul>
          </>
        )}
        {profile.skinGoals.length > 0 && (
          <>
            <p className="mt-3 text-xs font-bold text-lav-600">Ziele</p>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {profile.skinGoals.map((g) => (
                <span key={g} className="rounded-full bg-white px-2.5 py-1 text-xs font-semibold text-lav-600">
                  {g}
                </span>
              ))}
            </div>
          </>
        )}
        {profile.skinConcerns.length === 0 && profile.skinGoals.length === 0 && (
          <button type="button" onClick={() => setEditing(true)} className="text-xs font-bold text-lav-600 underline">
            Hautthemen und Ziele eintragen
          </button>
        )}
      </Card>

      <Card
        title="Gewicht"
        subtitle={[
          start !== null ? `Start ${fmt(start)} kg` : null,
          goal !== null ? `Wunsch ${fmt(goal)} kg` : null,
        ]
          .filter(Boolean)
          .join(' · ')}
        icon={Scale}
      >
        {hasGoal && current !== null && (
          <>
            <div className="flex items-end justify-between text-sm">
              <span className="font-semibold text-ink">
                {Math.abs(start - current) >= 0.1 ? `${fmt(Math.abs(start - current))} kg verändert` : 'Los geht’s'}
              </span>
              <span className="text-ink-soft">
                {Math.abs(current - goal) < 0.1 ? 'Wunschgewicht erreicht' : `noch ${fmt(Math.abs(current - goal))} kg`}
              </span>
            </div>
            <ProgressBar
              className="mt-2"
              value={clamp((start - current) / (start - goal), 0, 1)}
              max={1}
              tone="lav"
            />
          </>
        )}
        <WeightChart points={sorted.slice(-12)} goal={goal} />
        <div className="mt-3 flex gap-2">
          <input
            inputMode="decimal"
            placeholder="Heutiges Gewicht (kg)"
            value={weightInput}
            onChange={(e) => setWeightInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && saveWeight()}
            className="min-w-0 flex-1 rounded-2xl border border-blush-100 bg-white px-3 py-2.5 text-sm outline-none focus:border-blush-300"
          />
          <Button onClick={saveWeight}>Speichern</Button>
        </div>
        {sorted.length > 0 && (
          <ul className="mt-3 space-y-1">
            {sorted
              .slice(-5)
              .reverse()
              .map((w) => (
                <li key={w.date} className="flex items-center justify-between rounded-xl bg-blush-50 px-3 py-1.5 text-xs">
                  <span className="text-ink-soft">{formatShort(w.date)}</span>
                  <span className="font-bold text-ink">{fmt(w.kg)} kg</span>
                  <button
                    type="button"
                    aria-label="Eintrag löschen"
                    className="text-blush-400"
                    onClick={() => setWeights((prev) => prev.filter((x) => x.date !== w.date))}
                  >
                    <Trash2 size={14} />
                  </button>
                </li>
              ))}
          </ul>
        )}
        {current !== null && height !== null && (
          <div className="mt-3">
            <Notice tone="lav" icon={<Info size={14} />}>
              Aktueller BMI {fmt(bmi(current, height))}.
              {goalBmi !== null && goalBmi < 18.5 && (
                <>
                  {' '}
                  Mit dem Wunschgewicht läge der BMI bei {fmt(goalBmi)} – also unter 18,5. Ein weiteres Abnehmen am
                  besten ärztlich oder mit einer Ernährungsfachkraft begleiten lassen.
                </>
              )}{' '}
              Bei Body Recomposition baust du Muskeln auf – die Waage ist nur ein Marker von vielen: Kraftwerte,
              Taillenumfang und Energie zählen genauso.
            </Notice>
          </div>
        )}
      </Card>

      <Card
        title="Energie-Tracker"
        subtitle="Optional – sanftes Defizit statt Crash-Diät"
        icon={Flame}
        tone="blush"
      >
        <Toggle
          checked={energySettings.enabled}
          onChange={(enabled) => setEnergySettings((s) => ({ ...s, enabled }))}
          label="Kalorien heute mitzählen"
          description={
            tdee !== null
              ? `Geschätzter Tagesbedarf bei 3× Training: ca. ${tdee} kcal`
              : 'Für eine Schätzung Alter, Größe und Gewicht im Profil eintragen'
          }
        />
        {energySettings.enabled && (
          <div className="mt-3 space-y-3">
            <div className="flex items-center justify-between gap-2 rounded-2xl bg-white px-3 py-2">
              <span className="text-xs font-semibold text-ink-soft">Tagesziel (kcal)</span>
              <div className="flex items-center gap-2">
                <input
                  type="number"
                  inputMode="numeric"
                  value={energySettings.targetKcal}
                  min={MIN_TARGET_KCAL}
                  onChange={(e) =>
                    setEnergySettings((s) => ({ ...s, targetKcal: Number(e.target.value) || s.targetKcal }))
                  }
                  onBlur={() =>
                    setEnergySettings((s) => ({ ...s, targetKcal: clamp(s.targetKcal, MIN_TARGET_KCAL, 3500) }))
                  }
                  className="w-20 rounded-xl border border-blush-100 px-2 py-1 text-right text-sm font-bold outline-none"
                />
                <button
                  type="button"
                  className="text-[11px] font-bold text-blush-500 underline"
                  onClick={() =>
                    current !== null &&
                    height !== null &&
                    age !== null &&
                    setEnergySettings((s) => ({ ...s, targetKcal: defaultTargetKcal(current, height, age) }))
                  }
                >
                  Vorschlag
                </button>
              </div>
            </div>
            <div>
              <div className="flex justify-between text-sm">
                <span className="font-bold text-ink">{eaten} kcal</span>
                <span className={remaining >= 0 ? 'text-ink-soft' : 'font-semibold text-blush-600'}>
                  {remaining >= 0 ? `noch ${remaining} kcal` : `${-remaining} kcal über dem Ziel`}
                </span>
              </div>
              <ProgressBar className="mt-1.5" value={eaten} max={energySettings.targetKcal} />
              {weekAvg !== null && (
                <p className="mt-1.5 text-[11px] text-ink-faint">Ø letzte 7 Tage: {Math.round(weekAvg)} kcal</p>
              )}
            </div>
            <div className="flex gap-2">
              <input
                placeholder="Was?"
                value={kcalLabel}
                onChange={(e) => setKcalLabel(e.target.value)}
                className="min-w-0 flex-1 rounded-2xl border border-blush-100 bg-white px-3 py-2 text-sm outline-none"
              />
              <input
                type="number"
                inputMode="numeric"
                placeholder="kcal"
                value={kcalValue}
                onChange={(e) => setKcalValue(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && addKcal()}
                className="w-20 rounded-2xl border border-blush-100 bg-white px-3 py-2 text-sm outline-none"
              />
              <button
                type="button"
                onClick={addKcal}
                aria-label="Hinzufügen"
                className="grid w-10 place-items-center rounded-2xl bg-blush-400 text-white"
              >
                <Plus size={18} />
              </button>
            </div>
            {todayEnergy.length > 0 && (
              <ul className="space-y-1">
                {todayEnergy.map((e) => (
                  <li key={e.id} className="flex items-center justify-between rounded-xl bg-white px-3 py-1.5 text-xs">
                    <span className="text-ink">{e.label}</span>
                    <span className="flex items-center gap-2">
                      <span className="font-bold">{e.kcal} kcal</span>
                      <button
                        type="button"
                        aria-label="Löschen"
                        className="text-blush-400"
                        onClick={() =>
                          setEnergy((prev) => ({ ...prev, [today]: (prev[today] ?? []).filter((x) => x.id !== e.id) }))
                        }
                      >
                        <Trash2 size={14} />
                      </button>
                    </span>
                  </li>
                ))}
              </ul>
            )}
            <p className="text-[11px] leading-relaxed text-ink-faint">
              Das Ziel bleibt bewusst über {MIN_TARGET_KCAL} kcal: Für Muskelaufbau, Hautbarriere und Energie braucht
              dein Körper genug Eiweiß und Energie. Lieber langsam (max. ca. 250 kcal unter Bedarf) als zu streng.
            </p>
          </div>
        )}
      </Card>
    </div>
  )
}
