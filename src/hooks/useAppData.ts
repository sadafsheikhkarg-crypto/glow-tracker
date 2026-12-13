import { useCallback, useEffect, useState } from 'react'
import { useLocalStorage } from './useLocalStorage'
import { dateKey } from '../lib/date'
import { DEFAULT_SKINCARE_SETTINGS } from '../data/skincare'
import { DEFAULT_TRAINING_DAYS } from '../data/training'
import { EMPTY_PROFILE, FALLBACK_TARGET_KCAL } from '../data/profile'
import type {
  CheckIn,
  CustomShoppingItem,
  EnergyEntry,
  EnergySettings,
  HydrationDay,
  NutritionDay,
  SkinDayLog,
  SkinPhoto,
  SkincareSettings,
  SupplyStatus,
  TeaPot,
  TrainingSettings,
  UserProfile,
  WeightEntry,
  WorkoutSession,
} from '../data/types'

export const KEYS = {
  tab: 'glow.ui.tab',
  skinLog: 'glow.skincare.log',
  skinSettings: 'glow.skincare.settings',
  hydration: 'glow.hydration.log',
  pot: 'glow.hydration.pot',
  nutrition: 'glow.nutrition.log',
  pillow: 'glow.lifestyle.pillow',
  trainingSettings: 'glow.training.settings',
  sessions: 'glow.training.sessions',
  checkins: 'glow.journal.checkins',
  photos: 'glow.journal.photos',
  supplies: 'glow.supplies.status',
  shopping: 'glow.supplies.shopping',
  profile: 'glow.profile.data',
  weights: 'glow.profile.weights',
  energy: 'glow.profile.energy',
  energySettings: 'glow.profile.energySettings',
} as const

type DayMap<T> = Record<string, T>

export const EMPTY_SKIN_LOG: SkinDayLog = { checked: [], irritated: false, tired: false }
export const EMPTY_HYDRATION: HydrationDay = { entries: [] }
export const EMPTY_NUTRITION: NutritionDay = { protein: [null, null, null], checks: [], sleepHours: null, handsOff: false }
export const EMPTY_SESSION: WorkoutSession = { sets: {}, variants: {}, bag: [] }

const emptyMap = {}

export const useSkinLog = () => useLocalStorage<DayMap<SkinDayLog>>(KEYS.skinLog, emptyMap)
export const useSkinSettings = () => useLocalStorage<SkincareSettings>(KEYS.skinSettings, DEFAULT_SKINCARE_SETTINGS)
export const useHydration = () => useLocalStorage<DayMap<HydrationDay>>(KEYS.hydration, emptyMap)
export const usePot = () => useLocalStorage<TeaPot | null>(KEYS.pot, null)
export const useNutrition = () => useLocalStorage<DayMap<NutritionDay>>(KEYS.nutrition, emptyMap)
export const usePillow = () => useLocalStorage<string[]>(KEYS.pillow, [])
export const useTrainingSettings = () =>
  useLocalStorage<TrainingSettings>(KEYS.trainingSettings, { days: DEFAULT_TRAINING_DAYS })
export const useSessions = () => useLocalStorage<DayMap<WorkoutSession>>(KEYS.sessions, emptyMap)
export const useCheckins = () => useLocalStorage<DayMap<CheckIn>>(KEYS.checkins, emptyMap)
export const usePhotos = () => useLocalStorage<SkinPhoto[]>(KEYS.photos, [])
export const useSupplies = () => useLocalStorage<Record<string, SupplyStatus>>(KEYS.supplies, {})
export const useShopping = () => useLocalStorage<CustomShoppingItem[]>(KEYS.shopping, [])
export const useProfile = () => useLocalStorage<UserProfile>(KEYS.profile, EMPTY_PROFILE)
export const useWeights = () =>
  useLocalStorage<WeightEntry[]>(KEYS.weights, [])
export const useEnergy = () => useLocalStorage<DayMap<EnergyEntry[]>>(KEYS.energy, emptyMap)
export const useEnergySettings = () =>
  useLocalStorage<EnergySettings>(KEYS.energySettings, {
    enabled: false,
    targetKcal: FALLBACK_TARGET_KCAL,
  })

/** Liest/ändert genau einen Tag in einer Tages-Map. */
export function useDay<T>(
  map: DayMap<T>,
  setMap: (fn: (prev: DayMap<T>) => DayMap<T>) => void,
  key: string,
  empty: T,
) {
  const day = map[key] ?? empty
  const update = useCallback(
    (fn: (d: T) => T) => setMap((prev) => ({ ...prev, [key]: fn(prev[key] ?? empty) })),
    [setMap, key, empty],
  )
  return [day, update] as const
}

/** Aktuelle Zeit, aktualisiert sich (Standard: jede Minute) – damit Tageswechsel greifen. */
export function useNow(intervalMs = 30_000): Date {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), intervalMs)
    const onVisible = () => document.visibilityState === 'visible' && setNow(new Date())
    document.addEventListener('visibilitychange', onVisible)
    return () => {
      window.clearInterval(id)
      document.removeEventListener('visibilitychange', onVisible)
    }
  }, [intervalMs])
  return now
}

export const todayKey = () => dateKey(new Date())
