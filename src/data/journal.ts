import type { CheckIn, SupplyStatus } from './types'

export type ScaleKey = 'oil' | 'pores' | 'feeling' | 'pimple'

export const SCALES: { key: ScaleKey; label: string; low: string; high: string }[] = [
  { key: 'oil', label: 'Ölglanz', low: 'sehr ölig', high: 'ausgeglichen' },
  { key: 'pores', label: 'Poren-Optik', low: 'sehr sichtbar', high: 'fein' },
  { key: 'feeling', label: 'Hautgefühl / Spannung', low: 'spannt stark', high: 'entspannt' },
  { key: 'pimple', label: 'Tiefer Pickel', low: 'akut / schmerzt', high: 'abgeheilt' },
]

export const TRIGGERS = [
  { id: 'sleep', label: 'Wenig Schlaf' },
  { id: 'stress', label: 'Stress' },
  { id: 'sugar', label: 'Viel Zucker' },
  { id: 'dairy', label: 'Viel Milchprodukte' },
  { id: 'cycle', label: 'Zyklus / Periode' },
  { id: 'touch', label: 'Gesicht berührt' },
  { id: 'sweat', label: 'Schweiß / Sport' },
  { id: 'newproduct', label: 'Neues Produkt' },
  { id: 'sun', label: 'Viel Sonne' },
]

export const EMPTY_CHECKIN: CheckIn = {
  oil: null,
  pores: null,
  feeling: null,
  pimple: null,
  triggers: [],
  note: '',
}

/** Fotos: mind. 14 Tage Abstand, empfohlen alle 2–4 Wochen */
export const PHOTO_MIN_DAYS = 14
export const PHOTO_MAX_WIDTH = 800

export interface SupplyItem {
  id: string
  name: string
  group: 'Skincare' | 'Tee' | 'Ernährung'
}

export const SUPPLIES: SupplyItem[] = [
  { id: 'mixsoon', name: 'mixsoon Centella Cleansing Foam', group: 'Skincare' },
  { id: 'vitc', name: '#OOTD Vitamin C Serum', group: 'Skincare' },
  { id: 'manyo', name: 'ma:nyo Lotus Pore Tightening Serum', group: 'Skincare' },
  { id: 'bha', name: "Paula's Choice 2% BHA", group: 'Skincare' },
  { id: 'purito', name: 'Purito Oat In Calming Gel Cream', group: 'Skincare' },
  { id: 'spf', name: 'Sonnencreme LSF 30–50', group: 'Skincare' },
  { id: 'clay', name: 'Heilerde', group: 'Skincare' },
  { id: 'aha', name: 'The Ordinary rote Maske', group: 'Skincare' },
  { id: 'madeca', name: 'Centellian24 Madeca Maske', group: 'Skincare' },
  { id: 'boricha', name: 'Gerstentee (Boricha)', group: 'Tee' },
  { id: 'oksusu', name: 'Maisseidentee', group: 'Tee' },
  { id: 'yogurt', name: 'Naturjoghurt / Kefir', group: 'Ernährung' },
  { id: 'kimchi', name: 'Kimchi', group: 'Ernährung' },
]

export const SUPPLY_STATUSES: SupplyStatus[] = ['voll', 'halb', 'fast leer', 'leer']

export const needsRestock = (s: SupplyStatus | undefined) => s === 'fast leer' || s === 'leer'

export const DISCLAIMER =
  'Dieser Tracker dient deiner persönlichen Organisation und ersetzt keine ärztliche oder dermatologische Beratung. Er gibt keine Heilversprechen. Bei anhaltender Rötung, Schmerzen oder Entzündungen lass dich bitte fachlich beraten.'
