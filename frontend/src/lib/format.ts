export const CITY = { id: 1, name: 'Санкт-Петербург', center: [30.3141, 59.9386] as [number, number] }

export const MAX_DAYS = 7
export const MAX_PLACES_PER_DAY = 10

export const WEEKDAYS_SHORT = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']

export const CATEGORIES: Record<string, { label: string; icon: string; tint: string }> = {
  museum: { label: 'Музей', icon: '🏛️', tint: 'from-amber-100 to-orange-50' },
  cathedral: { label: 'Собор', icon: '⛪', tint: 'from-sky-100 to-indigo-50' },
  square: { label: 'Площадь', icon: '🏙️', tint: 'from-slate-100 to-zinc-50' },
  monument: { label: 'Памятник', icon: '🗿', tint: 'from-stone-100 to-neutral-50' },
  landmark: { label: 'Достопримечательность', icon: '📍', tint: 'from-rose-100 to-pink-50' },
  street: { label: 'Улица', icon: '🚶', tint: 'from-violet-100 to-purple-50' },
  shop: { label: 'Магазин', icon: '🛍️', tint: 'from-yellow-100 to-amber-50' },
  park: { label: 'Парк', icon: '🌳', tint: 'from-emerald-100 to-green-50' },
  fortress: { label: 'Крепость', icon: '🏰', tint: 'from-orange-100 to-red-50' },
  viewpoint: { label: 'Вид', icon: '🌅', tint: 'from-cyan-100 to-sky-50' },
  monastery: { label: 'Монастырь', icon: '🔔', tint: 'from-teal-100 to-emerald-50' },
}

export const REASONS: Record<string, string> = {
  closed: 'закрыто в выбранные дни',
  no_time: 'не хватило времени',
}

export function category(key: string) {
  return CATEGORIES[key] ?? { label: key, icon: '📍', tint: 'from-slate-100 to-white' }
}

/** "10:30:00" → "10:30" */
export function hhmm(t: string): string {
  return t.slice(0, 5)
}

export function duration(min: number): string {
  const h = Math.floor(min / 60)
  const m = min % 60
  if (!h) return `${m} мин`
  return m ? `${h} ч ${m} мин` : `${h} ч`
}

/** Дата "2026-12-15" без сдвигов часового пояса */
export function parseDate(iso: string): Date {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y, m - 1, d)
}

export function toIsoDate(d: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

/** 0 = понедельник, как на бэкенде */
export function weekday(iso: string): number {
  return (parseDate(iso).getDay() + 6) % 7
}

export function dayLabel(iso: string): string {
  const d = parseDate(iso)
  const date = d.toLocaleDateString('ru-RU', { day: 'numeric', month: 'long' })
  return `${WEEKDAYS_SHORT[weekday(iso)]}, ${date}`
}

export function dateRange(startIso: string, endIso: string): string[] {
  const days: string[] = []
  const d = parseDate(startIso)
  const end = parseDate(endIso)
  while (d <= end && days.length < 31) {
    days.push(toIsoDate(d))
    d.setDate(d.getDate() + 1)
  }
  return days
}

export function plural(n: number, one: string, few: string, many: string): string {
  const mod10 = n % 10
  const mod100 = n % 100
  if (mod10 === 1 && mod100 !== 11) return one
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return few
  return many
}

export function placesWord(n: number): string {
  return `${n} ${plural(n, 'место', 'места', 'мест')}`
}

/** Часы работы на конкретный день недели: "11:00–18:00" или "выходной" */
export function hoursOn(hours: { weekday: number; open_time: string; close_time: string }[], day: number) {
  const today = hours.filter((h) => h.weekday === day)
  if (!today.length) return 'выходной'
  if (today.length === 1 && hhmm(today[0].open_time) === '00:00' && hhmm(today[0].close_time) === '23:59') {
    return 'круглосуточно'
  }
  return today.map((h) => `${hhmm(h.open_time)}–${hhmm(h.close_time)}`).join(', ')
}
