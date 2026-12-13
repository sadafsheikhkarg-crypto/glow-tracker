import type { Product, ProductId, RoutineStep, SkincareSettings } from './types'

export const PRODUCTS: Record<ProductId, Product> = {
  mixsoon: { id: 'mixsoon', name: 'mixsoon Centella Cleansing Foam', role: 'Sanfte Reinigung' },
  vitc: { id: 'vitc', name: '#OOTD Dark Spot Vitamin C Serum', role: 'Antioxidans & dunkle Flecken' },
  purito: { id: 'purito', name: 'Purito Oat In Calming Gel Cream', role: 'Feuchtigkeit & Barriere' },
  spf: { id: 'spf', name: 'Sonnencreme LSF 30–50', role: 'UV-Schutz – schützt auch die Pickelmale' },
  manyo: { id: 'manyo', name: 'ma:nyo Lotus Pore Tightening Serum', role: 'Poren & Ölbalance' },
  bha: { id: 'bha', name: "Paula's Choice 2% BHA Liquid Peeling", role: 'Salicylsäure für die Poren', active: true },
  clay: { id: 'clay', name: 'Heilerde-Maske', role: 'Talg binden, Poren klären' },
  aha: { id: 'aha', name: 'The Ordinary AHA 30% + BHA 2%', role: 'Rote Peeling-Maske', active: true },
  madeca: { id: 'madeca', name: 'Centellian24 Madeca Derma Mask', role: 'Retinol-Maske', active: true },
}

export const MORNING: RoutineStep[] = [
  { id: 'am-cleanse', product: 'mixsoon' },
  { id: 'am-vitc', product: 'vitc', note: 'Ein paar Tropfen, kurz einziehen lassen.' },
  { id: 'am-purito', product: 'purito' },
  { id: 'am-spf', product: 'spf', note: '2 Fingerlängen für Gesicht & Hals – auch an grauen Tagen.' },
]

const cleanse: RoutineStep = { id: 'pm-cleanse', product: 'mixsoon' }
const manyo: RoutineStep = { id: 'pm-manyo', product: 'manyo' }
const purito: RoutineStep = { id: 'pm-purito', product: 'purito' }

export const MINIMAL_PM: RoutineStep[] = [cleanse, purito]

export interface EveningPlan {
  label: string
  steps: RoutineStep[]
  /** Was die Variante ausmacht (für Wochenvorschau) */
  focus: 'pores' | 'bha' | 'clay' | 'aha' | 'madeca' | 'rest'
}

export function eveningFor(weekday: number, redMaskWeek: boolean, retinolWeek: boolean): EveningPlan {
  switch (weekday) {
    case 1:
      return {
        label: 'BHA-Abend',
        focus: 'bha',
        steps: [
          cleanse,
          {
            id: 'pm-bha',
            product: 'bha',
            note: 'Nur T-Zone, auf komplett trockene Haut. Heute kein ma:nyo.',
          },
          purito,
        ],
      }
    case 3:
      return {
        label: 'Heilerde-Abend',
        focus: 'clay',
        steps: [
          cleanse,
          {
            id: 'pm-clay',
            product: 'clay',
            note: '10–15 Min. – nicht knochentrocken werden lassen, ggf. mit Wasser besprühen.',
            timerMin: 10,
          },
          manyo,
          purito,
        ],
      }
    case 4:
      return redMaskWeek
        ? {
            label: 'Rote-Maske-Abend',
            focus: 'aha',
            steps: [
              cleanse,
              {
                id: 'pm-aha',
                product: 'aha',
                note: 'Max. 5–10 Min. auf komplett trockene Haut, offene Pickel aussparen. Kein Serum danach.',
                timerMin: 10,
              },
              purito,
            ],
          }
        : { label: 'Pause-Woche · Poren-Abend', focus: 'pores', steps: [cleanse, manyo, purito] }
    case 6:
      return retinolWeek
        ? {
            label: 'Retinol-Masken-Abend',
            focus: 'madeca',
            steps: [
              cleanse,
              {
                id: 'pm-madeca',
                product: 'madeca',
                note: '15–20 Min. einwirken lassen. Heute kein ma:nyo.',
                timerMin: 15,
              },
              purito,
            ],
          }
        : { label: 'Pause-Woche · Poren-Abend', focus: 'pores', steps: [cleanse, manyo, purito] }
    default:
      // Montag, Mittwoch, Samstag
      return { label: 'Poren-Abend', focus: 'pores', steps: [cleanse, manyo, purito] }
  }
}

export const DEFAULT_SKINCARE_SETTINGS: SkincareSettings = {
  // Rote Maske und Retinol-Maske laufen standardmäßig versetzt,
  // damit nie beide Wirkstoff-Abende in dieselbe Woche fallen.
  redMaskParity: 0,
  retinolParity: 1,
}

export const SKIN_TIMER_PRESETS = [
  { label: 'Heilerde', sec: 10 * 60 },
  { label: 'The Ordinary', sec: 10 * 60 },
  { label: 'Centellian24', sec: 15 * 60 },
]

export const LOCK_STEP_IDS = { redMask: 'pm-aha', retinol: 'pm-madeca' } as const
