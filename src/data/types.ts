import type { DateKey } from '../lib/date'

export type { DateKey }

/* ---------- Skincare ---------- */
export type ProductId =
  | 'mixsoon'
  | 'vitc'
  | 'purito'
  | 'spf'
  | 'manyo'
  | 'bha'
  | 'clay'
  | 'aha'
  | 'madeca'

export interface Product {
  id: ProductId
  name: string
  role: string
  /** Säure oder Retinoid – fällt im "Haut spannt"-Modus weg */
  active?: boolean
}

export interface RoutineStep {
  id: string
  product: ProductId
  note?: string
  /** Warnhinweis (z. B. nach einer Maske am Vortag) */
  warn?: string
  timerMin?: number
}

export interface SkinDayLog {
  checked: string[]
  irritated: boolean
  tired: boolean
}

export interface SkincareSettings {
  /** In Wochen mit dieser Parität ist die rote Maske (Freitag) aktiv */
  redMaskParity: 0 | 1
  /** In Wochen mit dieser Parität ist die Retinol-Maske (Sonntag) aktiv */
  retinolParity: 0 | 1
}

/* ---------- Glow von innen ---------- */
export type DrinkId = 'boricha' | 'nokcha' | 'oksusu' | 'yuja' | 'water'

export interface DrinkEntry {
  id: string
  ml: number
  drink: DrinkId
  at: string
  anchor?: string
  fromPot?: boolean
}

export interface HydrationDay {
  entries: DrinkEntry[]
}

export type PotTea = 'boricha' | 'oksusu'

export interface TeaPot {
  type: PotTea
  glassesLeft: number
  brewedAt: string
}

export interface NutritionDay {
  /** 3 Protein-Bausteine: null = offen, sonst gewählte Quelle */
  protein: (string | null)[]
  checks: string[]
  sleepHours: number | null
  handsOff: boolean
}

/* ---------- Training ---------- */
export interface SetEntry {
  kg: string
  reps: string
  done: boolean
}

export interface WorkoutSession {
  sets: Record<string, SetEntry[]>
  variants: Record<string, number>
  bag: string[]
  startedAt?: string
  finishedAt?: string
}

export interface TrainingSettings {
  /** Wochentage (Mo = 0) */
  days: number[]
}

/* ---------- Tagebuch & Vorrat ---------- */
export interface CheckIn {
  oil: number | null
  pores: number | null
  feeling: number | null
  pimple: number | null
  triggers: string[]
  note: string
}

export interface SkinPhoto {
  id: string
  date: DateKey
  dataUrl: string
  note: string
}

export type SupplyStatus = 'voll' | 'halb' | 'fast leer' | 'leer'

export interface CustomShoppingItem {
  id: string
  name: string
  done: boolean
}

/* ---------- Profil ---------- */
export interface UserProfile {
  name: string
  age: number | null
  heightCm: number | null
  startWeightKg: number | null
  goalWeightKg: number | null
  focus: string[]
  skinType: string
  skinConcerns: string[]
  skinGoals: string[]
}

export interface WeightEntry {
  date: DateKey
  kg: number
}

export interface EnergyEntry {
  id: string
  label: string
  kcal: number
}

export interface EnergySettings {
  enabled: boolean
  targetKcal: number
}
