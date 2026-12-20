import itertools
import random

import pytest

from app.optimizer.models import Lunch, OptimizeInput, PlaceInput
from app.optimizer.schedule import LUNCH, build_schedule
from app.optimizer.solver import solve_day

ALL_DAY = ((0, 24 * 60 - 1),)


def h(hh: int, mm: int = 0) -> int:
    return hh * 60 + mm


def place(id_, duration=60, required=False, hours=ALL_DAY):
    return PlaceInput(id=id_, duration_min=duration, required=required, hours=hours)


def uniform_matrix(n: int, minutes: int) -> list[list[int]]:
    """Старт без точки (строка 0 — нули), между местами — одинаково."""
    m = [[0] * (n + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, n + 1):
            if i != j:
                m[i][j] = minutes
    return m


def visited(result):
    return [s.place_id for s in result.stops if s.kind == "place"]


# ---------- build_schedule ----------


def test_schedule_waits_for_opening():
    inp = OptimizeInput(h(10), h(19), [place(1, hours=((h(11), h(18)),))], uniform_matrix(1, 0))
    stops, _ = build_schedule(inp, [0])
    assert stops[0].arrival == h(10)
    assert stops[0].wait_min == 60
    assert stops[0].start == h(11)
    assert stops[0].departure == h(12)


def test_schedule_uses_second_interval_after_break():
    # перерыв 13–14: двухчасовой визит в 12:00 не помещается в утро
    hours = ((h(10), h(13)), (h(14), h(18)))
    inp = OptimizeInput(h(12), h(19), [place(1, duration=120, hours=hours)], uniform_matrix(1, 0))
    stops, _ = build_schedule(inp, [0])
    assert stops[0].start == h(14)


def test_schedule_rejects_visit_after_closing():
    inp = OptimizeInput(h(17), h(19), [place(1, duration=90, hours=((h(10), h(18)),))], uniform_matrix(1, 0))
    assert build_schedule(inp, [0]) is None


def test_schedule_lunch_waits_for_window():
    inp = OptimizeInput(h(10), h(19), [place(1)], uniform_matrix(1, 0), Lunch())
    stops, _ = build_schedule(inp, [0, LUNCH])
    lunch = stops[1]
    assert lunch.kind == "lunch"
    assert lunch.start == h(13)
    assert lunch.wait_min == h(13) - h(11)


# ---------- solve_day ----------


def test_everything_fits():
    inp = OptimizeInput(h(10), h(19), [place(1), place(2), place(3)], uniform_matrix(3, 10))
    result = solve_day(inp)
    assert sorted(visited(result)) == [1, 2, 3]
    assert result.skipped == []
    assert result.total_travel_min == 20


def test_closed_place_is_skipped_with_reason():
    inp = OptimizeInput(h(10), h(19), [place(1), place(2, hours=())], uniform_matrix(2, 10))
    result = solve_day(inp)
    assert visited(result) == [1]
    assert [(s.place_id, s.reason) for s in result.skipped] == [(2, "closed")]


def test_not_enough_time_reason():
    # 3 места по 3 часа в 6-часовом дне: одно не влезет
    places = [place(i, duration=180) for i in (1, 2, 3)]
    result = solve_day(OptimizeInput(h(10), h(16), places, uniform_matrix(3, 0)))
    assert len(visited(result)) == 2
    assert result.skipped[0].reason == "no_time"


def test_required_place_beats_two_optional():
    # день 4 часа: либо обязательное (3ч), либо два необязательных (по 2ч)
    places = [place(1, duration=120), place(2, duration=120), place(3, duration=180, required=True)]
    result = solve_day(OptimizeInput(h(10), h(14), places, uniform_matrix(3, 0)))
    assert visited(result) == [3]


def test_order_respects_opening_hours():
    # место 1 открыто только вечером, место 2 — только утром
    places = [place(1, hours=((h(16), h(18)),)), place(2, hours=((h(10), h(12)),))]
    result = solve_day(OptimizeInput(h(10), h(18), places, uniform_matrix(2, 15)))
    assert visited(result) == [2, 1]


def test_minimizes_travel():
    # 3 точки на прямой: 1 — 2 — 3. Лучший обход без возврата: 1,2,3 или 3,2,1
    m = [
        [0, 0, 0, 0],
        [0, 0, 10, 20],
        [0, 10, 0, 10],
        [0, 20, 10, 0],
    ]
    result = solve_day(OptimizeInput(h(10), h(19), [place(1), place(2), place(3)], m))
    assert visited(result) in ([1, 2, 3], [3, 2, 1])
    assert result.total_travel_min == 20


def test_start_point_is_used():
    # старт рядом с местом 2
    m = [
        [0, 30, 1],
        [0, 0, 10],
        [0, 10, 0],
    ]
    result = solve_day(OptimizeInput(h(10), h(19), [place(1), place(2)], m))
    assert visited(result) == [2, 1]
    assert result.stops[0].travel_min == 1


def test_lunch_is_inside_window():
    inp = OptimizeInput(h(10), h(19), [place(i) for i in (1, 2, 3, 4)], uniform_matrix(4, 10), Lunch())
    result = solve_day(inp)
    lunches = [s for s in result.stops if s.kind == "lunch"]
    assert len(lunches) == 1
    assert h(13) <= lunches[0].start and lunches[0].departure <= h(15)


def test_lunch_skipped_when_day_misses_window():
    inp = OptimizeInput(h(16), h(19), [place(1)], uniform_matrix(1, 0), Lunch())
    result = solve_day(inp)
    assert [s.kind for s in result.stops] == ["place"]


def test_empty_input():
    result = solve_day(OptimizeInput(h(10), h(19), [], [[0]]))
    assert result.stops == [] and result.skipped == []


def test_too_many_places():
    places = [place(i) for i in range(13)]
    with pytest.raises(ValueError):
        solve_day(OptimizeInput(h(10), h(19), places, uniform_matrix(13, 5)))


# ---------- сверка с полным перебором ----------


def brute_force_best(inp: OptimizeInput):
    n = len(inp.places)
    best = None
    for k in range(n + 1):
        for subset in itertools.permutations(range(n), k):
            res = build_schedule(inp, list(subset))
            if res is None:
                continue
            stops, travel = res
            ids = {inp.places[i].id for i in subset}
            req = sum(1 for p in inp.places if p.required and p.id in ids)
            key = (req, len(ids) - req, -travel, -(stops[-1].departure if stops else inp.day_start))
            if best is None or key > best:
                best = key
    return best


@pytest.mark.parametrize("seed", range(25))
def test_matches_brute_force(seed):
    rng = random.Random(seed)
    n = rng.randint(1, 6)
    places = []
    for i in range(n):
        open_ = h(rng.randint(8, 14))
        close = open_ + rng.randint(2, 8) * 60
        places.append(place(i + 1, duration=rng.choice([30, 60, 90, 120]),
                            required=rng.random() < 0.3, hours=((open_, close),)))
    m = [[0] * (n + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(1, n + 1):
            if i != j:
                m[i][j] = rng.randint(5, 40)
    inp = OptimizeInput(h(10), h(18), places, m)

    result = solve_day(inp)
    ids = set(visited(result))
    req = sum(1 for p in places if p.required and p.id in ids)
    end = result.stops[-1].departure if result.stops else inp.day_start
    got = (req, len(ids) - req, -result.total_travel_min, -end)
    assert got == brute_force_best(inp)
