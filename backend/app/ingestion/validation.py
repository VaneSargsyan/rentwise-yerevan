"""Version 1 review thresholds, deliberately separate from generic DB validators."""
from dataclasses import dataclass
from decimal import Decimal

from .districts import normalize_district
from .exchange_rates import decimal_number


@dataclass(frozen=True)
class QualityPolicy:
    min_area: float = 15
    max_area: float = 350
    max_rooms: int = 10
    max_floors: int = 40
    min_rent: float = 30000
    max_rent: float = 3000000
    min_rent_sqm: float = 500
    max_rent_sqm: float = 30000
    # Broad envelope, not an administrative boundary or district classifier.
    min_lat: float = 40.00
    max_lat: float = 40.35
    min_lon: float = 44.35
    max_lon: float = 44.70


NUMERIC_FIELDS = {"price": "monthly_rent_amd", "area": "area_sqm", "rooms": "rooms",
                  "floor": "floor", "total_floors": "total_floors",
                  "latitude": "latitude", "longitude": "longitude"}


def normalize_record(row, rate=None, policy=QualityPolicy(), *, district_only=False):
    """Return allowlisted values and codes; never retain arbitrary source text."""
    listing = {"source": "wse", "source_url": None}
    provenance = {}
    errors, flags = [], []
    source_id = row.get("id")
    if isinstance(source_id, bool) or not isinstance(source_id, int) or source_id <= 0:
        errors.append("invalid_or_missing_id")
    else:
        listing["id"] = str(source_id)
    district = normalize_district(row.get("district"))
    listing["district"] = district
    if not district:
        flags.append("unknown_district")
    numbers = {}
    for field, target in NUMERIC_FIELDS.items():
        if district_only and field in ("latitude", "longitude"):
            continue
        try:
            number = decimal_number(row.get(field))
            if abs(number) > Decimal("1e12"):
                raise ValueError("Numeric overflow")
            if number != 0 and float(number) == 0:
                raise ValueError("Numeric underflow")
            if field in ("rooms", "floor", "total_floors") and number != number.to_integral_value():
                raise ValueError("Expected integer")
            numbers[field] = number
            listing[target] = int(number) if field in ("rooms", "floor", "total_floors") else float(number)
        except ValueError:
            errors.append(f"invalid_or_missing_{field}")
    for field in ("price", "area", "rooms", "total_floors"):
        if field in numbers and numbers[field] <= 0:
            errors.append(f"nonpositive_{field}")
    for field, limit in (("latitude", 90), ("longitude", 180)):
        if field in numbers and abs(numbers[field]) > limit:
            errors.append(f"invalid_{field}")
    currency = row.get("currency")
    if currency not in ("AMD", "USD"):
        flags.append("unsupported_or_missing_currency")
    else:
        provenance["original_currency"] = currency
    if "price" in numbers:
        provenance["original_price"] = str(numbers["price"])
    # Never leave an unconverted USD amount in an AMD field.
    listing.pop("monthly_rent_amd", None)
    if "price" in numbers and numbers["price"] > 0:
        if currency == "AMD":
            listing["monthly_rent_amd"] = float(numbers["price"])
        elif currency == "USD":
            if rate is None:
                flags.append("missing_cba_rate")
            else:
                listing["monthly_rent_amd"] = float(rate.convert(numbers["price"]))
                provenance.update(fx_rate=str(rate.rate), fx_unit=str(rate.unit),
                                  fx_date=rate.effective_date.isoformat(), fx_source=rate.source)
    if errors:
        return listing, provenance, errors, flags
    area, rooms, floor, total = (float(numbers[key]) for key in ("area", "rooms", "floor", "total_floors"))
    if not policy.min_area <= area <= policy.max_area:
        flags.append("implausible_area")
    if rooms > policy.max_rooms:
        flags.append("unusual_room_count")
    if floor < 0 or floor > total or total > policy.max_floors:
        flags.append("floor_inconsistency")
    if not district_only and not (policy.min_lat <= float(numbers["latitude"]) <= policy.max_lat
            and policy.min_lon <= float(numbers["longitude"]) <= policy.max_lon):
        flags.append("outside_yerevan_envelope")
    rent = listing.get("monthly_rent_amd")
    if rent is not None:
        if not policy.min_rent <= rent <= policy.max_rent:
            flags.append("extreme_rent")
        if not policy.min_rent_sqm <= rent / area <= policy.max_rent_sqm:
            flags.append("extreme_price_per_sqm")
    return listing, provenance, errors, flags
