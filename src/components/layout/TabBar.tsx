import type { LucideIcon } from 'lucide-react'

export interface TabDef<T extends string> {
  id: T
  label: string
  icon: LucideIcon
}

export function TabBar<T extends string>({
  tabs,
  active,
  onChange,
}: {
  tabs: TabDef<T>[]
  active: T
  onChange: (id: T) => void
}) {
  return (
    <nav className="fixed inset-x-0 bottom-0 z-40 border-t border-blush-100 bg-white/90 backdrop-blur-md pb-safe">
      <ul className="mx-auto grid max-w-md grid-cols-4 px-2 pt-1.5">
        {tabs.map(({ id, label, icon: Icon }) => {
          const isActive = id === active
          return (
            <li key={id}>
              <button
                type="button"
                onClick={() => onChange(id)}
                aria-current={isActive ? 'page' : undefined}
                className="flex w-full flex-col items-center gap-0.5 py-1.5"
              >
                <span
                  className={`grid h-9 w-14 place-items-center rounded-full transition-all ${
                    isActive ? 'bg-blush-100 text-blush-600' : 'text-ink-faint'
                  }`}
                >
                  <Icon size={21} strokeWidth={isActive ? 2.4 : 2} />
                </span>
                <span className={`text-[11px] font-semibold ${isActive ? 'text-blush-600' : 'text-ink-faint'}`}>
                  {label}
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}
