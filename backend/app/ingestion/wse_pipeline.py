import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from .validation import QualityPolicy, normalize_record
from .wse_client import validate_payload


def observation_time(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Observation time must include a timezone")
    if parsed > datetime.now(timezone.utc):
        raise ValueError("Observation time cannot be in the future")
    return parsed.astimezone(timezone.utc).isoformat()


@dataclass
class IngestionResult:
    items: list
    summary: dict
    observed_at: object
    origin: str
    fingerprint: str


def process_properties(payload, rate=None, observed_at=None, origin="fixture", policy=QualityPolicy()):
    rows = validate_payload(payload)
    if origin not in ("fixture", "live"):
        raise ValueError("Invalid input origin")
    observed_at = observation_time(observed_at) if observed_at else None
    if rate is not None and (observed_at is None or rate.effective_date > datetime.fromisoformat(observed_at).date()
                             or (datetime.fromisoformat(observed_at).date() - rate.effective_date).days > 7):
        raise ValueError("Rate must be within seven days on or before observation")
    items = []
    excluded = 0
    for row in rows:
        if any(row.get(key) != value for key, value in (
            ("transaction_type", "rent"), ("property_type", "apartment"),
            ("city", "Ереван"), ("status", "active"))):
            excluded += 1
            continue
        listing, provenance, errors, flags = normalize_record(row, rate, policy)
        if observed_at:
            listing["collected_at"] = observed_at
        items.append({"listing": listing, "provenance": provenance,
                      "errors": errors, "flags": flags})
    by_id = defaultdict(list)
    by_property = defaultdict(list)
    for item in items:
        listing = item["listing"]
        if listing.get("id"):
            by_id[listing["id"]].append(item)
        if not item["errors"]:
            key = tuple(listing.get(field) for field in (
                "district", "area_sqm", "rooms", "floor", "total_floors")) + (
                    round(listing["latitude"], 4), round(listing["longitude"], 4))
            by_property[key].append(item)
    duplicate_ids = 0
    for group in by_id.values():
        if len(group) > 1:
            duplicate_ids += len(group) - 1
            # Conservative: retain every repeated occurrence for review, never choose a winner.
            for item in group:
                item["flags"].append("duplicate_source_id")
    possible_duplicates = 0
    for group in by_property.values():
        ids = sorted({item["listing"].get("id") for item in group if item["listing"].get("id")})
        if len(ids) > 1:
            possible_duplicates += len(group)
            for item in group:
                item["flags"].append("possible_duplicate_property")
                item["related_ids"] = ids
    for item in items:
        item["outcome"] = "rejected" if item["errors"] else "quarantined" if item["flags"] else "accepted"
    counts = Counter(item["outcome"] for item in items)
    summary = {"total": len(rows), "excluded": excluded, "selected": len(items),
               **{name: counts[name] for name in ("accepted", "rejected", "quarantined")},
               "duplicate_ids": duplicate_ids, "possible_duplicate_records": possible_duplicates,
               "reasons": dict(sorted(Counter(reason for item in items for reason in item["errors"] + item["flags"]).items())),
               "quality_policy_version": 1, "quality_policy": asdict(policy)}
    # Fingerprint only sanitized analytical data; never hash/save arbitrary source text.
    fingerprint = hashlib.sha256(json.dumps(items, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return IngestionResult(items, summary, observed_at, origin, fingerprint)
