import { addDays, dateKey, weekIndex, weekdayIndex } from './date'
import { LOCK_STEP_IDS, MINIMAL_PM, MORNING, eveningFor } from '../data/skincare'
import type { RoutineStep, SkinDayLog, SkincareSettings } from '../data/types'

const EMPTY: SkinDayLog = { checked: [], irritated: false, tired: false }

export interface BuiltRoutine {
  date: Date
  key: string
  weekday: number
  am: RoutineStep[]
  pm: RoutineStep[]
  pmLabel: string
  mode: 'normal' | 'irritated' | 'tired'
  redMaskWeek: boolean
  retinolWeek: boolean
  /** Hinweis nach roter Maske / Retinol-Maske am Vortag */
  lockHint: string | null
}

export function isRedMaskWeek(date: Date, s: SkincareSettings) {
  return weekIndex(date) % 2 === s.redMaskParity
}

export function isRetinolWeek(date: Date, s: SkincareSettings) {
  return weekIndex(date) % 2 === s.retinolParity
}

export function buildRoutine(date: Date, settings: SkincareSettings, logs: Record<string, SkinDayLog>): BuiltRoutine {
  const key = dateKey(date)
  const log = logs[key] ?? EMPTY
  const prev = logs[dateKey(addDays(date, -1))]
  const weekday = weekdayIndex(date)
  const redMaskWeek = isRedMaskWeek(date, settings)
  const retinolWeek = isRetinolWeek(date, settings)
  const evening = eveningFor(weekday, redMaskWeek, retinolWeek)

  const afterRedMask = !!prev?.checked.includes(LOCK_STEP_IDS.redMask)
  const afterRetinol = !!prev?.checked.includes(LOCK_STEP_IDS.retinol)
  const saturdayAfterMask = weekday === 5 && redMaskWeek

  let am: RoutineStep[] = MORNING.map((s) =>
    s.product === 'vitc' && (afterRedMask || afterRetinol || saturdayAfterMask)
      ? { ...s, warn: 'Nach der Maske gestern: Vitamin C weglassen, falls die Haut spannt.' }
      : s,
  )
  let pm = evening.steps
  let pmLabel = evening.label
  let mode: BuiltRoutine['mode'] = 'normal'

  if (log.irritated) {
    am = am.filter((s) => s.product === 'mixsoon' || s.product === 'purito' || s.product === 'spf')
    pm = MINIMAL_PM
    pmLabel = 'Minimal-Routine · Haut beruhigen'
    mode = 'irritated'
  } else if (log.tired) {
    pm = MINIMAL_PM
    pmLabel = '60-Sekunden-Basis'
    mode = 'tired'
  }

  let lockHint: string | null = null
  if (afterRedMask || afterRetinol) {
    lockHint = `Gestern war ${afterRedMask ? 'die rote Maske' : 'die Centellian24 Retinol-Maske'} dran: Heute bitte kein zusätzliches Peeling und Vitamin C weglassen, falls die Haut spannt.`
  }

  return { date, key, weekday, am, pm, pmLabel, mode, redMaskWeek, retinolWeek, lockHint }
}

export function progress(r: BuiltRoutine, log: SkinDayLog | undefined) {
  const checked = log?.checked ?? []
  const amDone = r.am.filter((s) => checked.includes(s.id)).length
  const pmDone = r.pm.filter((s) => checked.includes(s.id)).length
  return {
    amDone,
    pmDone,
    amComplete: amDone === r.am.length,
    pmComplete: pmDone === r.pm.length,
    complete: amDone === r.am.length && pmDone === r.pm.length,
  }
}

/** Serie vollständiger Tage (heute zählt, sobald komplett; sonst ab gestern). */
export function skinStreak(today: Date, settings: SkincareSettings, logs: Record<string, SkinDayLog>): number {
  let d = today
  if (!progress(buildRoutine(d, settings, logs), logs[dateKey(d)]).complete) d = addDays(d, -1)
  let count = 0
  for (let i = 0; i < 730; i++) {
    const log = logs[dateKey(d)]
    if (!log || !progress(buildRoutine(d, settings, logs), log).complete) break
    count++
    d = addDays(d, -1)
  }
  return count
}
