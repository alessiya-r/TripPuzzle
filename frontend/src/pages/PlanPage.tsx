import { type ReactNode, Suspense, lazy, useEffect, useMemo, useState } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'

import { type Place, type StartPoint, api } from '../api'
import {
  CATEGORIES,
  WEEKDAYS_SHORT,
  CITY,
  MAX_DAYS,
  MAX_PLACES_PER_DAY,
  category,
  dateRange,
  dayLabel,
  duration,
  hoursOn,
  placesWord,
  weekday,
} from '../lib/format'
import { saveTrip } from '../lib/savedTrips'

import MapPlaceholder from '../components/MapPlaceholder'

// карта тяжёлая (~800 КБ) — грузим её, только когда она нужна
const MapView = lazy(() => import('../components/MapView'))

interface Choice {
  duration: number
  required: boolean
}

const DURATIONS = [15, 20, 30, 45, 60, 90, 120, 150, 180, 240]
const TIME_RE = /^\d{2}:\d{2}$/
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/

export default function PlanPage() {
  const [params] = useSearchParams()
  const start = params.get('start') ?? ''
  const end = params.get('end') ?? ''
  const from = params.get('from') ?? ''
  const to = params.get('to') ?? ''
  const valid = DATE_RE.test(start) && DATE_RE.test(end) && end >= start && TIME_RE.test(from) && TIME_RE.test(to) && to > from
  const days = useMemo(() => (valid ? dateRange(start, end) : []), [valid, start, end])

  if (!valid || days.length > MAX_DAYS) return <Navigate to="/" replace />
  return <Planner start={start} end={end} from={from} to={to} days={days} />
}

