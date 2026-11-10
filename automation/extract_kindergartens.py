import json
from pathlib import Path
import osmium

BASE_DIR = Path(__file__).resolve().parents[1]
INPUT_FILE = BASE_DIR / "data/raw/osm/armenia-latest.osm.pbf"
OUTPUT_FILE = BASE_DIR / "data/processed/yerevan_kindergartens.json"

class KindergartenExtractor(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.kindergartens = []
        self.seen = set()

    def add_kindergarten(self, obj, latitude, longitude):
        if not (40.05 <= latitude <= 40.30 and 44.35 <= longitude <= 44.70):
            return

        key = (obj.type_str(), obj.id)

        if key in self.seen:
            return

        name = (
            obj.tags.get("name:hy")
            or obj.tags.get("name")
            or obj.tags.get("name:en")
            or obj.tags.get("name:ru")
            or next(
                (tag.v for tag in obj.tags if tag.k.startswith("name:")),
                None
            )
        )

        if not name or not name.strip():
            return

        self.seen.add(key)

        self.kindergartens.append({
            "id": f"{obj.type_str()}{obj.id}",
            "name": name.strip(),
            "names": {
                "hy": obj.tags.get("name:hy"),
                "en": obj.tags.get("name:en"),
                "ru": obj.tags.get("name:ru")
            },
            "latitude": round(latitude, 7),
            "longitude": round(longitude, 7)
        })

    def node(self, node):
        if node.tags.get("amenity") == "kindergarten" and node.location.valid():
            self.add_kindergarten(
                node,
                node.location.lat,
                node.location.lon
            )

    def area(self, area):
        if area.tags.get("amenity") != "kindergarten":
            return

        try:
            latitude = 0
            longitude = 0
            count = 0

            for outer in area.outer_rings():
                for node in outer:
                    latitude += node.lat
                    longitude += node.lon
                    count += 1

            if count:
                self.add_kindergarten(
                    area,
                    latitude / count,
                    longitude / count
                )
        except (ValueError, RuntimeError):
            pass

extractor = KindergartenExtractor()
extractor.apply_file(str(INPUT_FILE), locations=True)

OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

with OUTPUT_FILE.open("w", encoding="utf-8") as file:
    json.dump(
        extractor.kindergartens,
        file,
        ensure_ascii=False,
        indent=2
    )

print(f"Extracted kindergartens: {len(extractor.kindergartens)}")
print(f"Saved to: {OUTPUT_FILE}")
