import csv
from pathlib import Path
from datetime import date
from urllib.parse import urlsplit, urlunsplit

FILE = Path(__file__).resolve().parents[1] / "data/raw/yerevan_rentals.csv"

FIELDS = [
    "id", "district", "area_sqm", "rooms", "floor",
    "total_floors", "condition", "latitude", "longitude",
    "monthly_rent_amd", "source", "source_url", "collected_at"
]

DISTRICTS = [
    "Kentron", "Arabkir", "Davtashen", "Ajapnyak",
    "Nor Nork", "Shengavit", "Malatia-Sebastia",
    "Erebuni", "Avan", "Kanaker-Zeytun",
    "Nork-Marash", "Nubarashen"
]

def ask_number(field, minimum=1):
    while True:
        value = input(f"{field}: ").strip()

        try:
            number = float(value)

            if number >= minimum:
                return int(number) if number.is_integer() else number

        except ValueError:
            pass

        print(f"Enter a valid number >= {minimum}")


def ask_district():
    print("\nYerevan Districts:")

    for i, district in enumerate(DISTRICTS, 1):
        print(f"{i}. {district}")

    while True:
        choice = input("Choose district (1-12): ").strip()

        if choice.isdigit() and 1 <= int(choice) <= len(DISTRICTS):
            return DISTRICTS[int(choice) - 1]

        print("Invalid district. Try again.")


def ask_optional_coordinate(field, minimum, maximum):
    while True:
        value = input(f"{field} (optional): ").strip()

        if not value:
            return ""

        try:
            number = float(value)

            if minimum <= number <= maximum:
                return number

        except ValueError:
            pass

        print("Invalid coordinate.")


def add_listing():
    listing = {}

    listing["id"] = input("Listing ID: ").strip()

    if not listing["id"]:
        print("Listing ID is required.")
        return

    listing["district"] = ask_district()
    listing["area_sqm"] = ask_number("Area (sqm)")
    listing["rooms"] = ask_number("Rooms")
    listing["floor"] = ask_number("Floor")
    listing["total_floors"] = ask_number(
        "Total floors", listing["floor"]
    )

    listing["condition"] = input("Condition: ").strip()

    listing["latitude"] = ask_optional_coordinate(
        "Latitude", -90, 90
    )

    listing["longitude"] = ask_optional_coordinate(
        "Longitude", -180, 180
    )

    listing["monthly_rent_amd"] = ask_number(
        "Monthly rent (AMD)"
    )

    listing["source"] = input("Source: ").strip()
    url = input("Source URL: ").strip()
    parts = urlsplit(url)
    listing["source_url"] = urlunsplit(
        (parts.scheme, parts.netloc, parts.path, "", "")
    )
    listing["collected_at"] = date.today().isoformat()

    if not all(
        str(listing[field]).strip()
        for field in ("condition", "source", "source_url")
    ):
        print("Condition, source and URL are required.")
        return

    FILE.parent.mkdir(parents=True, exist_ok=True)

    existing = []

    if FILE.exists() and FILE.stat().st_size > 0:
        with FILE.open("r", newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)

            if reader.fieldnames != FIELDS:
                print("CSV columns do not match the expected structure.")
                return

            existing = list(reader)

    for row in existing:
        if (
            row["id"] == listing["id"]
            and row["source"] == listing["source"]
        ):
            print("This listing already exists.")
            return

    with FILE.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)

        if not existing:
            if FILE.stat().st_size == 0:
                writer.writeheader()

        writer.writerow(listing)

    print("\nListing saved successfully!")


if __name__ == "__main__":
    add_listing()