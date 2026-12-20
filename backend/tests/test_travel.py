import pytest

from app.optimizer.travel import build_travel_matrix, haversine_km, walk_minutes

HERMITAGE = (59.9398, 30.3146)
ISAAC = (59.9341, 30.3061)


def test_haversine_one_degree_latitude():
    # 1 градус широты ≈ 111.2 км
    assert haversine_km(0, 0, 1, 0) == pytest.approx(111.2, abs=0.1)


def test_haversine_same_point():
    assert haversine_km(*HERMITAGE, *HERMITAGE) == 0


def test_haversine_is_symmetric():
    assert haversine_km(*HERMITAGE, *ISAAC) == pytest.approx(haversine_km(*ISAAC, *HERMITAGE))


def test_walk_minutes():
    # 4.5 км по прямой → 5.85 км пешком → 78 минут
    assert walk_minutes(4.5) == 78
    assert walk_minutes(0) == 0


def test_build_travel_matrix_without_start():
    matrix = build_travel_matrix(None, [HERMITAGE, ISAAC])
    assert matrix[0] == [0, 0, 0]
    assert matrix[1][1] == 0
    assert matrix[1][2] == matrix[2][1] > 0


def test_build_travel_matrix_with_start():
    matrix = build_travel_matrix((59.93, 30.31), [HERMITAGE, ISAAC])
    assert matrix[0][0] == 0
    assert matrix[0][1] > 0 and matrix[0][2] > 0
    # в точку старта не возвращаемся
    assert matrix[1][0] == 0 and matrix[2][0] == 0