function Planner({ start, end, from, to, days }: { start: string; end: string; from: string; to: string; days: string[] }) {
  const navigate = useNavigate()
  const [places, setPlaces] = useState<Place[] | null>(null)
  const [loadError, setLoadError] = useState('')
  const [chosen, setChosen] = useState<Map<number, Choice>>(new Map())
  const [filter, setFilter] = useState<string | null>(null)
  const [startPoint, setStartPoint] = useState<StartPoint | null>(null)
  const [picking, setPicking] = useState(false)
  const [lunch, setLunch] = useState(true)
  const [lunchMin, setLunchMin] = useState(60)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    api
      .places()
      .then(setPlaces)
      .catch((e: Error) => setLoadError(e.message))
  }, [])

  const weekdays = useMemo(() => days.map(weekday), [days])
  const maxPlaces = days.length * MAX_PLACES_PER_DAY
  const categories = useMemo(() => [...new Set((places ?? []).map((p) => p.category))], [places])
  const visible = (places ?? []).filter((p) => !filter || p.category === filter)
  const selected = (places ?? []).filter((p) => chosen.has(p.id))
  // useMemo: новый массив на каждый рендер заставлял бы карту заново подгонять рамку
  const selectedPoints = useMemo(
    () =>
      (places ?? [])
        .filter((p) => chosen.has(p.id))
        .map((p, i) => ({ lon: p.lon, lat: p.lat, label: String(i + 1), title: p.name, muted: true })),
    [places, chosen],
  )

  function toggle(p: Place) {
    setError('')
    setChosen((prev) => {
      const next = new Map(prev)
      if (next.has(p.id)) next.delete(p.id)
      else if (next.size < maxPlaces) next.set(p.id, { duration: p.default_duration_min, required: false })
      return next
    })
  }

  function update(id: number, patch: Partial<Choice>) {
    setChosen((prev) => {
      const next = new Map(prev)
      const cur = next.get(id)
      if (cur) next.set(id, { ...cur, ...patch })
      return next
    })
  }

  async function build() {
    if (!chosen.size) return setError('Выберите хотя бы одно место')
    setBusy(true)
    setError('')
    try {
      const trip = await api.createTrip({
        city_id: CITY.id,
        start_date: start,
        end_date: end,
        start_time: from,
        end_time: to,
        start_point: startPoint,
        lunch_enabled: lunch,
        lunch_duration_min: lunchMin,
        places: [...chosen].map(([place_id, c]) => ({
          place_id,
          duration_min: c.duration,
          is_required: c.required,
        })),
      })
      await api.optimize(trip.id)
      saveTrip({ id: trip.id, start_date: start, end_date: end, places: chosen.size })
      navigate(`/trips/${trip.id}`)
    } catch (e) {
      setError((e as Error).message)
      setBusy(false)
    }
  }

  return (
    <div className="min-h-full bg-surface">
      <header className="sticky top-0 z-20 border-b border-line bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3">
          <Link to="/" className="flex items-center gap-2 font-bold">
            <span className="text-xl">🧩</span> TripPuzzle
          </Link>
          <span className="text-sm text-muted">
            {CITY.name} · {days.length === 1 ? dayLabel(start) : `${dayLabel(start)} — ${dayLabel(end)}`} · {from}–{to}
          </span>
          <Link to="/" className="ml-auto text-sm font-medium text-brand hover:underline">
            Изменить
          </Link>
        </div>
      </header>

      <div className="mx-auto grid max-w-7xl gap-6 px-4 py-6 lg:grid-cols-[1fr_380px]">
        <main>
          <h1 className="text-2xl font-bold">Что хотите посмотреть?</h1>
          <p className="mt-1 text-muted">
            Выберите до {placesWord(maxPlaces)} ({MAX_PLACES_PER_DAY} на день). Отметьте ★ то, что обязательно.
          </p>

          <div className="mt-4 flex flex-wrap gap-2">
            <Chip active={!filter} onClick={() => setFilter(null)}>
              Все
            </Chip>
            {categories.map((c) => (
              <Chip key={c} active={filter === c} onClick={() => setFilter(c)}>
                {CATEGORIES[c]?.icon} {category(c).label}
              </Chip>
            ))}
          </div>

          {loadError && <p className="mt-6 rounded-xl bg-red-50 p-4 text-danger">{loadError}</p>}
          {!places && !loadError && <p className="mt-6 text-muted">Загружаем места…</p>}

          <div className="mt-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {visible.map((p) => (
              <PlaceCard
                key={p.id}
                place={p}
                weekdays={weekdays}
                choice={chosen.get(p.id)}
                disabled={!chosen.has(p.id) && chosen.size >= maxPlaces}
                onToggle={() => toggle(p)}
                onChange={(patch) => update(p.id, patch)}
              />
            ))}
          </div>
        </main>

        <aside className="lg:sticky lg:top-20 lg:self-start">
          <div className="space-y-5 rounded-2xl border border-line bg-white p-5 shadow-sm">
            <section>
              <h2 className="font-semibold">Ваши дни</h2>
              <ul className="mt-2 space-y-1.5">
                {days.map((d, i) => (
                  <li key={d} className="flex items-center justify-between rounded-lg bg-surface px-3 py-2 text-sm">
                    <span>
                      <span className="mr-2 font-semibold text-brand">День {i + 1}</span>
                      {dayLabel(d)}
                    </span>
                    <span className="text-muted">
                      {from}–{to}
                    </span>
                  </li>
                ))}
              </ul>
              <p className="mt-2 text-sm text-muted">
                {selected.length
                  ? days.length > 1
                    ? `Выбрано ${placesWord(selected.length)} — алгоритм сам распределит их по дням.`
                    : `Выбрано ${placesWord(selected.length)}.`
                  : 'Пока ничего не выбрано.'}
              </p>
              {selected.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {selected.map((p) => (
                    <button
                      key={p.id}
                      onClick={() => toggle(p)}
                      className="rounded-full bg-brand-soft px-2.5 py-1 text-xs font-medium text-brand-dark hover:bg-red-50 hover:text-danger"
                      title="Убрать"
                    >
                      {chosen.get(p.id)?.required && '★ '}
                      {p.name} ×
                    </button>
                  ))}
                </div>
              )}
            </section>

            <section>
              <div className="flex items-center justify-between">
                <h2 className="font-semibold">Откуда начинаем</h2>
                {startPoint && (
                  <button onClick={() => setStartPoint(null)} className="text-sm text-muted hover:text-danger">
                    Сбросить
                  </button>
                )}
              </div>
              <p className="mt-1 text-sm text-muted">
                {startPoint ? 'Точка старта выбрана 🏨' : 'Не выбрано — маршрут начнётся с первого места.'}
              </p>
              <button
                onClick={() => setPicking((v) => !v)}
                className="mt-2 w-full rounded-lg border border-line px-3 py-2 text-sm font-medium hover:border-brand"
              >
                {picking ? 'Скрыть карту' : startPoint ? 'Изменить на карте' : 'Указать на карте'}
              </button>
              {picking && (
                <div className="mt-2 overflow-hidden rounded-xl border border-line">
                  <Suspense fallback={<MapPlaceholder className="h-64" />}>
                    <MapView
                      className="h-64 w-full"
                      points={selectedPoints}
                      start={startPoint}
                      onPickStart={setStartPoint}
                    />
                  </Suspense>
                  <p className="bg-surface px-3 py-1.5 text-xs text-muted">Нажмите на карту, где вы будете утром</p>
                </div>
              )}
            </section>

            <section>
              <label className="flex items-center justify-between gap-3">
                <span>
                  <span className="font-semibold">Обед</span>
                  <span className="block text-sm text-muted">между 13:00 и 15:00</span>
                </span>
                <input
                  type="checkbox"
                  checked={lunch}
                  onChange={(e) => setLunch(e.target.checked)}
                  className="h-5 w-5 accent-[var(--color-brand)]"
                />
              </label>
              {lunch && (
                <select
                  value={lunchMin}
                  onChange={(e) => setLunchMin(Number(e.target.value))}
                  className="mt-2 w-full rounded-lg border border-line bg-white px-3 py-2 text-sm"
                >
                  {[30, 45, 60, 90].map((m) => (
                    <option key={m} value={m}>
                      {duration(m)}
                    </option>
                  ))}
                </select>
              )}
            </section>

            <button
              onClick={build}
              disabled={busy || !chosen.size}
              className="w-full rounded-xl bg-brand px-4 py-3.5 text-lg font-semibold text-white transition hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-50"
            >
              {busy ? 'Строим маршрут…' : 'Построить маршрут'}
            </button>
            {error && <p className="text-sm text-danger">{error}</p>}
          </div>
        </aside>
      </div>
    </div>
  )
}

