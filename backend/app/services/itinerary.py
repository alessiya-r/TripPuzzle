"""Связка API ↔ оптимизатор: собрать задачу из БД, решить, сохранить результат."""

from datetime import datetime, time

from app.models import ItineraryStop, SkippedPlace, Trip
from app.optimizer.models import DaySpec, Lunch, TripPlaceSpec, TripResult
from app.optimizer.planner import plan_trip
from app.optimizer.timeutils import to_minutes
from app.schemas import DayOut, ItineraryOut, SkippedOut, StartPoint, StopOut

Coord = tuple[float, float]  # (lat, lon)


def minutes_to_time(m: int) -> time:
    m = min(m, 24 * 60 - 1)
    return time(m // 60, m % 60)


def start_point(trip: Trip) -> Coord | None:
    day = trip.days[0]
    if day.start_lat is None or day.start_lon is None:
        return None
    return (day.start_lat, day.start_lon)


def trip_coords(trip: Trip) -> list[Coord]:
    return [(tp.place.lat, tp.place.lon) for tp in trip.places]


def build_problem(trip: Trip) -> tuple[list[TripPlaceSpec], list[DaySpec], Lunch | None]:
    specs = []
    for tp in trip.places:
        hours: dict[int, list[tuple[int, int]]] = {}
        for h in tp.place.opening_hours:
            hours.setdefault(h.weekday, []).append((to_minutes(h.open_time), to_minutes(h.close_time)))
        specs.append(
            TripPlaceSpec(
                id=tp.place_id,
                duration_min=tp.duration_min,
                required=tp.is_required,
                hours_by_weekday={d: tuple(sorted(v)) for d, v in hours.items()},
            )
        )

    days = [DaySpec(d.date.weekday(), to_minutes(d.start_time), to_minutes(d.end_time)) for d in trip.days]
    first = trip.days[0]
    lunch = Lunch(duration_min=first.lunch_duration_min) if first.lunch_enabled else None
    return specs, days, lunch


def solve(trip: Trip, travel_matrix: list[list[int]]) -> TripResult:
    specs, days, lunch = build_problem(trip)
    return plan_trip(specs, days, travel_matrix, lunch)


def day_points(trip: Trip, result: TripResult) -> list[list[Coord]]:
    """Точки маршрута каждого дня по порядку: старт (если есть) и посещённые места."""
    start = start_point(trip)
    coord_by_id = {tp.place_id: (tp.place.lat, tp.place.lon) for tp in trip.places}
    points = []
    for day_result in result.days:
        visited = [coord_by_id[s.place_id] for s in day_result.stops if s.kind == "place"]
        points.append(([start] if start and visited else []) + visited)
    return points


def save_result(
    trip: Trip, result: TripResult, route_lines: list[list[list[float]] | None] | None = None
) -> None:
    lines = route_lines or [None] * len(result.days)
    for day, day_result, line in zip(trip.days, result.days, lines, strict=True):
        day.route_geometry = line
        day.stops.clear()
        for position, s in enumerate(day_result.stops):
            day.stops.append(
                ItineraryStop(
                    position=position,
                    kind=s.kind,
                    place_id=s.place_id,
                    arrival=minutes_to_time(s.arrival),
                    wait_min=s.wait_min,
                    departure=minutes_to_time(s.departure),
                    travel_min=s.travel_min,
                )
            )
    trip.skipped.clear()
    trip.skipped.extend(SkippedPlace(place_id=s.place_id, reason=s.reason) for s in result.skipped)
    trip.optimized_at = datetime.now()


def to_itinerary_out(trip: Trip) -> ItineraryOut:
    start = start_point(trip)
    days = []
    for day in trip.days:
        stops = []
        for s in day.stops:
            place = s.place
            start_min = to_minutes(s.arrival) + s.wait_min
            stops.append(
                StopOut(
                    position=s.position,
                    kind=s.kind,
                    place_id=s.place_id,
                    name=place.name if place else None,
                    lat=place.lat if place else None,
                    lon=place.lon if place else None,
                    arrival=s.arrival,
                    wait_min=s.wait_min,
                    start=minutes_to_time(start_min),
                    departure=s.departure,
                    travel_min=s.travel_min,
                )
            )
        route = day.route_geometry or straight_route(start, stops)
        days.append(
            DayOut(
                id=day.id,
                date=day.date,
                start_time=day.start_time,
                end_time=day.end_time,
                total_travel_min=sum(s.travel_min for s in stops),
                stops=stops,
                route=route,
            )
        )
    return ItineraryOut(
        trip_id=trip.id,
        optimized_at=trip.optimized_at,
        start_point=StartPoint(lat=start[0], lon=start[1]) if start else None,
        days=days,
        skipped=[SkippedOut(place_id=s.place_id, name=s.place.name, reason=s.reason) for s in trip.skipped],
    )


def straight_route(start: Coord | None, stops: list[StopOut]) -> list[list[float]]:
    """Линия маршрута по прямой: [[lon, lat], ...] — формат GeoJSON."""
    points = [[start[1], start[0]]] if start and any(s.kind == "place" for s in stops) else []
    points += [[s.lon, s.lat] for s in stops if s.kind == "place"]
    return points
