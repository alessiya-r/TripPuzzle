from datetime import date, datetime, time
from sqlalchemy import JSON, ForeignKey, SmallInteger, String, Text, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship



class Base(DeclarativeBase):
    pass


class City(Base):
    __tablename__ = "cities"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)

    places: Mapped[list["Place"]] = relationship(back_populates="city")


class Place(Base):
    __tablename__ = "places"

    id: Mapped[int] = mapped_column(primary_key=True)
    city_id: Mapped[int] = mapped_column(ForeignKey("cities.id"))
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(50))
    lat: Mapped[float]
    lon: Mapped[float]
    default_duration_min: Mapped[int]
    description: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(String(500))
    image_credit: Mapped[str | None] = mapped_column(String(200))
    image_source: Mapped[str | None] = mapped_column(String(500))

    city: Mapped["City"] = relationship(back_populates="places")
    opening_hours: Mapped[list["OpeningHours"]] = relationship(
        back_populates="place", cascade="all, delete-orphan"
    )


class OpeningHours(Base):
    __tablename__ = "opening_hours"

    id: Mapped[int] = mapped_column(primary_key=True)
    place_id: Mapped[int] = mapped_column(ForeignKey("places.id", ondelete="CASCADE"))
    weekday: Mapped[int] = mapped_column(SmallInteger)  # 0 = понедельник
    open_time: Mapped[time]
    close_time: Mapped[time]

    place: Mapped["Place"] = relationship(back_populates="opening_hours")


class User(Base):
     __tablename__ = "users"

     id: Mapped[int] = mapped_column(primary_key=True)
     name: Mapped[str] = mapped_column(String(100))


class Trip(Base):
    __tablename__ = "trips"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    city_id: Mapped[int] = mapped_column(ForeignKey("cities.id"))
    start_date: Mapped[date]
    end_date: Mapped[date]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    optimized_at: Mapped[datetime | None]

    places: Mapped[list["TripPlace"]] = relationship(cascade="all, delete-orphan")
    days: Mapped[list["ItineraryDay"]] = relationship(
        order_by="ItineraryDay.date", cascade="all, delete-orphan"
    )
    skipped: Mapped[list["SkippedPlace"]] = relationship(cascade="all, delete-orphan")


class TripPlace(Base):
    __tablename__ = "trip_places"
    __table_args__ = (UniqueConstraint("trip_id", "place_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id", ondelete="CASCADE"))
    place_id: Mapped[int] = mapped_column(ForeignKey("places.id"))
    duration_min: Mapped[int]
    is_required: Mapped[bool] = mapped_column(default=False)

    place: Mapped["Place"] = relationship()


class ItineraryDay(Base):
    __tablename__ = "itinerary_days"

    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id", ondelete="CASCADE"))
    date: Mapped[date]
    start_time: Mapped[time]
    end_time: Mapped[time]
    start_lat: Mapped[float | None]
    start_lon: Mapped[float | None]
    lunch_enabled: Mapped[bool] = mapped_column(default=False)
    lunch_duration_min: Mapped[int] = mapped_column(default=60)
    route_geometry: Mapped[list | None] = mapped_column(JSON)  # линия по улицам [[lon, lat], ...]

    stops: Mapped[list["ItineraryStop"]] = relationship(
        order_by="ItineraryStop.position", cascade="all, delete-orphan"
    )


class ItineraryStop(Base):
    __tablename__ = "itinerary_stops"

    id: Mapped[int] = mapped_column(primary_key=True)
    day_id: Mapped[int] = mapped_column(ForeignKey("itinerary_days.id", ondelete="CASCADE"))
    position: Mapped[int]
    kind: Mapped[str] = mapped_column(String(10))  # "place" или "lunch"
    place_id: Mapped[int | None] = mapped_column(ForeignKey("places.id"))
    arrival: Mapped[time]
    wait_min: Mapped[int] = mapped_column(default=0)
    departure: Mapped[time]
    travel_min: Mapped[int] = mapped_column(default=0)

    place: Mapped["Place | None"] = relationship()


class SkippedPlace(Base):
    __tablename__ = "skipped_places"

    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id", ondelete="CASCADE"))
    place_id: Mapped[int] = mapped_column(ForeignKey("places.id"))
    reason: Mapped[str] = mapped_column(String(20))  # "closed" или "no_time"

    place: Mapped["Place"] = relationship()
