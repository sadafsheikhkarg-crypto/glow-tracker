import { useState } from 'react'
import { Plus, X } from 'lucide-react'
import { Button, Chip } from '../ui/Controls'
import { PROFILE_SUGGESTIONS } from '../../data/profile'
import type { UserProfile } from '../../data/types'

function toNum(v: string, min: number, max: number): number | null {
  const n = Number(v.replace(',', '.'))
  if (!v.trim() || !Number.isFinite(n) || n < min || n > max) return null
  return Math.round(n * 10) / 10
}

function NumberField({
  label,
  unit,
  value,
  onChange,
}: {
  label: string
  unit: string
  value: string
  onChange: (v: string) => void
}) {
  return (
    <label className="block">
      <span className="mb-1 block text-xs font-bold text-ink-soft">{label}</span>
      <span className="flex items-center rounded-2xl border border-blush-100 bg-white pr-3 focus-within:border-blush-300">
        <input
          inputMode="decimal"
          value={value}
          onChange={(e) => onChange(e.target.value.replace(/[^0-9.,]/g, ''))}
          className="min-w-0 flex-1 bg-transparent px-3 py-2.5 text-sm font-bold text-ink outline-none"
        />
        <span className="text-xs font-semibold text-ink-faint">{unit}</span>
      </span>
    </label>
  )
}

function TagField({
  label,
  values,
  suggestions,
  onChange,
}: {
  label: string
  values: string[]
  suggestions: string[]
  onChange: (v: string[]) => void
}) {
  const [input, setInput] = useState('')
  const add = (v: string) => {
    const t = v.trim()
    if (t && !values.includes(t)) onChange([...values, t])
    setInput('')
  }
  return (
    <div>
      <p className="mb-1 text-xs font-bold text-ink-soft">{label}</p>
      <div className="flex flex-wrap gap-1.5">
        {values.map((v) => (
          <span key={v} className="flex items-center gap-1 rounded-full bg-blush-200 py-1 pl-3 pr-1.5 text-xs font-semibold text-blush-600">
            {v}
            <button type="button" aria-label={`${v} entfernen`} onClick={() => onChange(values.filter((x) => x !== v))}>
              <X size={13} />
            </button>
          </span>
        ))}
        {suggestions
          .filter((s) => !values.includes(s))
          .map((s) => (
            <Chip key={s} onClick={() => add(s)}>
              + {s}
            </Chip>
          ))}
      </div>
      <div className="mt-1.5 flex gap-2">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault()
              add(input)
            }
          }}
          placeholder="Eigenen Eintrag hinzufügen"
          className="min-w-0 flex-1 rounded-2xl border border-blush-100 bg-white px-3 py-2 text-sm outline-none focus:border-blush-300"
        />
        <button
          type="button"
          onClick={() => add(input)}
          aria-label="Hinzufügen"
          className="grid w-10 place-items-center rounded-2xl bg-blush-100 text-blush-600"
        >
          <Plus size={17} />
        </button>
      </div>
    </div>
  )
}

export function ProfileForm({
  profile,
  onSave,
  onCancel,
}: {
  profile: UserProfile
  onSave: (p: UserProfile) => void
  onCancel?: () => void
}) {
  const [name, setName] = useState(profile.name)
  const [age, setAge] = useState(profile.age?.toString() ?? '')
  const [height, setHeight] = useState(profile.heightCm?.toString() ?? '')
  const [start, setStart] = useState(profile.startWeightKg?.toString().replace('.', ',') ?? '')
  const [goal, setGoal] = useState(profile.goalWeightKg?.toString().replace('.', ',') ?? '')
  const [focus, setFocus] = useState(profile.focus)
  const [skinType, setSkinType] = useState(profile.skinType)
  const [concerns, setConcerns] = useState(profile.skinConcerns)
  const [goals, setGoals] = useState(profile.skinGoals)

  const save = () =>
    onSave({
      name: name.trim(),
      age: toNum(age, 10, 100),
      heightCm: toNum(height, 100, 230),
      startWeightKg: toNum(start, 30, 200),
      goalWeightKg: toNum(goal, 30, 200),
      focus,
      skinType: skinType.trim(),
      skinConcerns: concerns,
      skinGoals: goals,
    })

  return (
    <div className="space-y-4 rounded-3xl border border-blush-100 bg-white/85 p-4 shadow-soft">
      <p className="text-xs leading-relaxed text-ink-soft">
        Alle Angaben werden nur auf diesem Gerät gespeichert und nirgendwohin gesendet.
      </p>
      <label className="block">
        <span className="mb-1 block text-xs font-bold text-ink-soft">Name (optional)</span>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="w-full rounded-2xl border border-blush-100 bg-white px-3 py-2.5 text-sm font-semibold outline-none focus:border-blush-300"
        />
      </label>
      <div className="grid grid-cols-2 gap-2">
        <NumberField label="Alter" unit="Jahre" value={age} onChange={setAge} />
        <NumberField label="Größe" unit="cm" value={height} onChange={setHeight} />
        <NumberField label="Startgewicht" unit="kg" value={start} onChange={setStart} />
        <NumberField label="Wunschgewicht" unit="kg" value={goal} onChange={setGoal} />
      </div>
      <TagField label="Fokus" values={focus} suggestions={PROFILE_SUGGESTIONS.focus} onChange={setFocus} />
      <div>
        <p className="mb-1 text-xs font-bold text-ink-soft">Hauttyp</p>
        <div className="flex flex-wrap gap-1.5">
          {PROFILE_SUGGESTIONS.skinType.map((t) => (
            <Chip key={t} tone="lav" active={skinType === t} onClick={() => setSkinType(skinType === t ? '' : t)}>
              {t}
            </Chip>
          ))}
        </div>
      </div>
      <TagField label="Hautthemen" values={concerns} suggestions={PROFILE_SUGGESTIONS.skinConcerns} onChange={setConcerns} />
      <TagField label="Hautziele" values={goals} suggestions={PROFILE_SUGGESTIONS.skinGoals} onChange={setGoals} />
      <div className="flex gap-2">
        <Button className="flex-1" onClick={save}>
          Speichern
        </Button>
        {onCancel && (
          <Button variant="ghost" onClick={onCancel}>
            Abbrechen
          </Button>
        )}
      </div>
    </div>
  )
}
