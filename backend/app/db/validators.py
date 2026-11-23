import math


def validate_listing(listing):
    required = ("id", "source", "district")

    for field in required:
        value = listing.get(field)
        if value is None or not str(value).strip():
            raise ValueError(f"Missing required field: {field}")

    numeric_rules = {
        "area_sqm": (1, 10000),
        "rooms": (1, 30),
        "floor": (-5, 150),
        "total_floors": (1, 150),
        "monthly_rent_amd": (1, 100000000),
        "latitude": (39.5, 41.0),
        "longitude": (43.5, 45.5),
    }

    integer_fields = {"rooms", "floor", "total_floors"}

    for field, (minimum, maximum) in numeric_rules.items():
        value = listing.get(field)

        if value is None or value == "":
            continue

        try:
            number = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"Invalid numeric value: {field}")

        if not math.isfinite(number):
            raise ValueError(f"Non-finite value: {field}")

        if not minimum <= number <= maximum:
            raise ValueError(f"Out of range: {field}")

        if field in integer_fields and not number.is_integer():
            raise ValueError(f"Expected integer: {field}")

    floor = listing.get("floor")
    total_floors = listing.get("total_floors")

    if floor not in (None, "") and total_floors not in (None, ""):
        if float(floor) > float(total_floors):
            raise ValueError("Floor exceeds total floors")

    return True
