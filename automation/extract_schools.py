import json
from pathlib import Path
import osmium

BASE_DIR = Path(__file__).resolve().parents[1]
INPUT_FILE = BASE_DIR / "data/raw/osm/armenia-latest.osm.pbf"
OUTPUT_FILE = BASE_DIR / "data/processed/yerevan_schools.json"

class SchoolExtractor(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.schools = []
        self.seen = set()

    def is_general_school(self, obj):
        name = " ".join(
            value for key, value in obj.tags
            if key == "name" or key.startswith("name:")
        ).lower()
        if obj.type_str() == "n" and obj.id == 4201767189:
            return False
        if not name.strip():
            return False

        excluded = [
            "boxing",
            "sport",
            "sports",
            "football",
            "chess",
            "dance",
            "music",
            "language",
            "english",
            "բռնցքամարտ",
            "մարզադպրոց",
            "մարզական",
            "ֆուտբոլ",
            "շախմատ",
            "պարարվեստ",
            "երաժշտական",
            "լեզվի կենտրոն",
            "lego",
            "learning center",
            "training center",
            "education center",
            "educational center",
            "ուսումնական կենտրոն",
            "կրթական կենտրոն",
            "учебный центр"
        ]

        if any(word in name for word in excluded):
            return False

        school_type = obj.tags.get("school:level", "")

        if school_type in ("language", "music", "sport"):
            return False

        return True

    def add_school(self, obj, latitude, longitude):
        if not self.is_general_school(obj):
            return

        if not (40.05 <= latitude <= 40.30 and 44.35 <= longitude <= 44.70):
            return

        key = (obj.type_str(), obj.id)

        if key in self.seen:
            return

        self.seen.add(key)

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

        if not name:
            return

        self.schools.append({
            "id": f"{obj.type_str()}{obj.id}",
            "name": name,
            "names": {
                "hy": obj.tags.get("name:hy"),
                "en": obj.tags.get("name:en"),
                "ru": obj.tags.get("name:ru")
            },
            "latitude": round(latitude, 7),
            "longitude": round(longitude, 7)
        })

    def node(self, node):
        if node.tags.get("amenity") == "school" and node.location.valid():
            self.add_school(node, node.location.lat, node.location.lon)

    def area(self, area):
        if area.tags.get("amenity") != "school":
            return

        try:
            latitude, longitude = 0, 0
            count = 0

            for outer in area.outer_rings():
                for node in outer:
                    latitude += node.lat
                    longitude += node.lon
                    count += 1

            if count:
                self.add_school(area, latitude / count, longitude / count)
        except (ValueError, RuntimeError):
            pass

extractor = SchoolExtractor()
extractor.apply_file(str(INPUT_FILE), locations=True)

OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

with OUTPUT_FILE.open("w", encoding="utf-8") as file:
    json.dump(extractor.schools, file, ensure_ascii=False, indent=2)

print(f"Extracted schools: {len(extractor.schools)}")
print(f"Saved to: {OUTPUT_FILE}")
