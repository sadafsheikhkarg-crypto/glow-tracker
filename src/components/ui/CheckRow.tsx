import type { ReactNode } from 'react'
import { Check } from 'lucide-react'

interface CheckRowProps {
  checked: boolean
  onToggle: () => void
  title: ReactNode
  subtitle?: ReactNode
  /** Zusatzinhalt unter dem Text (z. B. Warnhinweis) */
  extra?: ReactNode
  /** Elemente rechts (z. B. Timer-Button) */
  right?: ReactNode
  disabled?: boolean
  index?: number
}

export function CheckRow({ checked, onToggle, title, subtitle, extra, right, disabled, index }: CheckRowProps) {
  return (
    <div
      className={`rounded-2xl border px-3 py-2.5 transition-colors ${
        checked ? 'border-mint-200 bg-mint-50' : 'border-blush-100 bg-white'
      } ${disabled ? 'opacity-75' : ''}`}
    >
      <div className="flex items-start gap-2">
      <button
        type="button"
        onClick={onToggle}
        disabled={disabled}
        aria-pressed={checked}
        className="flex min-w-0 flex-1 items-start gap-3 text-left"
      >
        <span
          className={`mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full border-2 transition-all ${
            checked ? 'scale-105 border-mint-400 bg-mint-400 text-white' : 'border-blush-300 bg-white text-blush-300'
          }`}
        >
          {checked ? (
            <Check size={14} strokeWidth={3.2} />
          ) : (
            index !== undefined && <span className="text-[10px] font-bold">{index}</span>
          )}
        </span>
        <span className="min-w-0 flex-1">
          <span className={`block text-sm font-semibold leading-snug ${checked ? 'text-mint-600' : 'text-ink'}`}>
            {title}
          </span>
          {subtitle && <span className="mt-0.5 block text-xs leading-snug text-ink-soft">{subtitle}</span>}
        </span>
      </button>
      {right}
      </div>
      {extra && <div className="mt-2 pl-9">{extra}</div>}
    </div>
  )
}
