import { useMemo } from 'react'
import { AlertTriangle, BarChart3, Check, Droplets, Minus, Search } from 'lucide-react'
import { Card } from '../ui/Card'
import { Notice } from '../ui/Controls'
import { DRINKS, DRINK_ORDER, HYDRATION_GOAL_ML } from '../../data/glow'
import { TRIGGERS } from '../../data/journal'
import type { CheckIn, DrinkId } from '../../data/types'
import { useCheckins, useHydration, useSessions, useSkinLog, useSkinSettings } from '../../hooks/useAppData'
import { WEEKDAYS_SHORT, addDays, dateKey, lastNDays, parseKey, weekdayIndex } from '../../lib/date'
import { average } from '../../lib/util'
import { buildRoutine, progress } from '../../lib/skincareLogic'

function skinScore(c: CheckIn | undefined): number | null {
  if (!c) return null
  return average([c.oil, c.pores, c.feeling, c.pimple].filter((v): v is number => v !== null))
}

function Dot({ ok, partial }: { ok: boolean; partial?: boolean }) {
  if (ok)
    return (
      <span className="mx-auto grid h-6 w-6 place-items-center rounded-full bg-mint-400 text-white">
        <Check size={13} strokeWidth={3} />
      </span>
    )
  if (partial) return <span className="mx-auto block h-6 w-6 rounded-full border-2 border-mint-300 bg-mint-50" />
  return (
    <span className="mx-auto grid h-6 w-6 place-items-center rounded-full bg-blush-50 text-blush-200">
      <Minus size={12} />
    </span>
  )
}

