import { type ReactNode, Suspense, lazy, useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { type Day, type Itinerary, type Trip, api } from '../api'
import type { MapPoint } from '../components/MapView'
import { CITY, REASONS, dayLabel, duration, hhmm, placesWord } from '../lib/format'

import MapPlaceholder from '../components/MapPlaceholder'

// карта тяжёлая (~800 КБ) — грузим её, только когда она нужна
const MapView = lazy(() => import('../components/MapView'))

export default function TripPage() {
  const { id } = useParams()
  const tripId = Number(id)
  const [trip, setTrip] = useState<Trip | null>(null)
  const [itinerary, setItinerary] = useState<Itinerary | null>(null)
  const [error, setError] = useState('')
  const [openDay, setOpenDay] = useState<number | null>(null)
  const [rebuilding, setRebuilding] = useState(false)

  useEffect(() => {
    Promise.all([api.trip(tripId), api.itinerary(tripId)])
      .then(([t, it]) => {
        setTrip(t)
        setItinerary(it)
        if (it.days.length === 1) setOpenDay(0)
      })
      .catch((e: Error) => setError(e.message))
  }, [tripId])

  async function rebuild() {
    setRebuilding(true)
    try {
      setItinerary(await api.optimize(tripId))
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setRebuilding(false)
    }
  }

  if (error) {
    return (
      <Shell>
        <p className="rounded-xl bg-red-50 p-4 text-danger">{error}</p>
        <Link to="/" className="mt-4 inline-block font-medium text-brand hover:underline">
          ← На главную
        </Link>
      </Shell>
    )
  }
  if (!trip || !itinerary) {
    return (
      <Shell>
        <p className="text-muted">Загружаем маршрут…</p>
      </Shell>
    )
  }

  const visitedCount = itinerary.days.reduce((n, d) => n + d.stops.filter((s) => s.kind === 'place').length, 0)
  const day = openDay !== null ? itinerary.days[openDay] : null

  return (
    <Shell>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm text-muted">{CITY.name}</p>
          <h1 className="text-3xl font-bold">
            {itinerary.days.length === 1
              ? dayLabel(trip.start_date)
              : `${dayLabel(trip.start_date)} — ${dayLabel(trip.end_date)}`}
          </h1>
          <p className="mt-1 text-muted">
            {placesWord(visitedCount)} из {trip.places.length} · гуляем {hhmm(trip.start_time)}–{hhmm(trip.end_time)}
            {trip.lunch_enabled && ` · обед ${duration(trip.lunch_duration_min)}`}
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={rebuild}
            disabled={rebuilding}
            className="rounded-lg border border-line bg-white px-4 py-2 text-sm font-medium hover:border-brand disabled:opacity-50"
          >
            {rebuilding ? 'Считаем…' : '↻ Перестроить'}
          </button>
          <Link to="/" className="rounded-lg bg-brand px-4 py-2 text-sm font-medium text-white hover:bg-brand-dark">
            Новая поездка
          </Link>
        </div>
      </div>

      <ul className="mt-6 space-y-3">
        {itinerary.days.map((d, i) => (
          <li key={d.id}>
            <DayRow day={d} index={i} active={openDay === i} onClick={() => setOpenDay(openDay === i ? null : i)} />
          </li>
        ))}
      </ul>

      {itinerary.skipped.length > 0 && <SkippedBlock itinerary={itinerary} className="mt-6" />}

      {day && openDay !== null && (
        <DayPanel
          day={day}
          index={openDay}
          itinerary={itinerary}
          onClose={() => setOpenDay(null)}
          onPrev={openDay > 0 ? () => setOpenDay(openDay - 1) : undefined}
          onNext={openDay < itinerary.days.length - 1 ? () => setOpenDay(openDay + 1) : undefined}
        />
      )}
    </Shell>
  )
}

function Shell({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-full bg-surface">
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex max-w-5xl items-center px-4 py-3">
          <Link to="/" className="flex items-center gap-2 font-bold">
            <span className="text-xl">🧩</span> TripPuzzle
          </Link>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-8">{children}</main>
    </div>
  )
}

function DayRow({ day, index, active, onClick }: { day: Day; index: number; active: boolean; onClick: () => void }) {
  const places = day.stops.filter((s) => s.kind === 'place')
  return (
    <button
      onClick={onClick}
      className={`flex w-full items-center gap-4 rounded-2xl border bg-white p-4 text-left transition hover:shadow-md ${
        active ? 'border-brand ring-2 ring-brand/30' : 'border-line'
      }`}
    >
      <div className="flex h-12 w-12 shrink-0 flex-col items-center justify-center rounded-xl bg-brand-soft text-brand-dark">
        <span className="text-[10px] font-semibold uppercase">день</span>
        <span className="text-lg font-bold leading-none">{index + 1}</span>
      </div>
      <div className="min-w-0 flex-1">
        <div className="font-semibold">{dayLabel(day.date)}</div>
        <div className="truncate text-sm text-muted">
          {places.length ? places.map((s) => s.name).join(' → ') : 'Свободный день — ничего не поместилось'}
        </div>
      </div>
      <div className="hidden text-right text-sm sm:block">
        <div className="font-medium">{placesWord(places.length)}</div>
        <div className="text-muted">🚶 {duration(day.total_travel_min)}</div>
      </div>
      <span className="text-xl text-muted">›</span>
    </button>
  )
}

interface PanelProps {
  day: Day
  index: number
  itinerary: Itinerary
  onClose: () => void
  onPrev?: () => void
  onNext?: () => void
}

function DayPanel({ day, index, itinerary, onClose, onPrev, onNext }: PanelProps) {
  const points = useMemo<MapPoint[]>(() => {
    let n = 0
    return day.stops
      .filter((s) => s.kind === 'place' && s.lat !== null && s.lon !== null)
      .map((s) => ({
        lon: s.lon!,
        lat: s.lat!,
        label: String(++n),
        title: s.name ?? '',
        subtitle: `${hhmm(s.start)}–${hhmm(s.departure)}`,
      }))
  }, [day])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <>
      <div className="fixed inset-0 z-30 bg-ink/20 lg:bg-transparent" onClick={onClose} />
      <section
        className="fixed inset-x-0 bottom-0 z-40 flex h-[88vh] flex-col overflow-hidden rounded-t-3xl bg-white shadow-2xl lg:inset-y-0 lg:left-auto lg:right-0 lg:h-full lg:w-1/2 lg:rounded-none"
        aria-label={`День ${index + 1}`}
      >
        <div className="flex items-center gap-2 border-b border-line px-4 py-3">
          <button onClick={onPrev} disabled={!onPrev} className="rounded-lg px-2 py-1 text-lg disabled:opacity-30" aria-label="Предыдущий день">
            ‹
          </button>
          <div className="flex-1 text-center">
            <div className="text-xs font-semibold uppercase text-brand">День {index + 1}</div>
            <div className="font-semibold">{dayLabel(day.date)}</div>
          </div>
          <button onClick={onNext} disabled={!onNext} className="rounded-lg px-2 py-1 text-lg disabled:opacity-30" aria-label="Следующий день">
            ›
          </button>
          <button onClick={onClose} className="ml-2 rounded-lg px-2 py-1 text-xl text-muted hover:text-ink" aria-label="Закрыть">
            ×
          </button>
        </div>

        <div className="h-[42%] shrink-0 border-b border-line">
          <Suspense fallback={<MapPlaceholder />}>
            <MapView points={points} route={day.route} start={itinerary.start_point} />
          </Suspense>
        </div>

        <div className="flex-1 overflow-y-auto px-5 py-4">
          <Schedule day={day} hasStart={Boolean(itinerary.start_point)} />
          {index === itinerary.days.length - 1 && itinerary.skipped.length > 0 && (
            <SkippedBlock itinerary={itinerary} className="mt-6" />
          )}
        </div>
      </section>
    </>
  )
}

