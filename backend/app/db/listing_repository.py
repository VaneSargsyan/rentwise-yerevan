from datetime import datetime, timezone
from contextlib import nullcontext

from .database import get_connection
from .validators import validate_listing


def upsert_listing(listing, db_path=None, *, connection=None, observed_at=None):
    validate_listing(listing)
    required = ("id", "district", "source")

    for field in required:
        if not str(listing.get(field, "")).strip():
            raise ValueError(f"Missing required field: {field}")

    source = str(listing["source"]).strip()
    original_id = str(listing["id"]).strip()

    listing_id = (
        original_id
        if original_id.startswith(f"{source}:")
        else f"{source}:{original_id}"
    )

    now = observed_at or datetime.now(timezone.utc).isoformat()

    fields = (
        "district", "area_sqm", "rooms", "floor",
        "total_floors", "condition", "latitude",
        "longitude", "monthly_rent_amd",
        "source_url", "collected_at"
    )

    values = {field: listing.get(field) for field in fields}

    owns_connection = connection is None
    connection = connection or (
        get_connection(db_path)
        if db_path is not None
        else get_connection()
    )

    with (connection if owns_connection else nullcontext(connection)):
        connection.execute(
            """
            INSERT INTO listings (
                id, district, area_sqm, rooms, floor,
                total_floors, condition, latitude, longitude,
                monthly_rent_amd, source, source_url,
                collected_at, first_seen, last_seen,
                is_active, verification_status, usage_permission
            )
            VALUES (
                :id, :district, :area_sqm, :rooms, :floor,
                :total_floors, :condition, :latitude, :longitude,
                :monthly_rent_amd, :source, :source_url,
                :collected_at, :first_seen, :last_seen,
                1, 'pending', 'unknown'
            )
            ON CONFLICT(id) DO UPDATE SET
                district = excluded.district,
                area_sqm = excluded.area_sqm,
                rooms = excluded.rooms,
                floor = excluded.floor,
                total_floors = excluded.total_floors,
                condition = excluded.condition,
                latitude = excluded.latitude,
                longitude = excluded.longitude,
                monthly_rent_amd = excluded.monthly_rent_amd,
                source_url = excluded.source_url,
                collected_at = excluded.collected_at,
                last_seen = excluded.last_seen,
                is_active = 1
            """,
            {
                "id": listing_id,
                "source": source,
                "first_seen": now,
                "last_seen": now,
                **values
            }
        )

    if owns_connection:
        connection.close()
    return listing_id
