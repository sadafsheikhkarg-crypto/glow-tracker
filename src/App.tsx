import { useEffect, useState } from 'react'
import { Droplets, Dumbbell, NotebookPen, Sparkles } from 'lucide-react'
import { TabBar, type TabDef } from './components/layout/TabBar'
import { Header } from './components/layout/Header'
import { Sheet } from './components/layout/Sheet'
import { FloatingTimer } from './components/ui/TimerPanel'
import { SkincareTab } from './components/skincare/SkincareTab'
import { GlowTab } from './components/glow/GlowTab'
import { TrainingTab } from './components/training/TrainingTab'
import { JournalTab } from './components/journal/JournalTab'
import { ProfileSheet } from './components/profile/ProfileSheet'
import { TimerContext, useCountdown } from './hooks/useCountdown'
import { KEYS, useNow } from './hooks/useAppData'
import { STORAGE_ERROR_EVENT, useLocalStorage } from './hooks/useLocalStorage'

type TabId = 'skin' | 'glow' | 'train' | 'journal'

const TABS: TabDef<TabId>[] = [
  { id: 'skin', label: 'Skincare', icon: Sparkles },
  { id: 'glow', label: 'Glow', icon: Droplets },
  { id: 'train', label: 'Training', icon: Dumbbell },
  { id: 'journal', label: 'Tagebuch', icon: NotebookPen },
]

const TITLES: Record<TabId, string> = {
  skin: 'Skincare',
  glow: 'Glow von innen',
  train: 'Training',
  journal: 'Tagebuch & Vorrat',
}

export default function App() {
  const [tab, setTab] = useLocalStorage<TabId>(KEYS.tab, 'skin')
  const [profileOpen, setProfileOpen] = useState(false)
  const [storageError, setStorageError] = useState(false)
  const now = useNow()
  const timer = useCountdown()

  useEffect(() => {
    const onError = () => setStorageError(true)
    window.addEventListener(STORAGE_ERROR_EVENT, onError)
    return () => window.removeEventListener(STORAGE_ERROR_EVENT, onError)
  }, [])

  useEffect(() => {
    window.scrollTo({ top: 0 })
  }, [tab])

  const activeTab: TabId = TITLES[tab] ? tab : 'skin'

  return (
    <TimerContext.Provider value={timer}>
      <div className="mx-auto min-h-dvh max-w-md px-4 pb-32">
        <Header now={now} title={TITLES[activeTab]} onProfile={() => setProfileOpen(true)} />

        {storageError && (
          <div className="mb-4 rounded-2xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
            Der lokale Speicher ist voll – die letzte Änderung konnte nicht gesichert werden. Exportiere deine Daten
            im Tagebuch und lösche z. B. ältere Fotos.
            <button type="button" className="ml-2 font-bold underline" onClick={() => setStorageError(false)}>
              OK
            </button>
          </div>
        )}

        <main>
          {activeTab === 'skin' && <SkincareTab now={now} />}
          {activeTab === 'glow' && <GlowTab now={now} />}
          {activeTab === 'train' && <TrainingTab now={now} />}
          {activeTab === 'journal' && <JournalTab now={now} />}
        </main>
      </div>

      <FloatingTimer />
      <TabBar tabs={TABS} active={activeTab} onChange={setTab} />

      <Sheet open={profileOpen} onClose={() => setProfileOpen(false)} title="Mein Profil">
        <ProfileSheet now={now} />
      </Sheet>
    </TimerContext.Provider>
  )
}