function Schedule({ day, hasStart }: { day: Day; hasStart: boolean }) {
  if (!day.stops.length) {
    return <p className="text-muted">В этот день ничего не запланировано.</p>
  }
  let n = 0
  const last = day.stops[day.stops.length - 1]
  return (
    <ol className="relative space-y-1 border-l-2 border-brand-soft pl-6">
      <li className="relative pb-2 text-sm text-muted">
        <Dot className="bg-accent" /> {hhmm(day.start_time)} — {hasStart ? 'выходим из точки старта' : 'начало прогулки'}
      </li>
      {day.stops.map((s) => (
        <li key={s.position}>
          {s.travel_min > 0 && (
            <p className="py-1 text-sm text-muted">🚶 {duration(s.travel_min)} пешком</p>
          )}
          {s.wait_min > 0 && (
            <p className="py-1 text-sm text-muted">
              ⏳ {s.kind === 'lunch' ? 'свободное время' : 'ждём открытия'} {duration(s.wait_min)}
            </p>
          )}
          <div className="relative rounded-xl border border-line bg-white p-3">
            {s.kind === 'lunch' ? <Dot className="bg-accent" /> : <Dot className="bg-brand" label={String(++n)} />}
            <div className="text-sm font-semibold text-brand">
              {hhmm(s.start)}–{hhmm(s.departure)}
            </div>
            <div className="font-semibold">{s.kind === 'lunch' ? '🍽️ Обед' : s.name}</div>
            <div className="text-xs text-muted">{duration(minutesBetween(s.start, s.departure))}</div>
          </div>
        </li>
      ))}
      <li className="relative pt-2 text-sm text-muted">
        <Dot className="bg-slate-300" /> {hhmm(last.departure)} — прогулка окончена
      </li>
    </ol>
  )
}

function Dot({ className, label }: { className: string; label?: string }) {
  return (
    <span
      className={`absolute -left-[35px] flex h-5 w-5 items-center justify-center rounded-full border-2 border-white text-[10px] font-bold text-white ${className}`}
    >
      {label}
    </span>
  )
}

function SkippedBlock({ itinerary, className }: { itinerary: Itinerary; className?: string }) {
  return (
    <div className={`rounded-2xl border border-amber-200 bg-amber-50 p-4 ${className ?? ''}`}>
      <h3 className="font-semibold">⚠️ Не поместилось</h3>
      <ul className="mt-2 space-y-1 text-sm">
        {itinerary.skipped.map((s) => (
          <li key={s.place_id}>
            <b>{s.name}</b> — {REASONS[s.reason] ?? s.reason}
          </li>
        ))}
      </ul>
      <p className="mt-2 text-xs text-muted">
        Попробуйте добавить день, начать раньше или сократить время на других местах.
      </p>
    </div>
  )
}

function minutesBetween(a: string, b: string): number {
  const toMin = (t: string) => Number(t.slice(0, 2)) * 60 + Number(t.slice(3, 5))
  return toMin(b) - toMin(a)
}
