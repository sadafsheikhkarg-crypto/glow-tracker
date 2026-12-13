import type { ReactNode } from 'react'

export function Toggle({
  checked,
  onChange,
  label,
  description,
  disabled,
  tone = 'blush',
}: {
  checked: boolean
  onChange: (v: boolean) => void
  label: ReactNode
  description?: ReactNode
  disabled?: boolean
  tone?: 'blush' | 'lav' | 'mint'
}) {
  const on = { blush: 'bg-blush-400', lav: 'bg-lav-400', mint: 'bg-mint-400' }[tone]
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className="flex w-full items-center justify-between gap-3 rounded-2xl px-1 py-1.5 text-left disabled:opacity-60"
    >
      <span className="min-w-0">
        <span className="block text-sm font-semibold text-ink">{label}</span>
        {description && <span className="mt-0.5 block text-xs leading-snug text-ink-soft">{description}</span>}
      </span>
      <span
        className={`relative h-7 w-12 shrink-0 rounded-full transition-colors ${checked ? on : 'bg-blush-100'}`}
      >
        <span
          className={`absolute top-1 h-5 w-5 rounded-full bg-white shadow transition-all ${checked ? 'left-6' : 'left-1'}`}
        />
      </span>
    </button>
  )
}

export function Chip({
  active,
  onClick,
  children,
  className = '',
  tone = 'blush',
  disabled,
}: {
  active?: boolean
  onClick?: () => void
  children: ReactNode
  className?: string
  tone?: 'blush' | 'lav' | 'mint'
  disabled?: boolean
}) {
  const activeCls = {
    blush: 'border-blush-300 bg-blush-200 text-blush-600',
    lav: 'border-lav-300 bg-lav-200 text-lav-600',
    mint: 'border-mint-300 bg-mint-100 text-mint-600',
  }[tone]
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-pressed={active}
      className={`rounded-full border px-3 py-1.5 text-xs font-semibold transition-colors disabled:opacity-50 ${
        active ? activeCls : 'border-blush-100 bg-white text-ink-soft hover:bg-blush-50'
      } ${className}`}
    >
      {children}
    </button>
  )
}

export function ProgressBar({
  value,
  max,
  tone = 'blush',
  className = '',
}: {
  value: number
  max: number
  tone?: 'blush' | 'lav' | 'mint'
  className?: string
}) {
  const pct = max > 0 ? Math.min(100, (value / max) * 100) : 0
  const bar = {
    blush: 'from-blush-300 to-blush-400',
    lav: 'from-lav-300 to-lav-400',
    mint: 'from-mint-300 to-mint-400',
  }[tone]
  return (
    <div className={`h-2.5 w-full overflow-hidden rounded-full bg-blush-100/70 ${className}`}>
      <div
        className={`h-full rounded-full bg-gradient-to-r ${bar} transition-[width] duration-500`}
        style={{ width: `${pct}%` }}
      />
    </div>
  )
}

export function Button({
  children,
  onClick,
  variant = 'primary',
  className = '',
  disabled,
  type = 'button',
}: {
  children: ReactNode
  onClick?: () => void
  variant?: 'primary' | 'soft' | 'ghost' | 'lav' | 'mint' | 'danger'
  className?: string
  disabled?: boolean
  type?: 'button' | 'submit'
}) {
  const v = {
    primary: 'bg-blush-400 text-white shadow-soft hover:bg-blush-500',
    soft: 'bg-blush-100 text-blush-600 hover:bg-blush-200',
    ghost: 'bg-white text-ink-soft border border-blush-100 hover:bg-blush-50',
    lav: 'bg-lav-100 text-lav-600 hover:bg-lav-200',
    mint: 'bg-mint-100 text-mint-600 hover:bg-mint-200',
    danger: 'bg-rose-100 text-rose-700 hover:bg-rose-200',
  }[variant]
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`inline-flex items-center justify-center gap-1.5 rounded-2xl px-4 py-2.5 text-sm font-bold transition-colors active:scale-[0.98] disabled:opacity-50 ${v} ${className}`}
    >
      {children}
    </button>
  )
}

export function Notice({
  children,
  tone = 'amber',
  icon,
}: {
  children: ReactNode
  tone?: 'amber' | 'lav' | 'mint' | 'blush'
  icon?: ReactNode
}) {
  const cls = {
    amber: 'border-amber-200 bg-amber-50 text-amber-900',
    lav: 'border-lav-200 bg-lav-50 text-lav-600',
    mint: 'border-mint-200 bg-mint-50 text-mint-600',
    blush: 'border-blush-200 bg-blush-50 text-blush-600',
  }[tone]
  return (
    <div className={`flex items-start gap-2 rounded-2xl border px-3 py-2.5 text-xs leading-relaxed ${cls}`}>
      {icon && <span className="mt-0.5 shrink-0">{icon}</span>}
      <div className="min-w-0">{children}</div>
    </div>
  )
}

export function ScalePicker({
  value,
  onChange,
  low,
  high,
}: {
  value: number | null
  onChange: (v: number | null) => void
  low: string
  high: string
}) {
  return (
    <div>
      <div className="grid grid-cols-5 gap-1.5">
        {[1, 2, 3, 4, 5].map((n) => {
          const active = value === n
          const color = n <= 2 ? 'bg-blush-300 border-blush-300' : n === 3 ? 'bg-lav-300 border-lav-300' : 'bg-mint-300 border-mint-300'
          return (
            <button
              key={n}
              type="button"
              onClick={() => onChange(active ? null : n)}
              aria-pressed={active}
              className={`h-10 rounded-xl border text-sm font-bold transition-all ${
                active ? `${color} scale-105 text-white shadow-soft` : 'border-blush-100 bg-white text-ink-soft'
              }`}
            >
              {n}
            </button>
          )
        })}
      </div>
      <div className="mt-1 flex justify-between text-[10px] font-medium text-ink-faint">
        <span>1 = {low}</span>
        <span>5 = {high}</span>
      </div>
    </div>
  )
}
