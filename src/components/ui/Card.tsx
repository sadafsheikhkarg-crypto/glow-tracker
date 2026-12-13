import type { ReactNode } from 'react'
import type { LucideIcon } from 'lucide-react'

export type Tone = 'white' | 'blush' | 'lav' | 'mint' | 'amber'

const toneCls: Record<Tone, string> = {
  white: 'bg-white/85 border-blush-100',
  blush: 'bg-blush-50/90 border-blush-100',
  lav: 'bg-lav-50/90 border-lav-100',
  mint: 'bg-mint-50/90 border-mint-100',
  amber: 'bg-amber-50/95 border-amber-200',
}

const iconCls: Record<Tone, string> = {
  white: 'bg-blush-100 text-blush-600',
  blush: 'bg-white text-blush-600',
  lav: 'bg-white text-lav-600',
  mint: 'bg-white text-mint-600',
  amber: 'bg-white text-amber-700',
}

interface CardProps {
  title?: ReactNode
  subtitle?: ReactNode
  icon?: LucideIcon
  action?: ReactNode
  tone?: Tone
  className?: string
  children?: ReactNode
}

export function Card({ title, subtitle, icon: Icon, action, tone = 'white', className = '', children }: CardProps) {
  return (
    <section className={`rounded-3xl border p-4 shadow-soft backdrop-blur-sm ${toneCls[tone]} ${className}`}>
      {(title || action) && (
        <header className="mb-3 flex items-start justify-between gap-3">
          <div className="flex min-w-0 items-start gap-2.5">
            {Icon && (
              <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-2xl ${iconCls[tone]}`}>
                <Icon size={18} strokeWidth={2.2} />
              </span>
            )}
            <div className="min-w-0">
              <h2 className="text-[15px] font-bold leading-tight text-ink">{title}</h2>
              {subtitle && <p className="mt-0.5 text-xs leading-snug text-ink-soft">{subtitle}</p>}
            </div>
          </div>
          {action}
        </header>
      )}
      {children}
    </section>
  )
}
