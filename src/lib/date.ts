export type DateKey = string

export const WEEKDAYS = ['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag', 'Sonntag']
export const WEEKDAYS_SHORT = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So']

const pad = (n: number) => String(n).padStart(2, '0')

/** Lokales Datum als YYYY-MM-DD (lässt sich als String sortieren/vergleichen). */
export function dateKey(d: Date = new Date()): DateKey {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

export function parseKey(key: DateKey): Date {
  const [y, m, d] = key.split('-').map(Number)
  return new Date(y, m - 1, d)
}

export function addDays(d: Date, n: number): Date {
  const x = new Date(d.getFullYear(), d.getMonth(), d.getDate())
  x.setDate(x.getDate() + n)
  return x
}

/** Montag = 0 … Sonntag = 6 */
export function weekdayIndex(d: Date = new Date()): number {
  return (d.getDay() + 6) % 7
}

export function startOfWeek(d: Date): Date {
  return addDays(d, -weekdayIndex(d))
}

export function daysBetween(a: DateKey, b: DateKey): number {
  return Math.round((parseKey(b).getTime() - parseKey(a).getTime()) / 86_400_000)
}

const ANCHOR_MONDAY = new Date(2024, 0, 1) // ein Montag

/** Fortlaufende Wochennummer – Grundlage für den 2-Wochen-Rhythmus. */
export function weekIndex(d: Date): number {
  const days = Math.round((startOfWeek(d).getTime() - ANCHOR_MONDAY.getTime()) / 86_400_000)
  return Math.floor(days / 7)
}

/** Die letzten n Tage, älteste zuerst, inkl. `end`. */
export function lastNDays(n: number, end: Date = new Date()): DateKey[] {
  return Array.from({ length: n }, (_, i) => dateKey(addDays(end, i - n + 1)))
}

export function weekKeys(d: Date): DateKey[] {
  const start = startOfWeek(d)
  return Array.from({ length: 7 }, (_, i) => dateKey(addDays(start, i)))
}

export function formatShort(key: DateKey): string {
  const d = parseKey(key)
  return `${WEEKDAYS_SHORT[weekdayIndex(d)]}, ${pad(d.getDate())}.${pad(d.getMonth() + 1)}.`
}

export function formatLong(d: Date): string {
  return d.toLocaleDateString('de-DE', { weekday: 'long', day: 'numeric', month: 'long' })
}

export function formatDate(key: DateKey): string {
  const d = parseKey(key)
  return `${pad(d.getDate())}.${pad(d.getMonth() + 1)}.${d.getFullYear()}`
}

export function formatTime(iso: string): string {
  const d = new Date(iso)
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export function formatDuration(sec: number): string {
  const s = Math.max(0, Math.round(sec))
  return `${Math.floor(s / 60)}:${pad(s % 60)}`
}
