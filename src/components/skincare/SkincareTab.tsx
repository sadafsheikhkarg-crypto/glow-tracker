import { useMemo, useState } from 'react'
import { AlertTriangle, CalendarDays, Flame, Moon, ShieldAlert, Sun, Timer, Zap } from 'lucide-react'
import { Card } from '../ui/Card'
import { CheckRow } from '../ui/CheckRow'
import { Notice, ProgressBar, Toggle } from '../ui/Controls'
import { TimerPanel } from '../ui/TimerPanel'
import { PRODUCTS, SKIN_TIMER_PRESETS, eveningFor } from '../../data/skincare'
import type { RoutineStep } from '../../data/types'
import { EMPTY_SKIN_LOG, useDay, useSkinLog, useSkinSettings } from '../../hooks/useAppData'
import { useTimer } from '../../hooks/useCountdown'
import { WEEKDAYS, WEEKDAYS_SHORT, addDays, dateKey, startOfWeek, weekdayIndex } from '../../lib/date'
import { buildRoutine, isRedMaskWeek, isRetinolWeek, progress, skinStreak } from '../../lib/skincareLogic'
import { toggleIn } from '../../lib/util'

const FOCUS_DOT: Record<string, string> = {
  pores: 'bg-lav-300',
  bha: 'bg-blush-400',
  clay: 'bg-amber-300',
  aha: 'bg-rose-400',
  madeca: 'bg-mint-400',
}

