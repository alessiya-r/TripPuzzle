"""Планирование поездки на несколько дней.

1. Дни обрабатываются по порядку. Для каждого дня выбираем кандидатов:
   только места, открытые в этот день, не больше равной доли от оставшихся
   (чтобы дни были загружены равномерно). Кандидаты — ближайшие друг к другу,
   начиная с «затравки»: обязательного места или самого удалённого от остальных.
   Так места одного района попадают в один день.
2. Для дня запускаем точный solve_day.
3. Что не поместилось — переходит на следующие дни.
4. Оставшееся в конце попадает в «пропущенные» с причиной.
"""

import math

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


def plan_trip(
    places: list[TripPlaceSpec],
    days: list[DaySpec],
    travel_min: list[list[int]],
    lunch: Lunch | None = None,
) -> TripResult:
    """travel_min: индекс 0 — точка старта, i + 1 — places[i]. Точка старта общая для всех дней."""
    remaining = list(range(len(places)))
    day_results: list[OptimizeResult] = []

    for day_index, day in enumerate(days):
        days_left = len(days) - day_index
        quota = math.ceil(len(remaining) / days_left) if remaining else 0
        candidates = _pick_candidates(remaining, places, day, travel_min, quota)

        idx = [0] + [c + 1 for c in candidates]
        sub_matrix = [[travel_min[a][b] for b in idx] for a in idx]
        result = solve_day(
            OptimizeInput(
                day_start=day.day_start,
                day_end=day.day_end,
                places=[_day_place(places[c], day) for c in candidates],
                travel_min=sub_matrix,
                lunch=lunch,
            )
        )

        visited = {s.place_id for s in result.stops if s.kind == "place"}
        remaining = [i for i in remaining if places[i].id not in visited]
        day_results.append(OptimizeResult(stops=result.stops, skipped=[], total_travel_min=result.total_travel_min))

    skipped = []
    for i in remaining:
        open_some_day = any(
            can_visit_at_all(_day_place(places[i], d), d.day_start, d.day_end) for d in days
        )
        skipped.append(Skipped(places[i].id, "no_time" if open_some_day else "closed"))

    return TripResult(days=day_results, skipped=skipped)
