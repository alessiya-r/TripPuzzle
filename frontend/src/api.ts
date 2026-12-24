// Типы повторяют Pydantic-схемы бэкенда (backend/app/schemas.py)

export interface OpeningHours {
  weekday: number // 0 = понедельник
  open_time: string // "10:30:00"
  close_time: string
}

export interface Place {
  id: number
  name: string
  category: string
  lat: number
  lon: number
  default_duration_min: number
  description: string | null
  image_url: string | null
  image_credit: string | null
  image_source: string | null
  opening_hours: OpeningHours[]
}

export interface StartPoint {
  lat: number
  lon: number
}

export interface TripPlaceIn {
  place_id: number
  duration_min?: number
  is_required: boolean
}

export interface TripCreate {
  city_id: number
  start_date: string // "2026-12-15"
  end_date: string
  start_time: string // "10:00"
  end_time: string
  start_point: StartPoint | null
  lunch_enabled: boolean
  lunch_duration_min: number
  places: TripPlaceIn[]
}

export interface Trip {
  id: number
  city_id: number
  start_date: string
  end_date: string
  start_time: string
  end_time: string
  start_point: StartPoint | null
  lunch_enabled: boolean
  lunch_duration_min: number
  created_at: string
  optimized_at: string | null
  places: { place_id: number; name: string; duration_min: number; is_required: boolean }[]
}

export interface Stop {
  position: number
  kind: 'place' | 'lunch'
  place_id: number | null
  name: string | null
  lat: number | null
  lon: number | null
  arrival: string
  wait_min: number
  start: string
  departure: string
  travel_min: number
}

export interface Day {
  id: number
  date: string
  start_time: string
  end_time: string
  total_travel_min: number
  stops: Stop[]
  route: [number, number][] // [lon, lat]
}

export interface Skipped {
  place_id: number
  name: string
  reason: 'closed' | 'no_time'
}

export interface Itinerary {
  trip_id: number
  optimized_at: string | null
  start_point: StartPoint | null
  days: Day[]
  skipped: Skipped[]
}

export class ApiError extends Error {}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(`/api${path}`, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...init?.headers },
    })
  } catch {
    throw new ApiError('Сервер недоступен. Проверьте, что бэкенд запущен.')
  }
  if (!res.ok) {
    throw new ApiError(await errorMessage(res))
  }
  return res.json() as Promise<T>
}

async function errorMessage(res: Response): Promise<string> {
  try {
    const body = await res.json()
    if (typeof body.detail === 'string') return body.detail
    if (Array.isArray(body.detail) && body.detail[0]?.msg) {
      return String(body.detail[0].msg).replace(/^Value error, /, '')
    }
  } catch {
    // ответ не JSON
  }
  return `Ошибка сервера (${res.status})`
}

export const api = {
  places: () => request<Place[]>('/places'),
  createTrip: (data: TripCreate) =>
    request<Trip>('/trips', { method: 'POST', body: JSON.stringify(data) }),
  trip: (id: number) => request<Trip>(`/trips/${id}`),
  optimize: (id: number) => request<Itinerary>(`/trips/${id}/optimize`, { method: 'POST' }),
  itinerary: (id: number) => request<Itinerary>(`/trips/${id}/itinerary`),
}
