import type { UserProfile } from './types'

/**
 * Leeres Profil. Persönliche Angaben werden bewusst NICHT im Code hinterlegt,
 * sondern in der App eingetragen und nur lokal auf dem Gerät gespeichert.
 */
export const EMPTY_PROFILE: UserProfile = {
  name: '',
  age: null,
  heightCm: null,
  startWeightKg: null,
  goalWeightKg: null,
  focus: [],
  skinType: '',
  skinConcerns: [],
  skinGoals: [],
}

/** Vorschläge zum Antippen beim Ausfüllen – keine persönlichen Daten. */
export const PROFILE_SUGGESTIONS = {
  focus: ['Body Recomposition', 'Muskelaufbau & Straffung', 'Mehr Energie', 'Gewicht halten', 'Sanftes Kaloriendefizit'],
  skinType: ['Ölig', 'Mischhaut', 'Normal', 'Trocken', 'Sensibel'],
  skinConcerns: [
    'Closed Comedones',
    'Sebaceous Filaments',
    'Tiefe Pickel',
    'Pickelmale (PIH)',
    'Große Poren',
    'Rötungen',
  ],
  skinGoals: [
    'Ruhige Hautbarriere',
    'Feinere Poren',
    'Flecken verblassen',
    'Natürlicher Glow',
    'Kein Überpeeling',
  ],
}

export function isProfileComplete(p: UserProfile): boolean {
  return p.age !== null && p.heightCm !== null && p.startWeightKg !== null
}

export function bmi(weightKg: number, heightCm: number): number {
  const m = heightCm / 100
  return weightKg / (m * m)
}

/** Grundumsatz nach Mifflin-St Jeor (Frauen) */
export function bmr(weightKg: number, heightCm: number, age: number): number {
  return 10 * weightKg + 6.25 * heightCm - 5 * age - 161
}

/** Grober Gesamtumsatz bei 3× Krafttraining + Alltag (Faktor 1,45) */
export function estimatedTdee(weightKg: number, heightCm: number, age: number): number {
  return Math.round((bmr(weightKg, heightCm, age) * 1.45) / 10) * 10
}

/** Untergrenze, die der Energie-Tracker als Ziel nicht unterschreitet */
export const MIN_TARGET_KCAL = 1300
export const FALLBACK_TARGET_KCAL = 1800

export function defaultTargetKcal(weightKg: number, heightCm: number, age: number): number {
  return Math.max(MIN_TARGET_KCAL, estimatedTdee(weightKg, heightCm, age) - 250)
}
