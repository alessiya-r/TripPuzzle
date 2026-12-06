from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.models import City, ItineraryDay, Place, Trip, TripPlace
from app.schemas import StartPoint, TripCreate, TripOut, TripPlaceOut

router = APIRouter(prefix="/api/trips", tags=["trips"])


def to_trip_out(trip: Trip) -> TripOut:
    """Собирает ответ из поездки и её (пока единственного) дня."""
    day = trip.days[0]
    start_point = None
    if day.start_lat is not None and day.start_lon is not None:
        start_point = StartPoint(lat=day.start_lat, lon=day.start_lon)

    return TripOut(
        id=trip.id,
        city_id=trip.city_id,
        date=day.date,
        start_time=day.start_time,
        end_time=day.end_time,
        start_point=start_point,
        lunch_enabled=day.lunch_enabled,
        lunch_duration_min=day.lunch_duration_min,
        created_at=trip.created_at,
        places=[
            TripPlaceOut(
                place_id=tp.place_id,
                name=tp.place.name,
                duration_min=tp.duration_min,
                is_required=tp.is_required,
            )
            for tp in trip.places
        ],
    )


def load_trip(db: Session, trip_id: int) -> Trip:
    stmt = (
        select(Trip)
        .where(Trip.id == trip_id)
        .options(
            selectinload(Trip.days),
            selectinload(Trip.places).selectinload(TripPlace.place),
        )
    )
    trip = db.scalar(stmt)
    if trip is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Поездка не найдена")
    return trip


@router.post("", response_model=TripOut, status_code=status.HTTP_201_CREATED)
def create_trip(data: TripCreate, db: Session = Depends(get_db)):
    if db.get(City, data.city_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Город не найден")

    ids = [p.place_id for p in data.places]
    places = db.scalars(
        select(Place).where(Place.id.in_(ids), Place.city_id == data.city_id)
    ).all()
    places_by_id = {p.id: p for p in places}
    missing = [i for i in ids if i not in places_by_id]
    if missing:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"Места не найдены в этом городе: {missing}",
        )

    trip = Trip(city_id=data.city_id, start_date=data.date, end_date=data.date)
    trip.days.append(
        ItineraryDay(
            date=data.date,
            start_time=data.start_time,
            end_time=data.end_time,
            start_lat=data.start_point.lat if data.start_point else None,
            start_lon=data.start_point.lon if data.start_point else None,
            lunch_enabled=data.lunch_enabled,
            lunch_duration_min=data.lunch_duration_min,
        )
    )
    for p in data.places:
        trip.places.append(
            TripPlace(
                place_id=p.place_id,
                duration_min=p.duration_min or places_by_id[p.place_id].default_duration_min,
                is_required=p.is_required,
            )
        )

    db.add(trip)
    db.commit()
    return to_trip_out(load_trip(db, trip.id))


@router.get("/{trip_id}", response_model=TripOut)
def get_trip(trip_id: int, db: Session = Depends(get_db)):
    return to_trip_out(load_trip(db, trip_id))
