import asyncio
import json

import httpx2
import pytest

from app import routing
from app.config import settings
from app.optimizer.travel import build_travel_matrix

A = (59.9398, 30.3146)
B = (59.9341, 30.3061)
C = (59.9400, 30.3289)


@pytest.fixture(autouse=True)
def ors_key(monkeypatch):
    monkeypatch.setattr(settings, "ors_api_key", "test-key")
    routing.clear_cache()
    yield
    routing.clear_cache()


def transport(handler, calls=None):
    def wrapped(request: httpx2.Request) -> httpx2.Response:
        if calls is not None:
            calls.append(request)
        return handler(request)

    return httpx2.MockTransport(wrapped)


def matrix_response(durations):
    return lambda request: httpx2.Response(200, json={"durations": durations})


def run(coro):
    return asyncio.run(coro)


def test_matrix_from_ors_without_start():
    durations = [[0, 600, 1210], [590, 0, 300], [1200, 310, 0]]
    calls = []
    m, source = run(routing.travel_matrix(None, [A, B, C], transport(matrix_response(durations), calls)))
    assert source == "ors"
    assert m[0] == [0, 0, 0, 0]
    assert m[1][2] == 10 and m[1][3] == 21 and m[2][1] == 10
    body = json.loads(calls[0].content)
    assert body["locations"][0] == [A[1], A[0]]  # ORS ждёт [lon, lat]
    assert calls[0].headers["Authorization"] == "test-key"


def test_matrix_from_ors_with_start():
    start = (59.93, 30.31)
    durations = [[0, 120, 240], [100, 0, 600], [200, 600, 0]]
    m, _ = run(routing.travel_matrix(start, [A, B], transport(matrix_response(durations))))
    assert m[0] == [0, 2, 4]
    assert m[1][2] == 10
    assert m[1][0] == 0  # обратно в старт не ходим


def test_unroutable_pair_falls_back_to_straight_line():
    durations = [[0, None], [None, 0]]
    m, source = run(routing.travel_matrix(None, [A, B], transport(matrix_response(durations))))
    assert source == "ors"
    assert m == build_travel_matrix(None, [A, B])


def test_server_error_falls_back():
    m, source = run(routing.travel_matrix(None, [A, B], transport(lambda r: httpx2.Response(503))))
    assert source == "straight"
    assert m == build_travel_matrix(None, [A, B])


def test_no_key_means_no_requests(monkeypatch):
    monkeypatch.setattr(settings, "ors_api_key", "")
    calls = []
    _, source = run(routing.travel_matrix(None, [A, B], transport(matrix_response([[0]]), calls)))
    assert source == "straight"
    assert calls == []


def test_matrix_is_cached():
    calls = []
    t = transport(matrix_response([[0, 60], [60, 0]]), calls)
    run(routing.travel_matrix(None, [A, B], t))
    run(routing.travel_matrix(None, [A, B], t))
    assert len(calls) == 1


def test_route_lines_parallel_and_parsed():
    line = [[30.31, 59.93], [30.32, 59.94]]
    geo = {"features": [{"geometry": {"coordinates": line}}]}
    calls = []
    t = transport(lambda r: httpx2.Response(200, json=geo), calls)
    lines = run(routing.route_lines([[A, B], [B, C], [A]], t))
    assert lines[0] == line and lines[1] == line
    assert lines[2] is None  # одна точка — линии нет
    assert len(calls) == 2


def test_route_line_bad_response():
    t = transport(lambda r: httpx2.Response(200, json={"oops": 1}))
    assert run(routing.fetch_route_line([A, B], t)) is None
