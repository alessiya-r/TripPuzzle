from app.optimizer.models import DaySpec, Lunch, TripPlaceSpec
from app.optimizer.planner import plan_trip

EVERY_DAY = {d: ((10 * 60, 20 * 60),) for d in range(7)}


def spec(id_, duration=60, required=False, hours=None):
    return TripPlaceSpec(id_, duration, required, EVERY_DAY if hours is None else hours)


def matrix(n, minutes=10):
    m = [[0] * (n + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, n + 1):
            if i != j:
                m[i][j] = minutes
    return m


def day(weekday=0, start=10 * 60, end=19 * 60):
    return DaySpec(weekday, start, end)


def ids(day_result):
    return [s.place_id for s in day_result.stops if s.kind == "place"]


def test_single_day_same_as_solver():
    result = plan_trip([spec(1), spec(2), spec(3)], [day()], matrix(3))
    assert sorted(ids(result.days[0])) == [1, 2, 3]
    assert result.skipped == []


def test_places_spread_over_days():
    places = [spec(i) for i in range(1, 7)]
    result = plan_trip(places, [day(0), day(1), day(2)], matrix(6))
    counts = [len(ids(d)) for d in result.days]
    assert counts == [2, 2, 2]
    all_ids = sorted(i for d in result.days for i in ids(d))
    assert all_ids == [1, 2, 3, 4, 5, 6]


def test_place_goes_to_day_when_it_is_open():
    # место 2 открыто только во вторник (1)
    tuesday_only = {1: ((10 * 60, 18 * 60),)}
    result = plan_trip([spec(1), spec(2, hours=tuesday_only)], [day(0), day(1)], matrix(2))
    assert 2 in ids(result.days[1])
    assert 2 not in ids(result.days[0])


def test_closed_on_all_days():
    result = plan_trip([spec(1), spec(2, hours={})], [day(0), day(1)], matrix(2))
    assert [(s.place_id, s.reason) for s in result.skipped] == [(2, "closed")]


def test_leftover_moves_to_next_day():
    # по 4 часа, в день помещается только 2
    places = [spec(i, duration=240, hours={d: ((0, 24 * 60 - 1),) for d in range(7)}) for i in (1, 2, 3)]
    result = plan_trip(places, [day(0, end=19 * 60), day(1, end=19 * 60)], matrix(3, 0))
    total = sum(len(ids(d)) for d in result.days)
    assert total == 3
    assert result.skipped == []


def test_nearby_places_grouped_in_one_day():
    # два кластера: {1,2} рядом друг с другом, {3,4} рядом друг с другом, кластеры далеко
    far, near = 60, 5
    m = [[0] * 5 for _ in range(5)]
    for i in range(1, 5):
        for j in range(1, 5):
            if i != j:
                same = (i <= 2) == (j <= 2)
                m[i][j] = near if same else far
    result = plan_trip([spec(i) for i in (1, 2, 3, 4)], [day(0), day(1)], m)
    groups = [set(ids(d)) for d in result.days]
    assert sorted(map(sorted, groups)) == [[1, 2], [3, 4]]


def test_lunch_every_day():
    result = plan_trip([spec(1), spec(2), spec(3), spec(4)], [day(0), day(1)], matrix(4), Lunch())
    for d in result.days:
        assert sum(1 for s in d.stops if s.kind == "lunch") == 1
