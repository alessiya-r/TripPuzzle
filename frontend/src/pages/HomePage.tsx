import { type FormEvent, type ReactNode, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { CITY, MAX_DAYS, dateRange, dayLabel, parseDate, placesWord, toIsoDate } from '../lib/format'
import { loadSavedTrips } from '../lib/savedTrips'

function tomorrow(): string {
  const d = new Date()
  d.setDate(d.getDate() + 1)
  return toIsoDate(d)
}

export default function HomePage() {
  const navigate = useNavigate()
  const [startDate, setStartDate] = useState(tomorrow)
  const [endDate, setEndDate] = useState(tomorrow)
  const [from, setFrom] = useState('10:00')
  const [to, setTo] = useState('19:00')
  const [error, setError] = useState('')
  const [saved] = useState(loadSavedTrips)

  const days = endDate >= startDate ? dateRange(startDate, endDate).length : 0

  function submit(e: FormEvent) {
    e.preventDefault()
    if (endDate < startDate) return setError('Дата окончания раньше даты начала')
    if (days > MAX_DAYS) return setError(`Поездка — не больше ${MAX_DAYS} дней`)
    if (to <= from) return setError('Прогулка должна заканчиваться позже, чем начинается')
    const params = new URLSearchParams({ start: startDate, end: endDate, from, to })
    navigate(`/plan?${params}`)
  }

  function changeStart(value: string) {
    setStartDate(value)
    if (endDate < value) setEndDate(value)
    setError('')
  }

  return (
    <div className="min-h-full bg-gradient-to-b from-brand-soft via-white to-white">
      <header className="mx-auto flex max-w-6xl items-center gap-2 px-4 py-5">
        <span className="text-2xl">🧩</span>
        <span className="text-lg font-bold tracking-tight">TripPuzzle</span>
      </header>

      <main className="mx-auto max-w-6xl px-4 pb-16 pt-10 sm:pt-20">
        <h1 className="max-w-3xl text-4xl font-extrabold leading-tight tracking-tight sm:text-5xl">
          Спланируй прогулку по городу <span className="text-brand">за минуту</span>
        </h1>
        <p className="mt-4 max-w-2xl text-lg text-muted">
          Выбери места — TripPuzzle сам составит маршрут: учтёт часы работы, дорогу пешком и обед, и разложит всё по
          дням.
        </p>

        <form
          onSubmit={submit}
          className="mt-10 grid gap-px overflow-hidden rounded-2xl bg-line shadow-xl shadow-brand/10 ring-1 ring-line md:grid-cols-[1.3fr_1fr_1fr_1fr_auto]"
        >
          <Field label="Город">
            <select className="w-full bg-transparent font-medium outline-none" defaultValue={CITY.id}>
              <option value={CITY.id}>{CITY.name}</option>
            </select>
          </Field>
          <Field label="Туда">
            <input
              type="date"
              required
              value={startDate}
              min={toIsoDate(new Date())}
              onChange={(e) => changeStart(e.target.value)}
              className="w-full bg-transparent font-medium outline-none"
            />
          </Field>
          <Field label="Обратно">
            <input
              type="date"
              required
              value={endDate}
              min={startDate}
              onChange={(e) => {
                setEndDate(e.target.value)
                setError('')
              }}
              className="w-full bg-transparent font-medium outline-none"
            />
          </Field>
          <Field label="Гуляем">
            <div className="flex items-center gap-1 font-medium">
              <input type="time" required value={from} onChange={(e) => setFrom(e.target.value)} className="bg-transparent outline-none" />
              <span className="text-muted">–</span>
              <input type="time" required value={to} onChange={(e) => setTo(e.target.value)} className="bg-transparent outline-none" />
            </div>
          </Field>
          <button
            type="submit"
            className="bg-accent px-8 py-4 text-lg font-semibold text-ink transition hover:brightness-95 md:py-0"
          >
            Найти
          </button>
        </form>
        <p className="mt-3 h-5 text-sm text-danger">{error}</p>
        {!error && days > 0 && (
          <p className="-mt-5 text-sm text-muted">
            {days === 1 ? dayLabel(startDate) : `${days} дн.: ${dayLabel(startDate)} — ${dayLabel(endDate)}`}
          </p>
        )}

        <section className="mt-16 grid gap-6 sm:grid-cols-3">
          {[
            ['🗺️', 'Выбери места', '25 главных мест Петербурга с часами работы и временем на визит.'],
            ['⚙️', 'Алгоритм посчитает', 'Порядок обхода, время в пути пешком, ожидание открытия и обед.'],
            ['📅', 'Получи расписание', 'Маршрут на карте по дням и список того, что не поместилось.'],
          ].map(([icon, title, text]) => (
            <div key={title} className="rounded-2xl border border-line bg-white p-5">
              <div className="text-2xl">{icon}</div>
              <h3 className="mt-2 font-semibold">{title}</h3>
              <p className="mt-1 text-sm text-muted">{text}</p>
            </div>
          ))}
        </section>

        {saved.length > 0 && (
          <section className="mt-16">
            <h2 className="text-xl font-bold">Мои поездки</h2>
            <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {saved.map((t) => (
                <Link
                  key={t.id}
                  to={`/trips/${t.id}`}
                  className="rounded-xl border border-line bg-white p-4 transition hover:border-brand hover:shadow-md"
                >
                  <div className="font-semibold">
                    {parseDate(t.start_date).toLocaleDateString('ru-RU', { day: 'numeric', month: 'long' })}
                    {t.end_date !== t.start_date &&
                      ` — ${parseDate(t.end_date).toLocaleDateString('ru-RU', { day: 'numeric', month: 'long' })}`}
                  </div>
                  <div className="mt-1 text-sm text-muted">
                    {CITY.name} · {placesWord(t.places)}
                  </div>
                </Link>
              ))}
            </div>
          </section>
        )}
      </main>
    </div>
  )
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block bg-white px-4 py-3">
      <span className="block text-xs font-medium uppercase tracking-wide text-muted">{label}</span>
      <span className="mt-1 block">{children}</span>
    </label>
  )
}
