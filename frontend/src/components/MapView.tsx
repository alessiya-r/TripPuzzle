import 'maplibre-gl/dist/maplibre-gl.css'

import {
  type GeoJSONSource,
  LngLatBounds,
  Map as MapLibreMap,
  Marker,
  NavigationControl,
  Popup,
  setWorkerUrl,
} from 'maplibre-gl'
// Воркер карты — отдельный файл. Vite сам его не копирует, поэтому подключаем явно,
// иначе карта не рисует улицы («Worker failed to load»).
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'
import { useEffect, useRef } from 'react'

import type { StartPoint } from '../api'
import { CITY } from '../lib/format'

setWorkerUrl(workerUrl)

// Бесплатные векторные тайлы OpenStreetMap, ключ не нужен
const STYLE_URL = 'https://tiles.openfreemap.org/styles/liberty'

export interface MapPoint {
  lon: number
  lat: number
  label: string
  title: string
  subtitle?: string
  muted?: boolean
}

interface Props {
  points: MapPoint[]
  route?: [number, number][]
  start?: StartPoint | null
  onPickStart?: (p: StartPoint) => void
  className?: string
}

function badge(text: string, muted = false): HTMLElement {
  const el = document.createElement('div')
  el.className = [
    'flex h-7 min-w-7 items-center justify-center rounded-full border-2 border-white px-1.5',
    'text-xs font-semibold text-white shadow-md',
    muted ? 'bg-slate-400' : 'bg-brand',
  ].join(' ')
  el.textContent = text
  return el
}

function startBadge(): HTMLElement {
  const el = document.createElement('div')
  el.className = 'flex h-8 w-8 items-center justify-center rounded-full border-2 border-white bg-accent text-base shadow-md'
  el.textContent = '🏨'
  el.title = 'Точка старта'
  return el
}

export default function MapView({ points, route, start, onPickStart, className }: Props) {
  const container = useRef<HTMLDivElement>(null)
  const map = useRef<MapLibreMap | null>(null)
  const markers = useRef<Marker[]>([])
  const pickRef = useRef(onPickStart)
  const routeRef = useRef(route)

  useEffect(() => {
    pickRef.current = onPickStart
  }, [onPickStart])

  // создаём карту один раз
  useEffect(() => {
    if (!container.current) return
    const m = new MapLibreMap({
      container: container.current,
      style: STYLE_URL,
      center: CITY.center,
      zoom: 12.5,
      attributionControl: { compact: true },
    })
    m.addControl(new NavigationControl({ showCompass: false }), 'top-right')
    m.on('load', () => {
      m.addSource('route', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } })
      m.addLayer({
        id: 'route-casing',
        type: 'line',
        source: 'route',
        layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: { 'line-color': '#ffffff', 'line-width': 7 },
      })
      m.addLayer({
        id: 'route',
        type: 'line',
        source: 'route',
        layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: { 'line-color': '#1f8a7a', 'line-width': 4 },
      })
      setRouteData(m, routeRef.current)
    })
    m.on('click', (e) => pickRef.current?.({ lat: e.lngLat.lat, lon: e.lngLat.lng }))
    map.current = m
    return () => {
      m.remove()
      map.current = null
    }
  }, [])

  // курсор-прицел, когда можно выбрать старт
  useEffect(() => {
    const canvas = map.current?.getCanvas()
    if (canvas) canvas.style.cursor = onPickStart ? 'crosshair' : ''
  }, [onPickStart])

  // маркеры и рамка карты
  useEffect(() => {
    const m = map.current
    if (!m) return
    markers.current.forEach((mk) => mk.remove())
    markers.current = []

    for (const p of points) {
      const popup = new Popup({ offset: 16, closeButton: false }).setHTML(
        `<b>${escapeHtml(p.title)}</b>${p.subtitle ? `<br>${escapeHtml(p.subtitle)}` : ''}`,
      )
      markers.current.push(
        new Marker({ element: badge(p.label, p.muted) }).setLngLat([p.lon, p.lat]).setPopup(popup).addTo(m),
      )
    }
    if (start) {
      markers.current.push(new Marker({ element: startBadge() }).setLngLat([start.lon, start.lat]).addTo(m))
    }

    const coords: [number, number][] = points.map((p) => [p.lon, p.lat])
    if (start) coords.push([start.lon, start.lat])
    if (coords.length === 1) {
      m.easeTo({ center: coords[0], zoom: 14 })
    } else if (coords.length > 1) {
      const bounds = coords.reduce((b, c) => b.extend(c), new LngLatBounds(coords[0], coords[0]))
      m.fitBounds(bounds, { padding: 60, maxZoom: 15, duration: 600 })
    }
  }, [points, start])

  // линия маршрута
  useEffect(() => {
    routeRef.current = route
    if (map.current) setRouteData(map.current, route)
  }, [route])

  return <div ref={container} className={className ?? 'h-full w-full'} />
}

function setRouteData(m: MapLibreMap, route: [number, number][] | undefined) {
  const src = m.getSource('route') as GeoJSONSource | undefined
  if (!src) return // стиль ещё грузится — линия добавится в обработчике load
  src.setData({
    type: 'FeatureCollection',
    features:
      route && route.length > 1
        ? [{ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: route } }]
        : [],
  })
}

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`)
}
