import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { chime } from '../lib/util'

interface TimerState {
  label: string
  total: number
  endAt: number | null
  left: number
  done: boolean
}

export interface Countdown {
  label: string
  total: number
  remaining: number
  running: boolean
  active: boolean
  done: boolean
  start: (seconds: number, label: string) => void
  pause: () => void
  resume: () => void
  stop: () => void
  add: (seconds: number) => void
}

/** Countdown auf Basis eines End-Zeitpunkts – läuft auch korrekt weiter, wenn der Tab kurz im Hintergrund war. */
export function useCountdown(): Countdown {
  const [s, setS] = useState<TimerState | null>(null)
  const [now, setNow] = useState(() => Date.now())

  useEffect(() => {
    if (!s?.endAt) return
    const id = window.setInterval(() => setNow(Date.now()), 250)
    return () => window.clearInterval(id)
  }, [s?.endAt])

  const remaining = s ? (s.endAt ? Math.min(s.total, Math.max(0, Math.ceil((s.endAt - now) / 1000))) : s.left) : 0

  useEffect(() => {
    if (s?.endAt && remaining === 0) {
      chime()
      setS({ ...s, endAt: null, left: 0, done: true })
    }
  }, [remaining, s])

  const start = useCallback((seconds: number, label: string) => {
    const t = Date.now()
    setNow(t)
    setS({ label, total: seconds, endAt: t + seconds * 1000, left: seconds, done: false })
  }, [])

  const pause = useCallback(() => {
    setS((p) => (p?.endAt ? { ...p, endAt: null, left: Math.max(0, Math.ceil((p.endAt - Date.now()) / 1000)) } : p))
  }, [])

  const resume = useCallback(() => {
    const t = Date.now()
    setNow(t)
    setS((p) => (p && !p.endAt && p.left > 0 ? { ...p, endAt: t + p.left * 1000 } : p))
  }, [])

  const stop = useCallback(() => setS(null), [])

  const add = useCallback((seconds: number) => {
    setS((p) => {
      if (!p) return p
      if (p.endAt) return { ...p, total: p.total + seconds, endAt: p.endAt + seconds * 1000 }
      return { ...p, total: p.total + seconds, left: p.left + seconds, done: false }
    })
  }, [])

  return {
    label: s?.label ?? '',
    total: s?.total ?? 0,
    remaining,
    running: !!s?.endAt,
    active: !!s,
    done: !!s?.done,
    start,
    pause,
    resume,
    stop,
    add,
  }
}

export const TimerContext = createContext<Countdown | null>(null)

export function useTimer(): Countdown {
  const ctx = useContext(TimerContext)
  if (!ctx) throw new Error('useTimer muss innerhalb von <TimerContext.Provider> verwendet werden')
  return ctx
}
