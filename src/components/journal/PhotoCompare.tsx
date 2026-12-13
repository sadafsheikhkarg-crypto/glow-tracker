import { useRef, useState } from 'react'
import { Camera, ImagePlus, Lock, Trash2 } from 'lucide-react'
import { Card } from '../ui/Card'
import { Button, Notice } from '../ui/Controls'
import { PHOTO_MAX_WIDTH, PHOTO_MIN_DAYS } from '../../data/journal'
import { usePhotos } from '../../hooks/useAppData'
import { addDays, dateKey, daysBetween, formatDate, parseKey } from '../../lib/date'
import { compressImage, uid } from '../../lib/util'

export function PhotoCompare({ today }: { today: string }) {
  const [photos, setPhotos] = usePhotos()
  const inputRef = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [note, setNote] = useState('')
  const [leftId, setLeftId] = useState<string | null>(null)
  const [rightId, setRightId] = useState<string | null>(null)
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null)

  const sorted = [...photos].sort((a, b) => a.date.localeCompare(b.date))
  const latest = sorted.at(-1)
  const daysSince = latest ? daysBetween(latest.date, today) : null
  const locked = daysSince !== null && daysSince < PHOTO_MIN_DAYS
  const nextDate = latest ? dateKey(addDays(parseKey(latest.date), PHOTO_MIN_DAYS)) : null
  const overdue = daysSince !== null && daysSince > 28

  const left = sorted.find((p) => p.id === leftId) ?? sorted[0]
  const right = sorted.find((p) => p.id === rightId) ?? (sorted.length > 1 ? sorted.at(-1) : undefined)

  const onFile = async (file: File | undefined) => {
    if (!file) return
    setError(null)
    setBusy(true)
    try {
      const dataUrl = await compressImage(file, PHOTO_MAX_WIDTH)
      const photo = { id: uid(), date: today, dataUrl, note: note.trim() }
      // Vorab prüfen, ob der Speicher reicht
      const probeKey = 'glow.__probe'
      try {
        window.localStorage.setItem(probeKey, JSON.stringify(photo))
        window.localStorage.removeItem(probeKey)
      } catch {
        throw new Error('Nicht genug lokaler Speicher. Lösche ein älteres Foto oder exportiere deine Daten.')
      }
      setPhotos((prev) => [...prev, photo])
      setNote('')
      setRightId(photo.id)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Upload fehlgeschlagen.')
    } finally {
      setBusy(false)
      if (inputRef.current) inputRef.current.value = ''
    }
  }

  const remove = (id: string) => {
    setPhotos((prev) => prev.filter((p) => p.id !== id))
    if (leftId === id) setLeftId(null)
    if (rightId === id) setRightId(null)
    setConfirmDelete(null)
  }

  return (
    <Card
      title="4-Wochen-Vergleich"
      subtitle="Pickelmale (PIH) & Poren · 1 Foto alle 2–4 Wochen"
      icon={Camera}
    >
      {sorted.length > 0 && (
        <div className="grid grid-cols-2 gap-2">
          {[
            { photo: left, label: 'Vorher', set: setLeftId },
            { photo: right, label: 'Nachher', set: setRightId },
          ].map(({ photo, label, set }) => (
            <div key={label}>
              <p className="mb-1 text-[11px] font-bold text-blush-500">{label}</p>
              {photo ? (
                <div className="overflow-hidden rounded-2xl border border-blush-100 bg-blush-50">
                  <img src={photo.dataUrl} alt={`Hautfoto vom ${formatDate(photo.date)}`} className="aspect-[3/4] w-full object-cover" />
                </div>
              ) : (
                <div className="grid aspect-[3/4] place-items-center rounded-2xl border border-dashed border-blush-200 bg-blush-50 p-3 text-center text-[11px] text-ink-faint">
                  Nächstes Foto in 2–4 Wochen
                </div>
              )}
              {sorted.length > 1 && (
                <select
                  value={photo?.id ?? ''}
                  onChange={(e) => set(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-blush-100 bg-white px-2 py-1.5 text-xs font-semibold text-ink outline-none"
                  aria-label={`${label}-Foto wählen`}
                >
                  {sorted.map((p) => (
                    <option key={p.id} value={p.id}>
                      {formatDate(p.date)}
                    </option>
                  ))}
                </select>
              )}
              {photo && (
                <p className="mt-1 text-[11px] text-ink-soft">
                  {formatDate(photo.date)}
                  {photo.note && ` · ${photo.note}`}
                </p>
              )}
            </div>
          ))}
        </div>
      )}

      {left && right && left.id !== right.id && (
        <p className="mt-2 text-center text-xs font-semibold text-lav-600">
          {daysBetween(left.date, right.date)} Tage zwischen den Fotos
        </p>
      )}

      <div className="mt-3 space-y-2">
        {locked ? (
          <Notice tone="lav" icon={<Lock size={13} />}>
            Letztes Foto vor {daysSince} Tag{daysSince === 1 ? '' : 'en'}. Das nächste ist ab dem{' '}
            <strong>{nextDate ? formatDate(nextDate) : ''}</strong> möglich – Veränderungen an Pigmentflecken brauchen Zeit,
            tägliches Vergleichen verunsichert nur.
          </Notice>
        ) : (
          <>
            {overdue && <Notice tone="blush">Es sind über 4 Wochen seit dem letzten Foto vergangen – Zeit für ein neues!</Notice>}
            <input
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Optionale Notiz (z. B. Licht: Fenster, ohne Make-up)"
              className="w-full rounded-2xl border border-blush-100 bg-white px-3 py-2 text-sm outline-none focus:border-blush-300"
            />
            <input
              ref={inputRef}
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(e) => void onFile(e.target.files?.[0])}
            />
            <Button className="w-full" onClick={() => inputRef.current?.click()} disabled={busy}>
              <ImagePlus size={16} /> {busy ? 'Wird komprimiert …' : 'Foto hinzufügen'}
            </Button>
            <p className="text-[11px] leading-snug text-ink-faint">
              Tipp: Immer gleiches Licht, gleicher Winkel, ohne Make-up. Das Foto wird auf max. {PHOTO_MAX_WIDTH} px
              verkleinert und nur auf diesem Gerät gespeichert.
            </p>
          </>
        )}
        {error && <Notice>{error}</Notice>}
      </div>

      {sorted.length > 0 && (
        <ul className="mt-3 space-y-1">
          {[...sorted].reverse().map((p) => (
            <li key={p.id} className="flex items-center gap-2 rounded-xl bg-blush-50 px-2 py-1.5">
              <img src={p.dataUrl} alt="" className="h-9 w-9 rounded-lg object-cover" />
              <span className="flex-1 text-xs font-semibold text-ink">{formatDate(p.date)}</span>
              {confirmDelete === p.id ? (
                <>
                  <button type="button" className="text-xs font-bold text-rose-600" onClick={() => remove(p.id)}>
                    Löschen
                  </button>
                  <button type="button" className="text-xs font-semibold text-ink-soft" onClick={() => setConfirmDelete(null)}>
                    Abbrechen
                  </button>
                </>
              ) : (
                <button type="button" aria-label="Foto löschen" className="text-blush-400" onClick={() => setConfirmDelete(p.id)}>
                  <Trash2 size={15} />
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}
