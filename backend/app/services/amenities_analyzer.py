import json
from pathlib import Path
from .location_analyzer import calculate_distance

BASE_DIR = Path(__file__).resolve().parents[3]
SCHOOLS_FILE = BASE_DIR / "data/processed/yerevan_schools.json"


def find_nearby_schools(latitude, longitude, radius=2000):
    if not SCHOOLS_FILE.exists():
        raise FileNotFoundError("Schools dataset not found")

    with SCHOOLS_FILE.open("r", encoding="utf-8") as file:
        schools = json.load(file)

    nearby = []

    for school in schools:
        distance_km = calculate_distance(
            latitude,
            longitude,
            school["latitude"],
            school["longitude"]
        )

        if distance_km * 1000 <= radius:
            nearby.append({
                **school,
                "distance_km": round(distance_km, 3)
            })

    nearby.sort(key=lambda school: school["distance_km"])

    return nearby[:5]

KINDERGARTENS_FILE = BASE_DIR / "data/processed/yerevan_kindergartens.json"


def find_nearby_kindergartens(latitude, longitude, radius=2000):
    if not KINDERGARTENS_FILE.exists():
        raise FileNotFoundError("Kindergartens dataset not found")

    with KINDERGARTENS_FILE.open("r", encoding="utf-8") as file:
        kindergartens = json.load(file)

    nearby = []

    for kindergarten in kindergartens:
        distance_km = calculate_distance(
            latitude,
            longitude,
            kindergarten["latitude"],
            kindergarten["longitude"]
        )

        if distance_km * 1000 <= radius:
            nearby.append({
                **kindergarten,
                "distance_km": round(distance_km, 3)
            })

    nearby.sort(key=lambda kindergarten: kindergarten["distance_km"])

    return nearby[:5]



PHARMACIES_FILE = BASE_DIR / "data/processed/yerevan_pharmacies.json"


def find_nearby_pharmacies(latitude, longitude, radius=2000):
    if not PHARMACIES_FILE.exists():
        raise FileNotFoundError("Pharmacies dataset not found")

    with PHARMACIES_FILE.open("r", encoding="utf-8") as file:
        pharmacies = json.load(file)

    nearby = []

    for pharmacy in pharmacies:
        distance_km = calculate_distance(
            latitude,
            longitude,
            pharmacy["latitude"],
            pharmacy["longitude"]
        )

        if distance_km * 1000 <= radius:
            nearby.append({
                **pharmacy,
                "distance_km": round(distance_km, 3)
            })

    nearby.sort(key=lambda pharmacy: pharmacy["distance_km"])

    return nearby[:5]


UNIVERSITIES_FILE = BASE_DIR / "data/processed/yerevan_universities.json"


def find_nearby_universities(latitude, longitude, radius=2000):
    if not UNIVERSITIES_FILE.exists():
        raise FileNotFoundError("Universities dataset not found")

    with UNIVERSITIES_FILE.open("r", encoding="utf-8") as file:
        universities = json.load(file)

    nearby = []

    for university in universities:
        distance_km = calculate_distance(
            latitude,
            longitude,
            university["latitude"],
            university["longitude"]
        )

        if distance_km * 1000 <= radius:
            nearby.append({
                **university,
                "distance_km": distance_km
            })

    nearby.sort(key=lambda university: university["distance_km"])

    return nearby[:5]
