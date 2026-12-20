"""Планирование поездки на несколько дней.

1. Дни обрабатываются по порядку. Для каждого дня выбираем кандидатов:
   только места, открытые в этот день, не больше равной доли от оставшихся
   (чтобы дни были загружены равномерно). Кандидаты — ближайшие друг к другу,
   начиная с «затравки»: обязательного места или самого удалённого от остальных.
   Так места одного района попадают в один день.
2. Для дня запускаем точный solve_day.
3. Что не поместилось — переходит на следующие дни.
4. Локальный поиск: переносим места между днями и меняем местами,
   если это добавляет места или сокращает ходьбу.
5. Оставшееся в конце попадает в «пропущенные» с причиной.
"""

import math
import time

from app.optimizer.models import (
    DaySpec,
    Lunch,
    OptimizeInput,
    OptimizeResult,
    PlaceInput,
    Skipped,
    TripPlaceSpec,
    TripResult,
)
from app.optimizer.schedule import can_visit_at_all
from app.optimizer.solver import MAX_EXACT_PLACES, solve_day

REQUIRED_BONUS_MIN = 30  # обязательные места «ближе» на полчаса при выборе кандидатов


def _day_place(spec: TripPlaceSpec, day: DaySpec) -> PlaceInput:
    return PlaceInput(
        id=spec.id,
        duration_min=spec.duration_min,
        required=spec.required,
        hours=spec.hours_by_weekday.get(day.weekday, ()),
    )


def _pick_candidates(
    remaining: list[int],
    places: list[TripPlaceSpec],
    day: DaySpec,
    travel: list[list[int]],
    quota: int,
) -> list[int]:
    open_today = [i for i in remaining if can_visit_at_all(_day_place(places[i], day), day.day_start, day.day_end)]
    limit = min(quota, MAX_EXACT_PLACES)
    if len(open_today) <= limit:
        return open_today

    def dist(a: int, b: int) -> int:
        return travel[a + 1][b + 1]

    required = [i for i in open_today if places[i].required]
    if required:
        seed = required[0]
    else:
        seed = max(open_today, key=lambda i: sum(dist(i, j) for j in open_today))

    def closeness(i: int) -> int:
        return dist(seed, i) - (REQUIRED_BONUS_MIN if places[i].required else 0)

    return sorted(open_today, key=lambda i: (i != seed, closeness(i)))[:limit]


def _score(results: list[OptimizeResult], required_ids: set[int]) -> tuple[int, int, int, int]:
    """Качество всей поездки — в том же порядке важности, что и у solve_day."""
    visited = [s.place_id for r in results for s in r.stops if s.kind == "place"]
    lunches = sum(1 for r in results if any(s.kind == "lunch" for s in r.stops))
    travel = sum(r.total_travel_min for r in results)
    return (sum(1 for v in visited if v in required_ids), lunches, len(visited), -travel)


def plan_trip(
    places: list[TripPlaceSpec],
    days: list[DaySpec],
    travel_min: list[list[int]],
    lunch: Lunch | None = None,
    time_budget_s: float = 2.0,
) -> TripResult:
    """travel_min: индекс 0 — точка старта, i + 1 — places[i]. Точка старта общая для всех дней.

    Сначала жадно раскладываем места по дням, затем улучшаем раскладку
    локальным поиском: переносим места между днями и меняем их местами,
    пока это даёт больше мест или меньше ходьбы (и пока есть время).
    """
    index_by_id = {p.id: i for i, p in enumerate(places)}
    required_ids = {p.id for p in places if p.required}
    cache: dict[tuple[int, frozenset[int]], OptimizeResult] = {}

    def solve(d: int, members: frozenset[int]) -> OptimizeResult:
        key = (d, members)
        if key not in cache:
            day = days[d]
            order = sorted(members)
            idx = [0] + [c + 1 for c in order]
            cache[key] = solve_day(
                OptimizeInput(
                    day_start=day.day_start,
                    day_end=day.day_end,
                    places=[_day_place(places[c], day) for c in order],
                    travel_min=[[travel_min[a][b] for b in idx] for a in idx],
                    lunch=lunch,
                )
            )
        return cache[key]

    def visited(result: OptimizeResult) -> frozenset[int]:
        return frozenset(index_by_id[s.place_id] for s in result.stops if s.kind == "place")

    # 1. жадная раскладка
    remaining = list(range(len(places)))
    assign: list[frozenset[int]] = []
    for day_index, day in enumerate(days):
        days_left = len(days) - day_index
        quota = math.ceil(len(remaining) / days_left) if remaining else 0
        candidates = frozenset(_pick_candidates(remaining, places, day, travel_min, quota))
        got = visited(solve(day_index, candidates))
        assign.append(got)
        remaining = [i for i in remaining if i not in got]

    results = [solve(d, a) for d, a in enumerate(assign)]
    best = _score(results, required_ids)

    # 2. локальный поиск
    deadline = time.monotonic() + time_budget_s
    improved = len(days) > 1 or remaining
    while improved and time.monotonic() < deadline:
        improved = False
        where = {i: d for d, members in enumerate(assign) for i in members}

        moves: list[dict[int, frozenset[int]]] = []
        for i in range(len(places)):
            src = where.get(i)
            for d in range(len(days)):
                if d == src or len(assign[d]) >= MAX_EXACT_PLACES:
                    continue
                change = {d: assign[d] | {i}}
                if src is not None:
                    change[src] = assign[src] - {i}
                moves.append(change)
        for a in range(len(days)):
            for b in range(a + 1, len(days)):
                for i in assign[a]:
                    for j in assign[b]:
                        moves.append({a: assign[a] - {i} | {j}, b: assign[b] - {j} | {i}})

        for change in moves:
            if time.monotonic() >= deadline:
                break
            trial = [solve(d, change[d]) if d in change else results[d] for d in range(len(days))]
            score = _score(trial, required_ids)
            if score > best:
                best, results = score, trial
                assign = [visited(r) for r in results]
                improved = True
                break

    # 3. что так и не поместилось
    scheduled = set().union(*assign) if assign else set()
    skipped = []
    for i, p in enumerate(places):
        if i in scheduled:
            continue
        open_some_day = any(can_visit_at_all(_day_place(p, d), d.day_start, d.day_end) for d in days)
        skipped.append(Skipped(p.id, "no_time" if open_some_day else "closed"))

    day_results = [OptimizeResult(stops=r.stops, skipped=[], total_travel_min=r.total_travel_min) for r in results]
    return TripResult(days=day_results, skipped=skipped)
