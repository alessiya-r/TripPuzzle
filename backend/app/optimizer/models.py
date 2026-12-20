from dataclasses import dataclass, field


@dataclass(frozen=True)
class PlaceInput:
    id: int
    duration_min: int
    required: bool
    hours: tuple[tuple[int, int], ...]  # интервалы на этот день в минутах; пусто = закрыто


@dataclass(frozen=True)
class Lunch:
    duration_min: int = 60
    window_start: int = 13 * 60
    window_end: int = 15 * 60


@dataclass(frozen=True)
class OptimizeInput:
    day_start: int
    day_end: int
    places: list[PlaceInput]
    travel_min: list[list[int]]  # [i][j] минут пешком; индекс 0 = точка старта
    lunch: Lunch | None = None


@dataclass
class Stop:
    kind: str  # "place" или "lunch"
    place_id: int | None
    arrival: int
    wait_min: int
    start: int
    departure: int
    travel_min: int


@dataclass
class Skipped:
    place_id: int
    reason: str  # "closed" или "no_time"


@dataclass
class OptimizeResult:
    stops: list[Stop] = field(default_factory=list)
    skipped: list[Skipped] = field(default_factory=list)
    total_travel_min: int = 0


# ---------- Поездка на несколько дней ----------


@dataclass(frozen=True)
class TripPlaceSpec:
    id: int
    duration_min: int
    required: bool
    hours_by_weekday: dict[int, tuple[tuple[int, int], ...]]  # 0 = понедельник


@dataclass(frozen=True)
class DaySpec:
    weekday: int
    day_start: int
    day_end: int


@dataclass
class TripResult:
    days: list[OptimizeResult]
    skipped: list[Skipped]
