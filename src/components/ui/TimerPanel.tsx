import { Pause, Play, Plus, Timer as TimerIcon, X } from 'lucide-react'
import { useTimer } from '../../hooks/useCountdown'
import { formatDuration } from '../../lib/date'

/** Timer-Karte mit Schnellstart-Buttons. */
export function TimerPanel({ presets, title = 'Timer' }: { presets: { label: string; sec: number }[]; title?: string }) {
  const t = useTimer()
  const pct = t.total > 0 ? ((t.total - t.remaining) / t.total) * 100 : 0
  return (
    <div className="rounded-3xl border border-lav-100 bg-lav-50/90 p-4 shadow-soft">
      <div className="mb-3 flex items-center gap-2">
        <span className="grid h-9 w-9 place-items-center rounded-2xl bg-white text-lav-600">
          <TimerIcon size={18} />
        </span>
        <h2 className="text-[15px] font-bold text-ink">{title}</h2>
      </div>
      {t.active && (
        <div className="mb-3 rounded-2xl bg-white p-3">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-semibold text-lav-600">{t.label}</p>
              <p className={`font-mono text-3xl font-bold tabular-nums ${t.done ? 'text-mint-500' : 'text-ink'}`}>
                {t.done ? 'Fertig ✨' : formatDuration(t.remaining)}
              </p>
            </div>
            <div className="flex gap-1.5">
              {!t.done && (
                <button
                  type="button"
                  onClick={t.running ? t.pause : t.resume}
                  className="grid h-10 w-10 place-items-center rounded-full bg-lav-100 text-lav-600"
                  aria-label={t.running ? 'Pausieren' : 'Fortsetzen'}
                >
                  {t.running ? <Pause size={18} /> : <Play size={18} />}
                </button>
              )}
              <button
                type="button"
                onClick={() => t.add(60)}
                className="grid h-10 w-10 place-items-center rounded-full bg-lav-100 text-lav-600"
                aria-label="1 Minute hinzufügen"
              >
                <Plus size={18} />
              </button>
              <button
                type="button"
                onClick={t.stop}
                className="grid h-10 w-10 place-items-center rounded-full bg-blush-100 text-blush-600"
                aria-label="Timer beenden"
              >
                <X size={18} />
              </button>
            </div>
          </div>
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-lav-100">
            <div className="h-full rounded-full bg-lav-400 transition-[width] duration-300" style={{ width: `${pct}%` }} />
          </div>
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        {presets.map((p) => (
          <button
            key={p.label}
            type="button"
            onClick={() => t.start(p.sec, p.label)}
            className="rounded-2xl border border-lav-200 bg-white px-3 py-2 text-xs font-bold text-lav-600 hover:bg-lav-100"
          >
            {p.label} · {Math.round(p.sec / 60) >= 1 && p.sec % 60 === 0 ? `${p.sec / 60} Min.` : `${p.sec} Sek.`}
          </button>
        ))}
      </div>
    </div>
  )
}

/** Schwebende Mini-Anzeige, solange ein Timer läuft (tab-übergreifend). */
export function FloatingTimer() {
  const t = useTimer()
  if (!t.active) return null
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-[84px] z-30 flex justify-center px-4">
      <div
        className={`pointer-events-auto flex items-center gap-3 rounded-full border px-4 py-2 shadow-float ${
          t.done ? 'border-mint-200 bg-mint-50' : 'border-lav-200 bg-white/95'
        }`}
      >
        <TimerIcon size={16} className={t.done ? 'text-mint-500' : 'text-lav-500'} />
        <span className="text-xs font-semibold text-ink-soft">{t.label}</span>
        <span className={`font-mono text-sm font-bold tabular-nums ${t.done ? 'text-mint-600' : 'text-ink'}`}>
          {t.done ? 'Fertig ✨' : formatDuration(t.remaining)}
        </span>
        {!t.done && (
          <button
            type="button"
            onClick={t.running ? t.pause : t.resume}
            className="text-lav-600"
            aria-label={t.running ? 'Pausieren' : 'Fortsetzen'}
          >
            {t.running ? <Pause size={16} /> : <Play size={16} />}
          </button>
        )}
        <button type="button" onClick={t.stop} className="text-blush-500" aria-label="Timer schließen">
          <X size={16} />
        </button>
      </div>
    </div>
  )
}
