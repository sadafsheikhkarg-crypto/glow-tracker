import type { DrinkId, PotTea } from './types'

export const HYDRATION_GOAL_ML = 2000
export const CAFFEINE_CUTOFF_HOUR = 16
export const POT_GLASSES = 4 // 1 L Kanne = 4 Gläser à 250 ml
export const POT_GLASS_ML = 250
export const POT_REMINDER_HOUR = 19

export interface DrinkInfo {
  id: DrinkId
  name: string
  korean?: string
  caffeine: boolean
  description: string
  note?: string
  dot: string
}

export const DRINKS: Record<DrinkId, DrinkInfo> = {
  boricha: {
    id: 'boricha',
    name: 'Gerstentee',
    korean: 'Boricha',
    caffeine: false,
    description: 'Koffeinfrei, mild geröstet – ideal den ganzen Tag.',
    dot: 'bg-amber-300',
  },
  nokcha: {
    id: 'nokcha',
    name: 'Grüner Tee',
    korean: 'Nokcha',
    caffeine: true,
    description: 'Reich an Antioxidantien – am besten vormittags oder nachmittags.',
    dot: 'bg-mint-400',
  },
  oksusu: {
    id: 'oksusu',
    name: 'Maisseidentee',
    korean: 'Oksusu-suyeomcha',
    caffeine: false,
    description: 'Leicht und koffeinfrei – beliebt gegen morgendliche Schwellungen.',
    dot: 'bg-yellow-300',
  },
  yuja: {
    id: 'yuja',
    name: 'Yuzu-Tee',
    korean: 'Yujacha',
    caffeine: false,
    description: 'Vitamin-C-reich.',
    note: 'Enthält meist Zucker oder Honig – maßvoll genießen.',
    dot: 'bg-orange-300',
  },
  water: {
    id: 'water',
    name: 'Stilles Wasser',
    caffeine: false,
    description: 'Die Basis – immer eine gute Wahl.',
    dot: 'bg-sky-300',
  },
}

export const DRINK_ORDER: DrinkId[] = ['water', 'boricha', 'nokcha', 'oksusu', 'yuja']

export const POT_TEAS: PotTea[] = ['boricha', 'oksusu']

export const QUICK_ADD = [
  { ml: 250, label: 'Glas' },
  { ml: 300, label: 'Tasse' },
  { ml: 500, label: 'Flasche' },
] as const

export interface DrinkAnchor {
  id: string
  label: string
  when: string
  ml: number
  drink: DrinkId
  fromHour?: number
}

export const ANCHORS: DrinkAnchor[] = [
  { id: 'wake', label: '1 Glas nach dem Aufstehen', when: 'Morgens', ml: 250, drink: 'water' },
  { id: 'morning-tea', label: '1 Tasse Grüner Tee', when: 'Vormittags', ml: 300, drink: 'nokcha' },
  { id: 'gym', label: '500 ml rund ums Fitnesscenter', when: 'Training', ml: 500, drink: 'water' },
  { id: 'evening-boricha', label: 'Boricha am Abend', when: 'Ab 16:00', ml: 250, drink: 'boricha', fromHour: 16 },
]

export interface ProteinSource {
  name: string
  grams: number
}

export const PROTEIN_GOAL = { min: 65, max: 75 }

export const PROTEIN_SOURCES: ProteinSource[] = [
  { name: 'Naturjoghurt 250 g', grams: 10 },
  { name: 'Skyr / Magerquark 250 g', grams: 27 },
  { name: 'Kefir 300 ml', grams: 10 },
  { name: '3 Eier', grams: 20 },
  { name: 'Tofu 200 g', grams: 24 },
  { name: 'Fisch 150 g', grams: 30 },
  { name: 'Hülsenfrüchte 1 Portion', grams: 15 },
  { name: 'Hähnchen 150 g', grams: 34 },
]

export const NUTRITION_CHECKS = [
  { id: 'fermented', label: 'Fermentiertes', hint: 'z. B. Kimchi, Naturjoghurt oder Kefir' },
  { id: 'veggies', label: 'Grünes & buntes Gemüse', hint: 'Mind. 2 Handvoll, gern verschiedene Farben' },
  { id: 'omega3', label: 'Omega-3-Quelle', hint: 'z. B. Lachs, Walnüsse, Leinsamen oder Chiasamen' },
  { id: 'lowsugar', label: 'Wenig stark Gezuckertes', hint: 'Getränke & Snacks bewusst klein halten' },
]

export const SLEEP_GOAL = { min: 7, max: 8 }
export const PILLOW_PER_WEEK = { min: 1, max: 2 }
