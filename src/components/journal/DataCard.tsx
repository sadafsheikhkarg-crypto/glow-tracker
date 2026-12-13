import { useState } from 'react'
import { Database, Download, RotateCcw } from 'lucide-react'
import { Card } from '../ui/Card'
import { Button, Notice } from '../ui/Controls'
import { DISCLAIMER } from '../../data/journal'
import { exportAllData, resetAllData, storageUsageKb } from '../../hooks/useLocalStorage'
import { dateKey } from '../../lib/date'
import { downloadJson } from '../../lib/util'

export function DataCard() {
  const [confirm, setConfirm] = useState(false)
  const [done, setDone] = useState<string | null>(null)
  const usage = storageUsageKb()

  const onExport = () => {
    downloadJson(`glow-tracker-${dateKey()}.json`, {
      app: 'glow-tracker',
      exportedAt: new Date().toISOString(),
      data: exportAllData(),
    })
    setDone('Export gestartet – die Datei liegt in deinen Downloads.')
  }

  const onReset = () => {
    resetAllData()
    setConfirm(false)
    setDone('Alle lokalen Daten wurden gelöscht.')
  }

  return (
    <>
      <Card title="Meine Daten" subtitle={`Nur auf diesem Gerät gespeichert · ca. ${usage} KB belegt`} icon={Database} tone="lav">
        <div className="grid grid-cols-2 gap-2">
          <Button variant="lav" onClick={onExport}>
            <Download size={16} /> Export
          </Button>
          <Button variant="danger" onClick={() => setConfirm(true)}>
            <RotateCcw size={16} /> Zurücksetzen
          </Button>
        </div>
        {confirm && (
          <div className="mt-3 rounded-2xl border border-rose-200 bg-rose-50 p-3">
            <p className="text-sm font-semibold text-rose-800">
              Wirklich alle Routinen, Check-ins, Fotos, Trainings und Vorräte löschen? Das kann nicht rückgängig gemacht
              werden – exportiere vorher am besten.
            </p>
            <div className="mt-2 flex gap-2">
              <Button variant="danger" className="flex-1" onClick={onReset}>
                Ja, alles löschen
              </Button>
              <Button variant="ghost" onClick={() => setConfirm(false)}>
                Abbrechen
              </Button>
            </div>
          </div>
        )}
        {done && <p className="mt-2 text-xs font-semibold text-lav-600">{done}</p>}
      </Card>
      <Notice tone="blush">{DISCLAIMER}</Notice>
    </>
  )
}
