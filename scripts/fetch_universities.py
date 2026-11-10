import json
import requests
from pathlib import Path

OUTPUT = Path("data/processed/yerevan_universities.json")

query = """
[out:json][timeout:60];
area["name:en"="Yerevan"]["boundary"="administrative"]->.city;
(
  nwr["amenity"="university"](area.city);
);
out center;
"""

response = requests.post(
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    data={"data": query},
    timeout=90
)
response.raise_for_status()

universities = []
seen = set()

for element in response.json().get("elements", []):
    tags = element.get("tags", {})
    name = tags.get("name:en") or tags.get("name:hy") or tags.get("name")
    coordinates = element.get("center", element)

    latitude = coordinates.get("lat")
    longitude = coordinates.get("lon")

    if not name or latitude is None or longitude is None:
        continue

    key = (name, round(latitude, 5), round(longitude, 5))

    if key in seen:
        continue

    seen.add(key)

    universities.append({
        "name": name,
        "latitude": latitude,
        "longitude": longitude,
        "osm_type": element["type"],
        "osm_id": element["id"]
    })

universities.sort(key=lambda item: item["name"])

OUTPUT.write_text(
    json.dumps(universities, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print(f"Universities collected: {len(universities)}")
print(f"Saved to: {OUTPUT}")
