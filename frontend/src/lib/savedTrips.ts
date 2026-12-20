// Авторизации пока нет, поэтому «мои поездки» запоминаем в браузере
const KEY = 'trippuzzle:trips'

export interface SavedTrip {
  id: number
  start_date: string
  end_date: string
  places: number
}

export function loadSavedTrips(): SavedTrip[] {
  try {
    const raw = localStorage.getItem(KEY)
    return raw ? (JSON.parse(raw) as SavedTrip[]) : []
  } catch {
    return []
  }
}

export function saveTrip(trip: SavedTrip): void {
  try {
    const rest = loadSavedTrips().filter((t) => t.id !== trip.id)
    localStorage.setItem(KEY, JSON.stringify([trip, ...rest].slice(0, 20)))
  } catch {
    // приватный режим браузера — просто не запоминаем
  }
}
