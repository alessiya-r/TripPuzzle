"""Расчёт расписания для заданного порядка посещения.

Все времена — минуты от полуночи. Индекс места i в OptimizeInput.places
соответствует индексу i + 1 в матрице travel_min (0 — точка старта).
"""

from app.optimizer.models import Lunch, OptimizeInput, PlaceInput, Stop

LUNCH = -1  # маркер обеда в порядке посещения


def fit_visit(arrival: int, place: PlaceInput, day_end: int) -> int | None:
    """Самое раннее время начала визита, если успеваем; иначе None.

    Визит должен целиком поместиться в один интервал работы места
    и закончиться до конца прогулки. Если пришли раньше открытия — ждём.
    """
    for open_, close in sorted(place.hours):
        start = max(arrival, open_)
        if start + place.duration_min <= min(close, day_end):
            return start
    return None


def fit_lunch(arrival: int, lunch: Lunch, day_end: int) -> int | None:
    """Самое раннее время начала обеда внутри окна, иначе None."""
    start = max(arrival, lunch.window_start)
    if start + lunch.duration_min <= min(lunch.window_end, day_end):
        return start
    return None


def can_visit_at_all(place: PlaceInput, day_start: int, day_end: int) -> bool:
    """Помещается ли место в этот день хотя бы само по себе."""
    return fit_visit(day_start, place, day_end) is not None


def build_schedule(inp: OptimizeInput, order: list[int]) -> tuple[list[Stop], int] | None:
    """Расписание для порядка order (индексы мест или LUNCH).

    Возвращает (остановки, суммарное время в пути) или None,
    если порядок нарушает часы работы, окно обеда или конец дня.
    """
    stops: list[Stop] = []
    t = inp.day_start
    loc = 0
    total_travel = 0

    for node in order:
        if node == LUNCH:
            if inp.lunch is None:
                return None
            start = fit_lunch(t, inp.lunch, inp.day_end)
            if start is None:
                return None
            end = start + inp.lunch.duration_min
            stops.append(Stop("lunch", None, t, start - t, start, end, 0))
            t = end
            continue

        place = inp.places[node]
        travel = inp.travel_min[loc][node + 1]
        arrival = t + travel
        start = fit_visit(arrival, place, inp.day_end)
        if start is None:
            return None
        end = start + place.duration_min
        stops.append(Stop("place", place.id, arrival, start - arrival, start, end, travel))
        total_travel += travel
        t = end
        loc = node + 1

    return stops, total_travel
