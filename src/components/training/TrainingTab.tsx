import { useState } from 'react'
import {
  Backpack,
  CalendarCheck,
  Check,
  ChevronDown,
  Droplet,
  Dumbbell,
  History,
  PartyPopper,
  RotateCcw,
  Settings2,
  Sparkles,
} from 'lucide-react'
import { Card } from '../ui/Card'
import { CheckRow } from '../ui/CheckRow'
import { Button, Chip, Notice, ProgressBar } from '../ui/Controls'
import { TimerPanel } from '../ui/TimerPanel'
import {
  EXERCISES,
  GYM_BAG,
  POST_WORKOUT_TIPS,
  SESSION_INFO,
  hasConsecutiveDays,
  type Exercise,
} from '../../data/training'
import type { SetEntry, WorkoutSession } from '../../data/types'
import {
  EMPTY_HYDRATION,
  EMPTY_SESSION,
  useDay,
  useHydration,
  useSessions,
  useTrainingSettings,
} from '../../hooks/useAppData'
import { useTimer } from '../../hooks/useCountdown'
import { WEEKDAYS, WEEKDAYS_SHORT, dateKey, formatShort, formatTime, weekKeys, weekdayIndex } from '../../lib/date'
import { toggleIn, uid } from '../../lib/util'

interface LastResult {
  date: string
  sets: SetEntry[]
  variant: number
}

function findLast(sessions: Record<string, WorkoutSession>, exId: string, before: string): LastResult | null {
  const dates = Object.keys(sessions)
    .filter((d) => d < before)
    .sort()
    .reverse()
  for (const d of dates) {
    const sets = sessions[d].sets[exId]
    if (sets?.some((s) => s.done)) return { date: d, sets, variant: sessions[d].variants[exId] ?? 0 }
  }
  return null
}

