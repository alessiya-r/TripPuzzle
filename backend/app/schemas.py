from datetime import time

from pydantic import BaseModel, ConfigDict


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
