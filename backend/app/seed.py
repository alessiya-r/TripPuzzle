import json
from datetime import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import City, OpeningHours, Place

DATA_FILE = Path(__file__).parent / "data" / "places_spb.json"
PHOTOS_URL = "/places/"  # фото лежат во frontend/public/places


def build_hours(item: dict) -> list[OpeningHours]:
    if item.get("always_open"):
        return [
            OpeningHours(weekday=day, open_time=time(0, 0), close_time=time(23, 59))
            for day in range(7)
        ]
    return [
        OpeningHours(
            weekday=day,
            open_time=time.fromisoformat(h["open"]),
            close_time=time.fromisoformat(h["close"]),
        )
        for h in item["hours"]
        for day in h["days"]
    ]


def photo_fields(item: dict) -> dict:
    image = item.get("image")
    if not image:
        return {"image_url": None, "image_credit": None, "image_source": None}
    return {
        "image_url": PHOTOS_URL + image["file"],
        "image_credit": image.get("credit"),
        "image_source": image.get("source"),
    }


def sync_photos(session: Session, city: City, items: list[dict]) -> None:
    """Обновляет фото у уже загруженных мест (сопоставляем по названию)."""
    by_name = {item["name"]: item for item in items}
    for place in city.places:
        item = by_name.get(place.name)
        if item:
            for field, value in photo_fields(item).items():
                setattr(place, field, value)
    session.commit()


def seed_catalog(session: Session) -> int:
    """Загружает каталог в базу. Возвращает число добавленных мест (0 — уже загружен)."""
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    existing = session.scalar(select(City).where(City.name == data["city"]))
    if existing:
        sync_photos(session, existing, data["places"])
        return 0

    city = City(name=data["city"])
    for item in data["places"]:
        city.places.append(
            Place(
                name=item["name"],
                category=item["category"],
                lat=item["lat"],
                lon=item["lon"],
                default_duration_min=item["default_duration_min"],
                description=item.get("description"),
                **photo_fields(item),
                opening_hours=build_hours(item),
            )
        )
    session.add(city)
    session.commit()
    return len(city.places)


def seed() -> None:
    with SessionLocal() as session:
        added = seed_catalog(session)
    print(f"Загружено мест: {added}" if added else "Каталог уже загружен, обновил фото")


if __name__ == "__main__":
    seed()
