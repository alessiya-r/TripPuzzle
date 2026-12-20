from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import routing
from app.db import get_db
from app.models import City, ItineraryDay, ItineraryStop, Place, SkippedPlace, Trip, TripPlace
from app.schemas import ItineraryOut, StartPoint, TripCreate, TripOut, TripPlaceOut
from app.services import itinerary

router = APIRouter(prefix="/api/trips", tags=["trips"])


def to_trip_out(trip: Trip) -> TripOut:
    first = trip.days[0]
    start = itinerary.start_point(trip)
    return TripOut(
        id=trip.id,
        city_id=trip.city_id,
        start_date=trip.start_date,
        end_date=trip.end_date,
        start_time=first.start_time,
        end_time=first.end_time,
        start_point=StartPoint(lat=start[0], lon=start[1]) if start else None,
        lunch_enabled=first.lunch_enabled,
        lunch_duration_min=first.lunch_duration_min,
        created_at=trip.created_at,
        optimized_at=trip.optimized_at,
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
            selectinload(Trip.days).selectinload(ItineraryDay.stops).selectinload(ItineraryStop.place),
            selectinload(Trip.places).selectinload(TripPlace.place).selectinload(Place.opening_hours),
            selectinload(Trip.skipped).selectinload(SkippedPlace.place),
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
    places = db.scalars(select(Place).where(Place.id.in_(ids), Place.city_id == data.city_id)).all()
    places_by_id = {p.id: p for p in places}
    missing = [i for i in ids if i not in places_by_id]
    if missing:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"Места не найдены в этом городе: {missing}",
        )

    trip = Trip(city_id=data.city_id, start_date=data.start_date, end_date=data.end_date)
    n_days = (data.end_date - data.start_date).days + 1
    for offset in range(n_days):
        trip.days.append(
            ItineraryDay(
                date=data.start_date + timedelta(days=offset),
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


@router.post("/{trip_id}/optimize", response_model=ItineraryOut)
async def optimize_trip(trip_id: int, db: Session = Depends(get_db)):
    # Работа с БД и сам расчёт — синхронные, поэтому уходят в пул потоков;
    # сетевые запросы к openrouteservice — асинхронные и не блокируют сервер.
    trip = await run_in_threadpool(load_trip, db, trip_id)
    matrix, _source = await routing.travel_matrix(itinerary.start_point(trip), itinerary.trip_coords(trip))
    result = await run_in_threadpool(itinerary.solve, trip, matrix)
    lines = await routing.route_lines(itinerary.day_points(trip, result))

    def save() -> ItineraryOut:
        itinerary.save_result(trip, result, lines)
        db.commit()
        return itinerary.to_itinerary_out(load_trip(db, trip_id))

    return await run_in_threadpool(save)


@router.get("/{trip_id}/itinerary", response_model=ItineraryOut)
def get_itinerary(trip_id: int, db: Session = Depends(get_db)):
    return itinerary.to_itinerary_out(load_trip(db, trip_id))
