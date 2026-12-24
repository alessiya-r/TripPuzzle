from pathlib import Path


def trip_payload(**overrides):
    payload = {
        "city_id": 1,
        "start_date": "2026-12-15",  # вторник
        "end_date": "2026-12-15",
        "start_time": "10:00",
        "end_time": "19:00",
        "lunch_enabled": True,
        "places": [
            {"place_id": 1, "is_required": True},  # Эрмитаж
            {"place_id": 3},  # Исаакиевский собор
            {"place_id": 7},  # Спас на Крови
        ],
    }
    payload.update(overrides)
    return payload


def test_list_places(client):
    r = client.get("/api/places")
    assert r.status_code == 200
    places = r.json()
    assert len(places) == 25
    assert places[0]["name"] == "Эрмитаж"
    assert places[0]["opening_hours"]


def test_every_place_has_photo_with_credit(client):
    photos = Path(__file__).parents[2] / "frontend" / "public"
    for place in client.get("/api/places").json():
        assert place["image_url"].startswith("/places/"), place["name"]
        assert place["image_credit"] and place["image_source"], place["name"]
        assert (photos / place["image_url"].lstrip("/")).is_file(), place["name"]


def test_create_and_get_trip(client):
    r = client.post("/api/trips", json=trip_payload())
    assert r.status_code == 201
    trip = r.json()
    assert trip["places"][0]["duration_min"] == 180  # из каталога
    assert trip["optimized_at"] is None
    assert client.get(f"/api/trips/{trip['id']}").json()["id"] == trip["id"]


def test_trip_not_found(client):
    assert client.get("/api/trips/999").status_code == 404
    assert client.post("/api/trips/999/optimize").status_code == 404


def test_validation_errors(client):
    assert client.post("/api/trips", json=trip_payload(start_time="19:00", end_time="10:00")).status_code == 422
    assert client.post("/api/trips", json=trip_payload(end_date="2026-12-01")).status_code == 422
    assert client.post("/api/trips", json=trip_payload(end_date="2026-12-31")).status_code == 422  # > 7 дней
    assert client.post("/api/trips", json=trip_payload(places=[{"place_id": 999}])).status_code == 422
    assert client.post("/api/trips", json=trip_payload(city_id=42)).status_code == 404


def test_optimize_single_day(client):
    trip_id = client.post("/api/trips", json=trip_payload()).json()["id"]
    r = client.post(f"/api/trips/{trip_id}/optimize")
    assert r.status_code == 200
    it = r.json()
    assert it["optimized_at"] is not None
    assert len(it["days"]) == 1
    kinds = [s["kind"] for s in it["days"][0]["stops"]]
    assert kinds.count("place") == 3
    assert kinds.count("lunch") == 1
    assert it["skipped"] == []
    # Эрмитаж открывается в 11:00 — раньше начать нельзя
    hermitage = next(s for s in it["days"][0]["stops"] if s["place_id"] == 1)
    assert hermitage["start"] >= "11:00"
    # результат сохранён
    assert client.get(f"/api/trips/{trip_id}/itinerary").json() == it


def test_closed_place_reported(client):
    # понедельник: Эрмитаж закрыт
    payload = trip_payload(start_date="2026-12-14", end_date="2026-12-14")
    trip_id = client.post("/api/trips", json=payload).json()["id"]
    it = client.post(f"/api/trips/{trip_id}/optimize").json()
    assert it["skipped"] == [{"place_id": 1, "name": "Эрмитаж", "reason": "closed"}]


def test_multi_day_trip(client):
    places = [{"place_id": i} for i in range(1, 13)]
    payload = trip_payload(start_date="2026-12-15", end_date="2026-12-16", places=places)
    trip_id = client.post("/api/trips", json=payload).json()["id"]
    it = client.post(f"/api/trips/{trip_id}/optimize").json()
    assert [d["date"] for d in it["days"]] == ["2026-12-15", "2026-12-16"]
    visited = [s["place_id"] for d in it["days"] for s in d["stops"] if s["kind"] == "place"]
    assert len(visited) == len(set(visited))
    assert len(visited) + len(it["skipped"]) == 12
    assert all(d["stops"] for d in it["days"])


def test_reoptimize_replaces_result(client):
    trip_id = client.post("/api/trips", json=trip_payload()).json()["id"]
    first = client.post(f"/api/trips/{trip_id}/optimize").json()
    second = client.post(f"/api/trips/{trip_id}/optimize").json()
    assert len(second["days"][0]["stops"]) == len(first["days"][0]["stops"])


def test_route_line_includes_start_point(client):
    payload = trip_payload(start_point={"lat": 59.93, "lon": 30.31})
    trip_id = client.post("/api/trips", json=payload).json()["id"]
    day = client.post(f"/api/trips/{trip_id}/optimize").json()["days"][0]
    assert day["route"][0] == [30.31, 59.93]
    assert len(day["route"]) == 4  # старт + 3 места
