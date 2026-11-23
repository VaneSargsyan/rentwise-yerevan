
from math import radians, sin, cos, sqrt, atan2


def calculate_distance(lat1, lon1, lat2, lon2):
    radius = 6371.0

    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)

    a = (
        sin(dlat / 2) ** 2
        + cos(radians(lat1))
        * cos(radians(lat2))
        * sin(dlon / 2) ** 2
    )

    a = min(1.0, max(0.0, a))
    c = 2 * atan2(sqrt(a), sqrt(1 - a))

    return round(radius * c, 3)


def evaluate_metro_access(distance_km):
    if distance_km <= 0.5:
        return "excellent"

    if distance_km <= 1:
        return "good"

    if distance_km <= 2:
        return "moderate"

    return "far"


METRO_STATIONS = [
    {"name": "Բարեկամություն", "lat": 40.19696, "lon": 44.49440},
    {"name": "Մարշալ Բաղրամյան", "lat": 40.19150, "lon": 44.50773},
    {"name": "Երիտասարդական", "lat": 40.18592, "lon": 44.51963},
    {"name": "Հանրապետության հրապարակ", "lat": 40.17767, "lon": 44.51562},
    {"name": "Զորավար Անդրանիկ", "lat": 40.17129, "lon": 44.51215},
    {"name": "Սասունցի Դավիթ", "lat": 40.15473, "lon": 44.50712},
    {"name": "Գործարանային", "lat": 40.14105, "lon": 44.49850},
    {"name": "Շենգավիթ", "lat": 40.14503, "lon": 44.48551},
    {"name": "Գարեգին Նժդեհի հրապարակ", "lat": 40.15019, "lon": 44.48243},
    {"name": "Չարբախ", "lat": 40.14063, "lon": 44.47072}
]


def find_nearest_metro(latitude, longitude):
    nearest = min(
        METRO_STATIONS,
        key=lambda station: calculate_distance(
            latitude,
            longitude,
            station["lat"],
            station["lon"]
        )
    )

    distance = calculate_distance(
        latitude,
        longitude,
        nearest["lat"],
        nearest["lon"]
    )

    return {
        "station": nearest["name"],
        "distance_km": distance,
        "accessibility": evaluate_metro_access(distance),
        "station_latitude": nearest["lat"],
        "station_longitude": nearest["lon"]
    }



def calculate_location_score(distance_km):
    if distance_km <= 0.5:
        return {
            "score": 100,
            "rating": "excellent",
            "reason": "Metro station within 500 meters"
        }

    if distance_km <= 1:
        return {
            "score": 85,
            "rating": "good",
            "reason": "Metro station within 1 kilometer"
        }

    if distance_km <= 2:
        return {
            "score": 65,
            "rating": "moderate",
            "reason": "Metro station within 2 kilometers"
        }

    return {
        "score": 35,
        "rating": "far",
        "reason": "Metro station more than 2 kilometers away"
    }


CITY_CENTER = {
    "name": "Republic Square",
    "latitude": 40.1776,
    "longitude": 44.5126
}


def distance_to_city_center(latitude, longitude):
    distance = calculate_distance(
        latitude,
        longitude,
        CITY_CENTER["latitude"],
        CITY_CENTER["longitude"]
    )

    return {
        "center": CITY_CENTER["name"],
        "distance_km": distance,
        "distance_type": "straight_line"
    }
