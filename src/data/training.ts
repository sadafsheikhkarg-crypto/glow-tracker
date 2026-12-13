export interface Exercise {
  id: string
  variants: string[]
  sets: number
  target: string
  /** Standard-Pause in Sekunden */
  rest: number
  restLabel: string
  type: 'reps' | 'time'
  cues: string
}

export const EXERCISES: Exercise[] = [
  {
    id: 'legs',
    variants: ['Beinpresse', 'Goblet Squat (Kurzhantel)'],
    sets: 3,
    target: '8–12 Wdh.',
    rest: 90,
    restLabel: '90 Sek.',
    type: 'reps',
    cues: 'Knie folgen den Zehen, Fersen bleiben am Boden, kontrolliert absenken.',
  },
  {
    id: 'chest',
    variants: ['Kurzhantel-Brustpresse', 'Brustpresse-Maschine'],
    sets: 3,
    target: '8–12 Wdh.',
    rest: 90,
    restLabel: '90 Sek.',
    type: 'reps',
    cues: 'Schulterblätter zusammen und nach unten, Handgelenke über den Ellbogen.',
  },
  {
    id: 'row',
    variants: ['Kabelzug-Rudern sitzend'],
    sets: 3,
    target: '10–12 Wdh.',
    rest: 75,
    restLabel: '60–90 Sek.',
    type: 'reps',
    cues: 'Brust raus, Ellbogen eng zum Körper ziehen, kurz halten.',
  },
  {
    id: 'rdl',
    variants: ['Rumänisches Kreuzheben (Kurzhanteln)'],
    sets: 3,
    target: '8–10 Wdh.',
    rest: 90,
    restLabel: '90 Sek.',
    type: 'reps',
    cues: 'Hüfte nach hinten schieben, Rücken lang, Hanteln nah an den Beinen.',
  },
  {
    id: 'lat',
    variants: ['Latzug zur Brust'],
    sets: 3,
    target: '10–12 Wdh.',
    rest: 75,
    restLabel: '60–90 Sek.',
    type: 'reps',
    cues: 'Stange zur oberen Brust, Schultern weg von den Ohren.',
  },
  {
    id: 'core',
    variants: ['Kabelzug-Pallof-Press', 'Unterarmstütz (Plank)'],
    sets: 3,
    target: '30–40 Sek.',
    rest: 60,
    restLabel: '45–60 Sek.',
    type: 'time',
    cues: 'Pallof: 30–40 Sek. pro Seite. Plank: 30–40 Sek. gesamt, Bauch und Po fest.',
  },
]

export const DEFAULT_TRAINING_DAYS = [0, 2, 4] // Mo, Mi, Fr

export const SESSION_INFO = {
  duration: 'ca. 45 Min.',
  intensity: 'RPE 7–8',
  intensityHint: 'RPE 7–8 heißt: Am Satzende wären noch 2–3 saubere Wiederholungen möglich.',
}

export const GYM_BAG = [
  { id: 'bottle', label: 'Trinkflasche' },
  { id: 'towel', label: 'Kleines sauberes Gesichtshandtuch' },
  { id: 'purito', label: 'Reisegröße Purito Gel Cream' },
  { id: 'lip', label: 'Lippenpflege' },
]

export const POST_WORKOUT_TIPS = [
  'Schweiß zeitnah sanft mit lauwarmem Wasser abspülen – oder direkt mit dem mixsoon Foam reinigen, wenn du zu Hause bist.',
  'Mit dem sauberen Gesichtshandtuch nur abtupfen, nicht reiben.',
  'Eine dünne Schicht Purito Gel Cream gegen das Spannen.',
  'Heute nach dem Training kein extra Peeling – die Abendroutine bleibt wie geplant.',
  'Kissen & Handtuch frisch halten, Haare aus dem Gesicht.',
]

/** Liegen zwei Trainingstage direkt hintereinander (inkl. So → Mo)? */
export function hasConsecutiveDays(days: number[]): boolean {
  const s = new Set(days)
  return days.some((d) => s.has((d + 1) % 7))
}
