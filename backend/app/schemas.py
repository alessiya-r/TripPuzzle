from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field, model_validator


class OpeningHoursOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    weekday: int
    open_time: time
    close_time: time


class PlaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    lat: float
    lon: float
    default_duration_min: int
    description: str | None
    image_url: str | None
    opening_hours: list[OpeningHoursOut]


# ---------- Поездки ----------


class StartPoint(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class TripPlaceIn(BaseModel):
    place_id: int
    duration_min: int | None = Field(default=None, ge=5, le=600)  # None = из каталога
    is_required: bool = False


class TripCreate(BaseModel):
    city_id: int
    date: date
    start_time: time
    end_time: time
    start_point: StartPoint | None = None
    lunch_enabled: bool = False
    lunch_duration_min: int = Field(default=60, ge=15, le=180)
    places: list[TripPlaceIn] = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def check_trip(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time должен быть позже start_time")
        ids = [p.place_id for p in self.places]
        if len(ids) != len(set(ids)):
            raise ValueError("Места в поездке не должны повторяться")
        return self


class TripPlaceOut(BaseModel):
    place_id: int
    name: str
    duration_min: int
    is_required: bool


class TripOut(BaseModel):
    id: int
    city_id: int
    date: date
    start_time: time
    end_time: time
    start_point: StartPoint | None
    lunch_enabled: bool
    lunch_duration_min: int
    created_at: datetime
    places: list[TripPlaceOut]