function Chip({ active, onClick, children }: { active: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button
      onClick={onClick}
      className={`rounded-full border px-3 py-1.5 text-sm font-medium transition ${
        active ? 'border-brand bg-brand text-white' : 'border-line bg-white hover:border-brand'
      }`}
    >
      {children}
    </button>
  )
}

interface CardProps {
  place: Place
  weekdays: number[]
  choice: Choice | undefined
  disabled: boolean
  onToggle: () => void
  onChange: (patch: Partial<Choice>) => void
}

function PlaceCard({ place, weekdays, choice, disabled, onToggle, onChange }: CardProps) {
  const cat = category(place.category)
  const closedAllDays = weekdays.every((d) => hoursOn(place.opening_hours, d) === 'выходной')
  const durations = [...new Set([...DURATIONS, place.default_duration_min])].sort((a, b) => a - b)
  const selected = Boolean(choice)
  const [photoFailed, setPhotoFailed] = useState(false)

  return (
    <article
      className={`flex flex-col overflow-hidden rounded-2xl border bg-white transition ${
        selected ? 'border-brand ring-2 ring-brand/30' : 'border-line hover:shadow-md'
      } ${disabled ? 'opacity-60' : ''}`}
    >
      <div className="relative">
        <button
          onClick={onToggle}
          disabled={disabled}
          className={`relative flex h-36 w-full items-center justify-center overflow-hidden bg-gradient-to-br text-5xl ${cat.tint}`}
          aria-label={selected ? `Убрать ${place.name}` : `Добавить ${place.name}`}
        >
          {place.image_url && !photoFailed ? (
            <img
              src={place.image_url}
              alt={place.name}
              loading="lazy"
              onError={() => setPhotoFailed(true)}
              className="absolute inset-0 h-full w-full object-cover"
            />
          ) : (
            <span>{cat.icon}</span>
          )}
          <span
            className={`absolute right-3 top-3 flex h-7 w-7 items-center justify-center rounded-full border-2 text-sm font-bold ${
              selected ? 'border-brand bg-brand text-white' : 'border-white bg-white/70 text-transparent'
            }`}
          >
            ✓
          </span>
          <span className="absolute bottom-2 left-3 rounded-full bg-white/80 px-2 py-0.5 text-xs font-medium text-ink">
            {cat.label}
          </span>
        </button>
        {place.image_url && !photoFailed && place.image_credit && (
          <a
            href={place.image_source ?? undefined}
            target="_blank"
            rel="noreferrer"
            title={`Фото: ${place.image_credit}`}
            className="absolute bottom-2 right-2 rounded-full bg-black/45 px-1.5 text-[10px] leading-4 text-white/90 hover:bg-black/70"
          >
            ©
          </a>
        )}
      </div>

      <div className="flex flex-1 flex-col p-4">
        <h3 className="font-semibold leading-snug">{place.name}</h3>
        <p className="mt-1 line-clamp-2 text-sm text-muted">{place.description}</p>
        <p className={`mt-2 text-xs ${closedAllDays ? 'font-medium text-danger' : 'text-muted'}`}>
          🕒{' '}
          {closedAllDays
            ? 'Закрыто в выбранные дни'
            : weekdays.length === 1
              ? hoursOn(place.opening_hours, weekdays[0])
              : [...new Set(weekdays)]
                  .map((d) => `${WEEKDAYS_SHORT[d]} ${hoursOn(place.opening_hours, d)}`)
                  .join(' · ')}
        </p>

        <div className="mt-auto pt-3">
          {selected && choice ? (
            <div className="flex items-center gap-2">
              <select
                value={choice.duration}
                onChange={(e) => onChange({ duration: Number(e.target.value) })}
                className="flex-1 rounded-lg border border-line bg-white px-2 py-1.5 text-sm"
                aria-label="Длительность визита"
              >
                {durations.map((m) => (
                  <option key={m} value={m}>
                    ⏱ {duration(m)}
                  </option>
                ))}
              </select>
              <button
                onClick={() => onChange({ required: !choice.required })}
                className={`rounded-lg border px-2.5 py-1.5 text-sm font-medium ${
                  choice.required ? 'border-accent bg-accent/20 text-ink' : 'border-line text-muted hover:border-accent'
                }`}
                title="Обязательно посетить"
              >
                {choice.required ? '★ обязательно' : '☆'}
              </button>
            </div>
          ) : (
            <button
              onClick={onToggle}
              disabled={disabled}
              className="w-full rounded-lg border border-line py-1.5 text-sm font-medium hover:border-brand hover:text-brand disabled:hover:border-line disabled:hover:text-ink"
            >
              ⏱ {duration(place.default_duration_min)} · Добавить
            </button>
          )}
        </div>
      </div>
    </article>
  )
}
