"""Поиск лучшего маршрута на один день.

Точный алгоритм — динамическое программирование по подмножествам
(как в задаче коммивояжёра, алгоритм Хелда — Карпа), расширенное
временными окнами.

Состояние: (какие места уже посещены, где мы сейчас стоим).
Для каждого состояния храним только недоминируемые варианты:
вариант A лучше B, если A закончил не позже И прошёл не больше.
Всё, что можно сделать после B, можно сделать и после A
(раньше прийти не вредно — можно подождать), поэтому B отбрасываем.

Цель, по убыванию важности:
1. максимум обязательных мест;
2. обед, если он включён;
3. максимум остальных мест;
4. минимум времени в пути;
5. закончить пораньше.
"""

from dataclasses import dataclass

from app.optimizer.models import OptimizeInput, OptimizeResult, Skipped
from app.optimizer.schedule import LUNCH, build_schedule, can_visit_at_all, fit_lunch, fit_visit

MAX_EXACT_PLACES = 12


@dataclass(slots=True)
class _Label:
    time: int
    travel: int
    node: int | None  # что посетили последним (None — старт)
    parent: "_Label | None"


def _dominated(new: _Label, front: list[_Label]) -> bool:
    return any(o.time <= new.time and o.travel <= new.travel for o in front)


def _insert(front: list[_Label], new: _Label) -> bool:
    if _dominated(new, front):
        return False
    front[:] = [o for o in front if not (new.time <= o.time and new.travel <= o.travel)]
    front.append(new)
    return True


def _order(label: _Label) -> list[int]:
    nodes = []
    while label.parent is not None:
        nodes.append(label.node)
        label = label.parent
    return nodes[::-1]


def solve_day(inp: OptimizeInput) -> OptimizeResult:
    places = inp.places
    n = len(places)
    if n > MAX_EXACT_PLACES:
        raise ValueError(f"Не больше {MAX_EXACT_PLACES} мест на день")

    lunch_bit = 1 << n if inp.lunch is not None else 0
    required_mask = sum(1 << i for i, p in enumerate(places) if p.required)

    # states[mask][loc] -> парето-фронт вариантов
    start = _Label(time=inp.day_start, travel=0, node=None, parent=None)
    states: dict[int, dict[int, list[_Label]]] = {0: {0: [start]}}
    by_size: list[set[int]] = [set() for _ in range(n + 2)]
    by_size[0].add(0)

    for size in range(n + 1):
        for mask in by_size[size]:
            for loc, front in states[mask].items():
                for label in front:
                    # следующее место
                    for i in range(n):
                        bit = 1 << i
                        if mask & bit:
                            continue
                        travel = inp.travel_min[loc][i + 1]
                        begin = fit_visit(label.time + travel, places[i], inp.day_end)
                        if begin is None:
                            continue
                        new = _Label(begin + places[i].duration_min, label.travel + travel, i, label)
                        new_mask = mask | bit
                        bucket = states.setdefault(new_mask, {}).setdefault(i + 1, [])
                        if _insert(bucket, new):
                            by_size[size + 1].add(new_mask)
                    # обед (место не меняется)
                    if lunch_bit and not mask & lunch_bit:
                        begin = fit_lunch(label.time, inp.lunch, inp.day_end)
                        if begin is not None:
                            new = _Label(begin + inp.lunch.duration_min, label.travel, LUNCH, label)
                            new_mask = mask | lunch_bit
                            bucket = states.setdefault(new_mask, {}).setdefault(loc, [])
                            if _insert(bucket, new):
                                by_size[size + 1].add(new_mask)

    def score(mask: int, label: _Label) -> tuple:
        places_mask = mask & ~lunch_bit
        return (
            (places_mask & required_mask).bit_count(),
            bool(mask & lunch_bit),
            (places_mask & ~required_mask).bit_count(),
            -label.travel,
            -label.time,
        )

    best_mask, best_label = 0, start
    best_score = score(0, start)
    for mask, by_loc in states.items():
        for front in by_loc.values():
            for label in front:
                s = score(mask, label)
                if s > best_score:
                    best_mask, best_label, best_score = mask, label, s

    schedule = build_schedule(inp, _order(best_label))
    assert schedule is not None  # порядок получен из допустимых шагов
    stops, total_travel = schedule

    skipped = [
        Skipped(
            p.id,
            "no_time" if can_visit_at_all(p, inp.day_start, inp.day_end) else "closed",
        )
        for i, p in enumerate(places)
        if not best_mask & (1 << i)
    ]
    return OptimizeResult(stops=stops, skipped=skipped, total_travel_min=total_travel)
