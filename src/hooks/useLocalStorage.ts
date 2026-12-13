import { useCallback, useEffect, useRef, useState } from 'react'

export const STORAGE_PREFIX = 'glow.'
const SYNC_EVENT = 'glow-storage-sync'
export const STORAGE_ERROR_EVENT = 'glow-storage-error'

function readRaw(key: string): string | null {
  try {
    return window.localStorage.getItem(key)
  } catch {
    return null
  }
}

function parse<T>(raw: string | null, fallback: T): T {
  if (raw == null) return fallback
  try {
    return JSON.parse(raw) as T
  } catch {
    return fallback
  }
}

/**
 * useState, das seinen Wert als JSON im localStorage hält.
 * Mehrere Komponenten mit demselben Schlüssel bleiben synchron
 * (auch über Browser-Tabs hinweg).
 */
export function useLocalStorage<T>(key: string, initialValue: T) {
  const initialRef = useRef(initialValue)
  const lastRaw = useRef<string | null>(null)

  const [value, setValue] = useState<T>(() => {
    const raw = readRaw(key)
    lastRaw.current = raw
    return parse(raw, initialRef.current)
  })

  // Schreiben, sobald sich der Wert ändert
  useEffect(() => {
    const raw = JSON.stringify(value)
    if (raw === lastRaw.current) return
    lastRaw.current = raw
    try {
      window.localStorage.setItem(key, raw)
    } catch (err) {
      console.warn('localStorage voll oder blockiert', err)
      window.dispatchEvent(new CustomEvent(STORAGE_ERROR_EVENT, { detail: key }))
    }
    window.dispatchEvent(new CustomEvent(SYNC_EVENT, { detail: key }))
  }, [key, value])

  // Änderungen von anderen Hook-Instanzen / Tabs übernehmen
  useEffect(() => {
    const sync = () => {
      const raw = readRaw(key)
      if (raw === lastRaw.current) return
      lastRaw.current = raw
      setValue(parse(raw, initialRef.current))
    }
    const onCustom = (e: Event) => {
      const detail = (e as CustomEvent<string | null>).detail
      if (detail === key || detail === null) sync()
    }
    const onStorage = (e: StorageEvent) => {
      if (e.key === key || e.key === null) sync()
    }
    window.addEventListener(SYNC_EVENT, onCustom)
    window.addEventListener('storage', onStorage)
    return () => {
      window.removeEventListener(SYNC_EVENT, onCustom)
      window.removeEventListener('storage', onStorage)
    }
  }, [key])

  const update = useCallback((next: T | ((prev: T) => T)) => {
    setValue((prev) => (typeof next === 'function' ? (next as (p: T) => T)(prev) : next))
  }, [])

  return [value, update] as const
}

/** Alle App-Daten als Objekt (für Export). */
export function exportAllData(): Record<string, unknown> {
  const out: Record<string, unknown> = {}
  for (let i = 0; i < window.localStorage.length; i++) {
    const k = window.localStorage.key(i)
    if (!k || !k.startsWith(STORAGE_PREFIX)) continue
    out[k] = parse(window.localStorage.getItem(k), null)
  }
  return out
}

/** Löscht alle App-Daten und informiert alle Hooks. */
export function resetAllData() {
  const keys: string[] = []
  for (let i = 0; i < window.localStorage.length; i++) {
    const k = window.localStorage.key(i)
    if (k && k.startsWith(STORAGE_PREFIX)) keys.push(k)
  }
  keys.forEach((k) => window.localStorage.removeItem(k))
  window.dispatchEvent(new CustomEvent(SYNC_EVENT, { detail: null }))
}

export function storageUsageKb(): number {
  let chars = 0
  for (let i = 0; i < window.localStorage.length; i++) {
    const k = window.localStorage.key(i)
    if (!k || !k.startsWith(STORAGE_PREFIX)) continue
    chars += k.length + (window.localStorage.getItem(k)?.length ?? 0)
  }
  return Math.round((chars * 2) / 1024)
}