export function SkincareTab({ now }: { now: Date }) {
  const [logs, setLogs] = useSkinLog()
  const [settings, setSettings] = useSkinSettings()
  const timer = useTimer()

  const todayIdx = weekdayIndex(now)
  const todayKey = dateKey(now)
  const [selected, setSelected] = useState(todayIdx)
  const weekStart = startOfWeek(now)
  const selDate = addDays(weekStart, selected)
  const selKey = dateKey(selDate)
  const isFuture = selKey > todayKey
  const isToday = selKey === todayKey

  const [log, updateLog] = useDay(logs, setLogs, selKey, EMPTY_SKIN_LOG)
  const routine = useMemo(() => buildRoutine(selDate, settings, logs), [selKey, settings, logs]) // eslint-disable-line react-hooks/exhaustive-deps
  const prog = progress(routine, log)
  const streak = useMemo(() => skinStreak(now, settings, logs), [todayKey, settings, logs]) // eslint-disable-line react-hooks/exhaustive-deps

  const redWeek = isRedMaskWeek(selDate, settings)
  const retWeek = isRetinolWeek(selDate, settings)

  const toggleStep = (id: string) => !isFuture && updateLog((d) => ({ ...d, checked: toggleIn(d.checked, id) }))

  const renderStep = (s: RoutineStep, i: number) => {
    const p = PRODUCTS[s.product]
    return (
      <CheckRow
        key={s.id}
        index={i + 1}
        checked={log.checked.includes(s.id)}
        onToggle={() => toggleStep(s.id)}
        disabled={isFuture}
        title={p.name}
        subtitle={s.note ?? p.role}
        right={
          s.timerMin ? (
            <button
              type="button"
              onClick={() => timer.start(s.timerMin! * 60, p.name.split(' ').slice(0, 2).join(' '))}
              className="flex shrink-0 items-center gap-1 rounded-full bg-lav-100 px-2.5 py-1 text-[11px] font-bold text-lav-600"
            >
              <Timer size={12} /> {s.timerMin} Min.
            </button>
          ) : undefined
        }
        extra={
          s.warn ? (
            <Notice icon={<AlertTriangle size={13} />}>{s.warn}</Notice>
          ) : undefined
        }
      />
    )
  }

  return (
    <div className="space-y-4">
      {/* Überblick */}
      <Card tone="blush">
        <div className="flex items-center justify-between gap-3">
          <div>
            <p className="text-xs font-semibold text-blush-500">
              {isToday ? 'Heute' : isFuture ? 'Vorschau' : 'Nachtragen'} · {WEEKDAYS[selected]}
            </p>
            <p className="text-lg font-extrabold leading-tight text-ink">{routine.pmLabel}</p>
          </div>
          <div className="flex shrink-0 items-center gap-1.5 rounded-2xl bg-white px-3 py-2">
            <Flame size={18} className="text-blush-500" />
            <div className="leading-none">
              <p className="text-lg font-extrabold text-ink">{streak}</p>
              <p className="text-[10px] font-semibold text-ink-faint">Tage Serie</p>
            </div>
          </div>
        </div>
        <ProgressBar
          className="mt-3"
          tone="mint"
          value={prog.amDone + prog.pmDone}
          max={routine.am.length + routine.pm.length}
        />
        <p className="mt-1.5 text-[11px] text-ink-soft">
          {prog.complete
            ? 'Alles erledigt – deine Haut sagt danke ✨'
            : `${prog.amDone + prog.pmDone} von ${routine.am.length + routine.pm.length} Schritten`}
        </p>
      </Card>

      {/* Wochentag-Umschalter */}
      <div className="grid grid-cols-7 gap-1.5" role="tablist" aria-label="Wochentag wählen">
        {WEEKDAYS_SHORT.map((d, i) => {
          const date = addDays(weekStart, i)
          const key = dateKey(date)
          const r = buildRoutine(date, settings, logs)
          const done = progress(r, logs[key]).complete
          const focus = eveningFor(i, isRedMaskWeek(date, settings), isRetinolWeek(date, settings)).focus
          const active = i === selected
          return (
            <button
              key={d}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setSelected(i)}
              className={`relative flex flex-col items-center rounded-2xl border py-2 transition-all ${
                active
                  ? 'border-blush-300 bg-blush-400 text-white shadow-soft'
                  : done
                    ? 'border-mint-200 bg-mint-50 text-mint-600'
                    : 'border-blush-100 bg-white text-ink-soft'
              }`}
            >
              <span className="text-xs font-bold">{d}</span>
              <span className="text-[10px] opacity-80">{date.getDate()}.</span>
              <span className={`mt-1 h-1.5 w-1.5 rounded-full ${active ? 'bg-white' : (FOCUS_DOT[focus] ?? 'bg-lav-300')}`} />
              {i === todayIdx && !active && (
                <span className="absolute -top-1 right-1 h-2 w-2 rounded-full bg-blush-400 ring-2 ring-milk" />
              )}
            </button>
          )
        })}
      </div>

      {routine.lockHint && (
        <Notice tone="amber" icon={<ShieldAlert size={15} />}>
          <strong className="block">Wirkstoff-Pause</strong>
          {routine.lockHint}
        </Notice>
      )}

      {/* Modus-Schalter */}
      <Card title="Wie geht’s deiner Haut?" icon={Zap} subtitle={isFuture ? 'Für zukünftige Tage nicht verfügbar' : undefined}>
        <Toggle
          checked={log.irritated}
          disabled={isFuture}
          onChange={(v) => updateLog((d) => ({ ...d, irritated: v }))}
          label="Haut spannt / gereizt"
          description="Blendet heute alle Säuren, Vitamin C und Retinol aus → Reinigung + Purito Gel Cream (+ LSF am Morgen)."
        />
        <div className="my-2 h-px bg-blush-100" />
        <Toggle
          checked={log.tired}
          disabled={isFuture || log.irritated}
          tone="lav"
          onChange={(v) => updateLog((d) => ({ ...d, tired: v }))}
          label="Müde-Abend (Notfallmodus)"
          description="60-Sekunden-Basis am Abend: mixsoon Foam → Purito Gel Cream. Deine Serie bleibt erhalten."
        />
      </Card>

      {/* Morgen */}
      <Card
        title="Morgens"
        subtitle="Täglich gleich"
        icon={Sun}
        action={
          <span className={`text-xs font-bold ${prog.amComplete ? 'text-mint-500' : 'text-ink-faint'}`}>
            {prog.amDone}/{routine.am.length}
          </span>
        }
      >
        <div className="space-y-2">{routine.am.map(renderStep)}</div>
      </Card>

      {/* Abend */}
      <Card
        title="Abends"
        subtitle={routine.pmLabel}
        icon={Moon}
        tone="lav"
        action={
          <span className={`text-xs font-bold ${prog.pmComplete ? 'text-mint-500' : 'text-ink-faint'}`}>
            {prog.pmDone}/{routine.pm.length}
          </span>
        }
      >
        <div className="space-y-2">{routine.pm.map(renderStep)}</div>
        {routine.mode === 'normal' && (selected === 4 || selected === 6) && (
          <p className="mt-2 text-[11px] text-ink-soft">
            Nach dem Abhaken der {selected === 4 ? 'roten Maske' : 'Retinol-Maske'} erscheint morgen automatisch die
            Wirkstoff-Pause.
          </p>
        )}
      </Card>

      <TimerPanel presets={SKIN_TIMER_PRESETS} title="Masken-Timer" />

      {/* 2-Wochen-Rhythmus */}
      <Card
        title="2-Wochen-Rhythmus"
        subtitle="Wechselt automatisch jede Woche – hier kannst du die laufende Woche umstellen."
        icon={CalendarDays}
      >
        <Toggle
          checked={redWeek}
          onChange={() => setSettings((s) => ({ ...s, redMaskParity: s.redMaskParity === 0 ? 1 : 0 }))}
          label="Rote-Maske-Woche"
          description="Freitag: The Ordinary AHA 30% + BHA 2% statt ma:nyo"
        />
        <div className="my-2 h-px bg-blush-100" />
        <Toggle
          checked={retWeek}
          tone="mint"
          onChange={() => setSettings((s) => ({ ...s, retinolParity: s.retinolParity === 0 ? 1 : 0 }))}
          label="Retinol-Maske-Woche"
          description="Sonntag: Centellian24 Madeca Derma Mask statt ma:nyo"
        />
        {redWeek && retWeek && (
          <div className="mt-2">
            <Notice icon={<AlertTriangle size={13} />}>
              Beide Wirkstoff-Abende liegen in derselben Woche. Für eine ruhige Barriere besser abwechseln.
            </Notice>
          </div>
        )}
        <div className="mt-3 flex flex-wrap gap-x-3 gap-y-1 text-[10px] font-semibold text-ink-soft">
          <span className="flex items-center gap-1"><i className="h-2 w-2 rounded-full bg-lav-300" />Poren</span>
          <span className="flex items-center gap-1"><i className="h-2 w-2 rounded-full bg-blush-400" />BHA</span>
          <span className="flex items-center gap-1"><i className="h-2 w-2 rounded-full bg-amber-300" />Heilerde</span>
          <span className="flex items-center gap-1"><i className="h-2 w-2 rounded-full bg-rose-400" />Rote Maske</span>
          <span className="flex items-center gap-1"><i className="h-2 w-2 rounded-full bg-mint-400" />Retinol-Maske</span>
        </div>
      </Card>
    </div>
  )
}
