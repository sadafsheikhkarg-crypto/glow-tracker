import { UserRound } from 'lucide-react'
import { formatLong } from '../../lib/date'

function greeting(h: number) {
  if (h < 11) return 'Guten Morgen'
  if (h < 17) return 'Hallo'
  if (h < 22) return 'Guten Abend'
  return 'Gute Nacht'
}

export function Header({ now, title, onProfile }: { now: Date; title: string; onProfile: () => void }) {
  return (
    <header className="sticky top-0 z-30 -mx-4 mb-4 bg-milk/80 px-4 pb-3 pt-[max(env(safe-area-inset-top),0.75rem)] backdrop-blur-md">
      <div className="flex items-center justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-semibold capitalize text-blush-500">
            {greeting(now.getHours())} · {formatLong(now)}
          </p>
          <h1 className="truncate text-2xl font-extrabold tracking-tight text-ink">{title}</h1>
        </div>
        <button
          type="button"
          onClick={onProfile}
          aria-label="Mein Profil öffnen"
          className="grid h-11 w-11 shrink-0 place-items-center rounded-full border border-blush-200 bg-gradient-to-br from-blush-100 to-lav-100 text-blush-600 shadow-soft"
        >
          <UserRound size={20} />
        </button>
      </div>
    </header>
  )
}