export function WeeklyOverview({ now }: { now: Date }) {
  const [skinLogs] = useSkinLog()
  const [skinSettings] = useSkinSettings()
  const [hydration] = useHydration()
  const [sessions] = useSessions()
  const [checkins] = useCheckins()

  const today = dateKey(now)
  const days = lastNDays(7, now)

  const rows = days.map((k) => {
    const d = parseKey(k)
    const r = buildRoutine(d, skinSettings, skinLogs)
    const p = progress(r, skinLogs[k])
    const ml = (hydration[k]?.entries ?? []).reduce((a, e) => a + e.ml, 0)
    return {
      key: k,
      label: WEEKDAYS_SHORT[weekdayIndex(d)],
      am: p.amComplete,
      amPartial: p.amDone > 0,
      pm: p.pmComplete,
      pmPartial: p.pmDone > 0,
      train: !!sessions[k]?.finishedAt,
      ml,
      feeling: checkins[k]?.feeling ?? null,
    }
  })

  const maxMl = Math.max(HYDRATION_GOAL_ML, ...rows.map((r) => r.ml))
  const avgMl = Math.round(rows.reduce((a, r) => a + r.ml, 0) / 7)
  const routinesDone = rows.filter((r) => r.am).length + rows.filter((r) => r.pm).length

  const drinkTotals = useMemo(() => {
    const t: Partial<Record<DrinkId, number>> = {}
    days.forEach((k) => hydration[k]?.entries.forEach((e) => (t[e.drink] = (t[e.drink] ?? 0) + e.ml)))
    return t
  }, [hydration, today]) // eslint-disable-line react-hooks/exhaustive-deps
  const drinkSum = Object.values(drinkTotals).reduce((a, b) => a + (b ?? 0), 0)

  // Trigger-Auswertung: letzte 30 Tage
  const triggerStats = useMemo(() => {
    const window30 = lastNDays(30, now).filter((k) => checkins[k] && skinScore(checkins[k]) !== null)
    if (window30.length < 3) return { count: window30.length, items: [] as { id: string; label: string; days: number; diff: number; withAvg: number }[] }
    const items = TRIGGERS.map((t) => {
      const withT = window30.filter((k) => checkins[k].triggers.includes(t.id)).map((k) => skinScore(checkins[k])!)
      const withoutT = window30.filter((k) => !checkins[k].triggers.includes(t.id)).map((k) => skinScore(checkins[k])!)
      const a = average(withT)
      const b = average(withoutT)
      return { id: t.id, label: t.label, days: withT.length, withAvg: a ?? 0, diff: a !== null && b !== null ? a - b : 0 }
    })
      .filter((x) => x.days > 0)
      .sort((x, y) => x.diff - y.diff)
    return { count: window30.length, items }
  }, [checkins, today]) // eslint-disable-line react-hooks/exhaustive-deps

  // Mehrtägige Spannung / Rötung
  const irritationStreak = (() => {
    const isIrritated = (k: string) => (checkins[k]?.feeling ?? 5) <= 2 || !!skinLogs[k]?.irritated
    let d = isIrritated(today) ? now : addDays(now, -1)
    let n = 0
    for (let i = 0; i < 60; i++) {
      if (!isIrritated(dateKey(d))) break
      n++
      d = addDays(d, -1)
    }
    return n
  })()

  return (
    <>
      {irritationStreak >= 2 && (
        <Notice icon={<AlertTriangle size={15} />}>
          <strong className="block">Seit {irritationStreak} Tagen Spannung oder Rötung</strong>
          Gönn deiner Haut eine Pause: „Haut spannt“-Schalter im Skincare-Tab aktivieren (nur Reinigung + Purito), keine
          Säuren, keine Masken und kein Vitamin C, bis sie sich wieder ruhig anfühlt. Hält es länger an, brennt es oder
          wird es schlimmer, lass es dermatologisch anschauen.
        </Notice>
      )}

      <Card title="Wochenübersicht" subtitle="Letzte 7 Tage" icon={BarChart3}>
        <div className="grid grid-cols-[4.5rem_repeat(7,1fr)] items-center gap-y-2 text-center">
          <span />
          {rows.map((r) => (
            <span key={r.key} className={`text-[11px] font-bold ${r.key === today ? 'text-blush-600' : 'text-ink-faint'}`}>
              {r.label}
            </span>
          ))}
          <span className="text-left text-[11px] font-semibold text-ink-soft">Morgens</span>
          {rows.map((r) => (
            <Dot key={r.key} ok={r.am} partial={r.amPartial} />
          ))}
          <span className="text-left text-[11px] font-semibold text-ink-soft">Abends</span>
          {rows.map((r) => (
            <Dot key={r.key} ok={r.pm} partial={r.pmPartial} />
          ))}
          <span className="text-left text-[11px] font-semibold text-ink-soft">Training</span>
          {rows.map((r) => (
            <Dot key={r.key} ok={r.train} />
          ))}
          <span className="text-left text-[11px] font-semibold text-ink-soft">Hautgefühl</span>
          {rows.map((r) => (
            <span
              key={r.key}
              className={`mx-auto grid h-6 w-6 place-items-center rounded-full text-[11px] font-bold ${
                r.feeling === null
                  ? 'bg-blush-50 text-blush-200'
                  : r.feeling <= 2
                    ? 'bg-blush-200 text-blush-600'
                    : r.feeling === 3
                      ? 'bg-lav-100 text-lav-600'
                      : 'bg-mint-100 text-mint-600'
              }`}
            >
              {r.feeling ?? '·'}
            </span>
          ))}
        </div>
        <p className="mt-3 text-xs text-ink-soft">
          {routinesDone} von 14 Routinen komplett · {rows.filter((r) => r.train).length} Trainings
        </p>
      </Card>

      <Card title="Getränke-Verlauf" subtitle={`Ø ${avgMl} ml pro Tag · Ziel 2 L`} icon={Droplets} tone="lav">
        <div className="relative flex h-32 items-end gap-2">
          <div
            className="pointer-events-none absolute inset-x-0 border-t border-dashed border-lav-300"
            style={{ bottom: `${(HYDRATION_GOAL_ML / maxMl) * 100}%` }}
          />
          {rows.map((r) => (
            <div key={r.key} className="flex h-full flex-1 flex-col items-center justify-end gap-1">
              <span className="text-[9px] font-bold text-ink-faint">{r.ml ? (r.ml / 1000).toFixed(1).replace('.', ',') : ''}</span>
              <div
                className={`w-full rounded-t-lg ${r.ml >= HYDRATION_GOAL_ML ? 'bg-mint-300' : 'bg-lav-300'}`}
                style={{ height: `${(r.ml / maxMl) * 100}%`, minHeight: r.ml ? 4 : 0 }}
              />
            </div>
          ))}
        </div>
        <div className="mt-1 flex gap-2">
          {rows.map((r) => (
            <span key={r.key} className="flex-1 text-center text-[10px] font-bold text-ink-faint">
              {r.label}
            </span>
          ))}
        </div>
        {drinkSum > 0 && (
          <>
            <div className="mt-3 flex h-3 overflow-hidden rounded-full">
              {DRINK_ORDER.filter((id) => drinkTotals[id]).map((id) => (
                <div key={id} className={DRINKS[id].dot} style={{ width: `${((drinkTotals[id] ?? 0) / drinkSum) * 100}%` }} />
              ))}
            </div>
            <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1">
              {DRINK_ORDER.filter((id) => drinkTotals[id]).map((id) => (
                <span key={id} className="flex items-center gap-1 text-[11px] font-semibold text-ink-soft">
                  <i className={`h-2 w-2 rounded-full ${DRINKS[id].dot}`} />
                  {DRINKS[id].name} {Math.round(((drinkTotals[id] ?? 0) / drinkSum) * 100)}%
                </span>
              ))}
            </div>
          </>
        )}
      </Card>

      <Card title="Trigger-Auswertung" subtitle="Letzte 30 Tage · Ø Hautwert mit vs. ohne Trigger" icon={Search}>
        {triggerStats.count < 3 ? (
          <p className="text-sm text-ink-soft">
            Noch zu wenig Daten ({triggerStats.count}/3 Check-ins). Fülle ein paar Abende den Check-in aus und markiere
            mögliche Trigger – dann erscheinen hier erste Muster.
          </p>
        ) : triggerStats.items.length === 0 ? (
          <p className="text-sm text-ink-soft">Bisher keine Trigger markiert – super, oder einfach noch nicht notiert.</p>
        ) : (
          <ul className="space-y-2">
            {triggerStats.items.map((t) => {
              const bad = t.diff <= -0.4
              return (
                <li key={t.id} className="rounded-2xl bg-blush-50 px-3 py-2">
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-bold text-ink">{t.label}</span>
                    <span className={`text-xs font-bold ${bad ? 'text-blush-600' : t.diff >= 0.2 ? 'text-mint-600' : 'text-ink-soft'}`}>
                      {t.diff > 0 ? '+' : ''}
                      {t.diff.toFixed(1).replace('.', ',')}
                    </span>
                  </div>
                  <p className="text-[11px] text-ink-soft">
                    an {t.days} Tag{t.days === 1 ? '' : 'en'} · Ø Hautwert {t.withAvg.toFixed(1).replace('.', ',')}/5
                    {bad ? ' · scheint deiner Haut nicht gut zu tun' : ''}
                  </p>
                </li>
              )
            })}
          </ul>
        )}
        <p className="mt-2 text-[11px] text-ink-faint">
          Hinweise auf Zusammenhänge, keine Diagnose – Hautreaktionen zeigen sich oft erst 1–3 Tage später.
        </p>
      </Card>
    </>
  )
}
