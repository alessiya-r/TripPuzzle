import math

EARTH_RADIUS_KM = 6371
WALK_SPEED_KMH = 4.5
DETOUR_FACTOR = 1.3


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Расстояние по прямой между двумя точками на Земле, в км."""
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))
    return EARTH_RADIUS_KM * c


def walk_minutes(km: float) -> int:
    """Сколько минут идти пешком, с поправкой на улицы. Округляем вверх."""
    return math.ceil(km * DETOUR_FACTOR / WALK_SPEED_KMH * 60)


def build_travel_matrix(
    start: tuple[float, float] | None, coords: list[tuple[float, float]]
) -> list[list[int]]:
    """Матрица минут пешком. Индекс 0 = точка старта, 1..n = места."""
    n = len(coords)
    matrix = [[0] * (n + 1) for _ in range(n + 1)]
    for i in range(n):
        for j in range(n):
            if i != j:
                km = haversine_km(*coords[i], *coords[j])
                matrix[i + 1][j + 1] = walk_minutes(km)
        if start is not None:
            matrix[0][i + 1] = walk_minutes(haversine_km(*start, *coords[i]))
    return matrix
