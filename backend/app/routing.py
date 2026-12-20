"""Реальное время пешком и линии маршрута через openrouteservice.

Если ключа нет или сервис недоступен — возвращаемся к расчёту по прямой
(app.optimizer.travel), чтобы приложение работало всегда.
Ответы кешируются в памяти: публичный API ограничен по числу запросов.
"""

import asyncio
import logging
import math
import time

import httpx2

from app.config import settings
from app.optimizer.travel import build_travel_matrix

log = logging.getLogger(__name__)

Coord = tuple[float, float]  # (lat, lon)

TIMEOUT_S = 10
CACHE_TTL_S = 24 * 60 * 60
CACHE_MAX_ITEMS = 500

_cache: dict[tuple, tuple[float, object]] = {}


def _cache_get(key: tuple):
    item = _cache.get(key)
    if item is None:
        return None
    saved_at, value = item
    if time.monotonic() - saved_at > CACHE_TTL_S:
        _cache.pop(key, None)
        return None
    return value


def _cache_put(key: tuple, value: object) -> None:
    if len(_cache) >= CACHE_MAX_ITEMS:
        _cache.pop(next(iter(_cache)))  # самый старый
    _cache[key] = (time.monotonic(), value)


def clear_cache() -> None:
    _cache.clear()


def _lonlat(points: list[Coord]) -> list[list[float]]:
    return [[lon, lat] for lat, lon in points]


def _client(transport: httpx2.AsyncBaseTransport | None = None) -> httpx2.AsyncClient:
    return httpx2.AsyncClient(
        base_url=settings.ors_base_url,
        headers={"Authorization": settings.ors_api_key},
        timeout=TIMEOUT_S,
        transport=transport,
    )


async def fetch_durations(
    points: list[Coord], transport: httpx2.AsyncBaseTransport | None = None
) -> list[list[float | None]] | None:
    """Матрица секунд пешком между всеми точками, или None при ошибке."""
    if not settings.ors_api_key or len(points) < 2:
        return None
    key = ("matrix", tuple(points))
    if (cached := _cache_get(key)) is not None:
        return cached
    try:
        async with _client(transport) as client:
            r = await client.post(
                "/v2/matrix/foot-walking",
                json={"locations": _lonlat(points), "metrics": ["duration"]},
            )
            r.raise_for_status()
            durations = r.json()["durations"]
    except (httpx2.HTTPError, KeyError, ValueError) as e:
        log.warning("openrouteservice matrix failed: %s", e)
        return None
    _cache_put(key, durations)
    return durations


async def fetch_route_line(
    points: list[Coord], transport: httpx2.AsyncBaseTransport | None = None
) -> list[list[float]] | None:
    """Линия маршрута по улицам [[lon, lat], ...] через точки по порядку, или None."""
    if not settings.ors_api_key or len(points) < 2:
        return None
    key = ("route", tuple(points))
    if (cached := _cache_get(key)) is not None:
        return cached
    try:
        async with _client(transport) as client:
            r = await client.post(
                "/v2/directions/foot-walking/geojson",
                json={"coordinates": _lonlat(points)},
            )
            r.raise_for_status()
            line = r.json()["features"][0]["geometry"]["coordinates"]
    except (httpx2.HTTPError, KeyError, IndexError, ValueError) as e:
        log.warning("openrouteservice directions failed: %s", e)
        return None
    _cache_put(key, line)
    return line


async def travel_matrix(
    start: Coord | None, coords: list[Coord], transport: httpx2.AsyncBaseTransport | None = None
) -> tuple[list[list[int]], str]:
    """Матрица минут в формате оптимизатора (0 — старт) и её источник: "ors" или "straight"."""
    fallback = build_travel_matrix(start, coords)
    points = ([start] if start else []) + coords
    durations = await fetch_durations(points, transport)
    if durations is None:
        return fallback, "straight"

    offset = 1 if start else 0
    n = len(coords)
    matrix = [[0] * (n + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        if i == 0 and not start:
            continue  # без точки старта строка 0 — нули
        src = 0 if i == 0 else i - 1 + offset
        for j in range(1, n + 1):
            if i == j:
                continue
            seconds = durations[src][j - 1 + offset]
            matrix[i][j] = math.ceil(seconds / 60) if seconds is not None else fallback[i][j]
    return matrix, "ors"


async def route_lines(
    day_points: list[list[Coord]], transport: httpx2.AsyncBaseTransport | None = None
) -> list[list[list[float]] | None]:
    """Линии маршрута для нескольких дней — запросы идут параллельно."""
    return await asyncio.gather(*(fetch_route_line(p, transport) for p in day_points))
