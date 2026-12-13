import { MoonStar } from 'lucide-react'
import { Card } from '../ui/Card'
import { Chip, ScalePicker } from '../ui/Controls'
import { EMPTY_CHECKIN, SCALES, TRIGGERS } from '../../data/journal'
import { useCheckins, useDay } from '../../hooks/useAppData'
import { toggleIn } from '../../lib/util'

export function CheckInCard({ today }: { today: string }) {
  const [checkins, setCheckins] = useCheckins()
  const [c, update] = useDay(checkins, setCheckins, today, EMPTY_CHECKIN)
  const filled = SCALES.filter((s) => c[s.key] !== null).length

  return (
    <Card
      title="Abend-Check-in"
      subtitle="1 = schwierig · 5 = super"
      icon={MoonStar}
      tone="lav"
      action={<span className="text-xs font-bold text-lav-600">{filled}/4</span>}
    >
      <div className="space-y-4">
        {SCALES.map((s) => (
          <div key={s.key}>
            <p className="mb-1.5 text-sm font-bold text-ink">{s.label}</p>
            <ScalePicker
              value={c[s.key]}
              low={s.low}
              high={s.high}
              onChange={(v) => update((d) => ({ ...d, [s.key]: v }))}
            />
          </div>
        ))}

        <div>
          <p className="mb-1.5 text-sm font-bold text-ink">Mögliche Trigger heute</p>
          <div className="flex flex-wrap gap-1.5">
            {TRIGGERS.map((t) => (
              <Chip
                key={t.id}
                tone="lav"
                active={c.triggers.includes(t.id)}
                onClick={() => update((d) => ({ ...d, triggers: toggleIn(d.triggers, t.id) }))}
              >
                {t.label}
              </Chip>
            ))}
          </div>
        </div>

        <div>
          <label htmlFor="checkin-note" className="mb-1.5 block text-sm font-bold text-ink">
            Notiz
          </label>
          <textarea
            id="checkin-note"
            rows={3}
            value={c.note}
            onChange={(e) => update((d) => ({ ...d, note: e.target.value }))}
            placeholder="Wie hat sich deine Haut heute angefühlt? Neues Produkt, Stress, Zyklus …"
            className="w-full resize-none rounded-2xl border border-lav-200 bg-white px-3 py-2.5 text-sm text-ink outline-none placeholder:text-ink-faint focus:border-lav-400"
          />
        </div>
      </div>
    </Card>
  )
}