function ExerciseCard({
  ex,
  index,
  sets,
  variant,
  last,
  onChangeSet,
  onVariant,
}: {
  ex: Exercise
  index: number
  sets: SetEntry[]
  variant: number
  last: LastResult | null
  onChangeSet: (i: number, patch: Partial<SetEntry>) => void
  onVariant: (v: number) => void
}) {
  const [showCue, setShowCue] = useState(false)
  const doneCount = sets.filter((s) => s.done).length
  const complete = doneCount === ex.sets
  const unit = ex.type === 'time' ? 'Sek.' : 'Wdh.'

  return (
    <div
      className={`rounded-3xl border p-3.5 transition-colors ${
        complete ? 'border-mint-200 bg-mint-50' : 'border-blush-100 bg-white/90'
      } shadow-soft`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-[11px] font-bold text-blush-500">Übung {index + 1}</p>
          <p className="text-sm font-extrabold leading-snug text-ink">{ex.variants[variant] ?? ex.variants[0]}</p>
          <p className="text-[11px] text-ink-soft">
            {ex.sets} × {ex.target} · Pause {ex.restLabel}
          </p>
        </div>
        <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-bold ${complete ? 'bg-mint-100 text-mint-600' : 'bg-blush-50 text-ink-faint'}`}>
          {doneCount}/{ex.sets}
        </span>
      </div>

      {ex.variants.length > 1 && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {ex.variants.map((v, i) => (
            <Chip key={v} tone="lav" active={variant === i} onClick={() => onVariant(i)}>
              {v}
            </Chip>
          ))}
        </div>
      )}

      {last && (
        <p className="mt-2 flex items-center gap-1 rounded-xl bg-lav-50 px-2.5 py-1.5 text-[11px] text-lav-600">
          <History size={12} className="shrink-0" />
          <span>
            Letztes Mal ({formatShort(last.date)}
            {ex.variants.length > 1 ? `, ${ex.variants[last.variant]}` : ''}):{' '}
            <strong>
              {last.sets
                .filter((s) => s.done)
                .map((s) => `${s.kg ? `${s.kg} kg × ` : ''}${s.reps || '–'}`)
                .join(' · ')}
            </strong>
          </span>
        </p>
      )}

      <div className="mt-2 space-y-1.5">
        <div className="grid grid-cols-[2rem_1fr_1fr_2.5rem] gap-2 px-1 text-[10px] font-bold uppercase tracking-wide text-ink-faint">
          <span>Satz</span>
          <span>{ex.type === 'time' ? 'Zusatz kg' : 'kg'}</span>
          <span>{unit}</span>
          <span />
        </div>
        {sets.map((s, i) => (
          <div key={i} className="grid grid-cols-[2rem_1fr_1fr_2.5rem] items-center gap-2">
            <span className="text-center text-sm font-bold text-ink-soft">{i + 1}</span>
            <input
              inputMode="decimal"
              value={s.kg}
              placeholder={last?.sets[i]?.kg || '–'}
              onChange={(e) => onChangeSet(i, { kg: e.target.value.replace(/[^0-9.,]/g, '') })}
              className={`w-full rounded-xl border px-2 py-2 text-center text-sm font-bold outline-none focus:border-blush-300 ${
                s.done ? 'border-mint-200 bg-white text-mint-600' : 'border-blush-100 bg-white text-ink'
              }`}
              aria-label={`Satz ${i + 1} Gewicht`}
            />
            <input
              inputMode="numeric"
              value={s.reps}
              placeholder={last?.sets[i]?.reps || ex.target.split(' ')[0]}
              onChange={(e) => onChangeSet(i, { reps: e.target.value.replace(/[^0-9]/g, '') })}
              className={`w-full rounded-xl border px-2 py-2 text-center text-sm font-bold outline-none focus:border-blush-300 ${
                s.done ? 'border-mint-200 bg-white text-mint-600' : 'border-blush-100 bg-white text-ink'
              }`}
              aria-label={`Satz ${i + 1} ${unit}`}
            />
            <button
              type="button"
              onClick={() => onChangeSet(i, { done: !s.done })}
              aria-pressed={s.done}
              aria-label={`Satz ${i + 1} abhaken`}
              className={`grid h-10 w-10 place-items-center rounded-full border-2 transition ${
                s.done ? 'border-mint-400 bg-mint-400 text-white' : 'border-blush-300 bg-white text-blush-300'
              }`}
            >
              <Check size={18} strokeWidth={3} />
            </button>
          </div>
        ))}
      </div>

      <button
        type="button"
        onClick={() => setShowCue((v) => !v)}
        className="mt-2 flex items-center gap-1 text-[11px] font-bold text-lav-600"
      >
        <ChevronDown size={13} className={`transition ${showCue ? 'rotate-180' : ''}`} /> Technik-Tipp
      </button>
      {showCue && <p className="mt-1 text-xs leading-relaxed text-ink-soft">{ex.cues}</p>}
    </div>
  )
}

export function TrainingTab({ now }: { now: Date }) {
  const today = dateKey(now)
  const wd = weekdayIndex(now)
  const timer = useTimer()

  const [settings, setSettings] = useTrainingSettings()
  const [sessions, setSessions] = useSessions()
  const [session, updateSession] = useDay(sessions, setSessions, today, EMPTY_SESSION)
  const [hydration, setHydration] = useHydration()
  const [hydDay, updateHydDay] = useDay(hydration, setHydration, today, EMPTY_HYDRATION)
  const [editDays, setEditDays] = useState(false)
  const [forceShow, setForceShow] = useState(false)

  const days = [...settings.days].sort((a, b) => a - b)
  const isTrainingDay = days.includes(wd)
  const hasProgress = Object.keys(session.sets).length > 0 || !!session.finishedAt
  const showWorkout = isTrainingDay || forceShow || hasProgress
  const nextDay = days.find((d) => d > wd) ?? days[0]

  const week = weekKeys(now)
  const doneThisWeek = week.filter((k) => sessions[k]?.finishedAt).length
  const consecutive = hasConsecutiveDays(days)

  const lastFor = (exId: string) => findLast(sessions, exId, today)

  const setsFor = (ex: Exercise): SetEntry[] => {
    const existing = session.sets[ex.id]
    if (existing) return existing
    const last = lastFor(ex.id)
    return Array.from({ length: ex.sets }, (_, i) => ({
      kg: last?.sets[i]?.kg ?? '',
      reps: last?.sets[i]?.reps ?? '',
      done: false,
    }))
  }

  const changeSet = (ex: Exercise, i: number, patch: Partial<SetEntry>) => {
    const current = setsFor(ex)
    const next = current.map((s, idx) => (idx === i ? { ...s, ...patch } : s))
    updateSession((s) => ({
      ...s,
      startedAt: s.startedAt ?? new Date().toISOString(),
      sets: { ...s.sets, [ex.id]: next },
    }))
    if (patch.done === true) {
      const isLastSet = next.every((x) => x.done)
      timer.start(ex.rest, isLastSet ? 'Pause · nächste Übung' : `Satzpause · ${ex.variants[session.variants[ex.id] ?? 0]}`)
    }
  }

  const totalSets = EXERCISES.reduce((a, e) => a + e.sets, 0)
  const doneSets = EXERCISES.reduce((a, e) => a + setsFor(e).filter((s) => s.done).length, 0)

  const gymAnchorDone = hydDay.entries.some((e) => e.anchor === 'gym')
  const addGymWater = () =>
    !gymAnchorDone &&
    updateHydDay((h) => ({
      entries: [...h.entries, { id: uid(), ml: 500, drink: 'water', at: new Date().toISOString(), anchor: 'gym' }],
    }))

  const toggleDay = (d: number) =>
    setSettings((s) => ({ ...s, days: toggleIn(s.days, d).sort((a, b) => a - b) }))

  return (
    <div className="space-y-4">
      {/* Überblick */}
      <Card tone="blush">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-xs font-semibold text-blush-500">
              {isTrainingDay ? 'Heute ist Trainingstag' : `Ruhetag · nächstes Training ${WEEKDAYS[nextDay] ?? ''}`}
            </p>
            <p className="text-lg font-extrabold leading-tight text-ink">Ganzkörper · Body Recomposition</p>
            <p className="mt-0.5 text-xs text-ink-soft">
              {SESSION_INFO.duration} · Zielintensität {SESSION_INFO.intensity}
            </p>
          </div>
          <div className="shrink-0 rounded-2xl bg-white px-3 py-2 text-center">
            <p className="text-lg font-extrabold leading-none text-ink">
              {doneThisWeek}/{days.length || 3}
            </p>
            <p className="text-[10px] font-semibold text-ink-faint">diese Woche</p>
          </div>
        </div>
        <div className="mt-3 grid grid-cols-7 gap-1">
          {WEEKDAYS_SHORT.map((d, i) => {
            const planned = days.includes(i)
            const done = !!sessions[week[i]]?.finishedAt
            return (
              <div
                key={d}
                className={`rounded-xl py-1.5 text-center text-[11px] font-bold ${
                  done
                    ? 'bg-mint-400 text-white'
                    : planned
                      ? 'bg-blush-200 text-blush-600'
                      : 'bg-white text-ink-faint'
                } ${i === wd ? 'ring-2 ring-blush-400' : ''}`}
              >
                {d}
              </div>
            )
          })}
        </div>
        <p className="mt-2 text-[11px] leading-snug text-ink-soft">{SESSION_INFO.intensityHint}</p>
        <button
          type="button"
          onClick={() => setEditDays((v) => !v)}
          className="mt-2 flex items-center gap-1 text-xs font-bold text-blush-600"
        >
          <Settings2 size={14} /> Trainingstage {editDays ? 'fertig' : 'ändern'}
        </button>
        {editDays && (
          <div className="mt-2 space-y-2">
            <div className="flex flex-wrap gap-1.5">
              {WEEKDAYS_SHORT.map((d, i) => (
                <Chip key={d} active={settings.days.includes(i)} onClick={() => toggleDay(i)}>
                  {d}
                </Chip>
              ))}
            </div>
            {settings.days.length !== 3 && (
              <Notice>Empfohlen sind genau 3 Trainingstage pro Woche (aktuell {settings.days.length}).</Notice>
            )}
            {consecutive && (
              <Notice>Zwei Trainingstage liegen direkt hintereinander – für die Regeneration besser 1 Tag Pause dazwischen.</Notice>
            )}
          </div>
        )}
      </Card>

      {/* Gym-Tasche */}
      <Card
        title="Gym-Tasche"
        icon={Backpack}
        tone="lav"
        action={
          <span className="text-xs font-bold text-lav-600">
            {session.bag.length}/{GYM_BAG.length}
          </span>
        }
      >
        <div className="grid grid-cols-1 gap-2">
          {GYM_BAG.map((item) => (
            <CheckRow
              key={item.id}
              checked={session.bag.includes(item.id)}
              onToggle={() => updateSession((s) => ({ ...s, bag: toggleIn(s.bag, item.id) }))}
              title={item.label}
            />
          ))}
        </div>
      </Card>

      {!showWorkout ? (
        <Card title="Heute ist Erholung angesagt" icon={CalendarCheck} tone="mint">
          <p className="text-sm text-ink-soft">
            Muskeln wachsen in der Pause. Ein Spaziergang, Dehnen und genug Eiweiß sind heute perfekt.
          </p>
          <Button variant="mint" className="mt-3 w-full" onClick={() => setForceShow(true)}>
            <Dumbbell size={16} /> Trotzdem heute trainieren
          </Button>
        </Card>
      ) : (
        <>
          <Card
            title="Trainingsplan"
            icon={Dumbbell}
            subtitle={session.startedAt ? `Gestartet um ${formatTime(session.startedAt)}` : 'Werte vom letzten Mal sind vorausgefüllt'}
            action={<span className="text-xs font-bold text-blush-600">{doneSets}/{totalSets} Sätze</span>}
          >
            <ProgressBar value={doneSets} max={totalSets} tone="mint" />
            <button
              type="button"
              onClick={addGymWater}
              disabled={gymAnchorDone}
              className={`mt-3 flex w-full items-center justify-center gap-1.5 rounded-2xl border px-3 py-2 text-xs font-bold ${
                gymAnchorDone ? 'border-mint-200 bg-mint-50 text-mint-600' : 'border-blush-200 bg-white text-blush-600'
              }`}
            >
              <Droplet size={14} /> {gymAnchorDone ? '500 ml rund ums Training getrunken ✓' : '+500 ml Trinkflasche ins Tagesziel'}
            </button>
          </Card>

          <TimerPanel
            title="Satz-Pausen-Timer"
            presets={[
              { label: 'Pause', sec: 60 },
              { label: 'Pause', sec: 90 },
            ].map((p) => ({ label: `${p.label} ${p.sec}s`, sec: p.sec }))}
          />

          <div className="space-y-3">
            {EXERCISES.map((ex, i) => (
              <ExerciseCard
                key={ex.id}
                ex={ex}
                index={i}
                sets={setsFor(ex)}
                variant={session.variants[ex.id] ?? lastFor(ex.id)?.variant ?? 0}
                last={lastFor(ex.id)}
                onChangeSet={(idx, patch) => changeSet(ex, idx, patch)}
                onVariant={(v) => updateSession((s) => ({ ...s, variants: { ...s.variants, [ex.id]: v } }))}
              />
            ))}
          </div>

          {session.finishedAt ? (
            <>
              <Card title="Training geschafft!" icon={PartyPopper} tone="mint" subtitle={`Abgeschlossen um ${formatTime(session.finishedAt)}`}>
                <Button
                  variant="ghost"
                  className="w-full"
                  onClick={() => updateSession((s) => ({ ...s, finishedAt: undefined }))}
                >
                  <RotateCcw size={15} /> Wieder öffnen
                </Button>
              </Card>
              <Card title="Post-Workout-Skincare" icon={Sparkles} tone="lav">
                <ol className="space-y-2">
                  {POST_WORKOUT_TIPS.map((tip, i) => (
                    <li key={tip} className="flex gap-2 text-sm text-ink">
                      <span className="grid h-5 w-5 shrink-0 place-items-center rounded-full bg-white text-[11px] font-bold text-lav-600">
                        {i + 1}
                      </span>
                      <span className="leading-snug">{tip}</span>
                    </li>
                  ))}
                </ol>
              </Card>
            </>
          ) : (
            <Button
              className="w-full py-3.5"
              onClick={() => {
                timer.stop()
                updateSession((s) => ({
                  ...s,
                  startedAt: s.startedAt ?? new Date().toISOString(),
                  finishedAt: new Date().toISOString(),
                }))
              }}
            >
              <Check size={18} /> Training abschließen
              {doneSets < totalSets && <span className="font-semibold opacity-80">({doneSets}/{totalSets})</span>}
            </Button>
          )}
        </>
      )}
    </div>
  )
}
