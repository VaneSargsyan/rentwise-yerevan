import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .database import DB_PATH, get_connection
from .listing_repository import upsert_listing
from .migrations import migrate


def commit_ingestion(result, db_path):
    """Explicit transaction into an initialized NON-production database only."""
    if (Path(db_path).resolve() == DB_PATH.resolve()
            or (Path(db_path).exists() and DB_PATH.exists() and Path(db_path).samefile(DB_PATH))):
        raise ValueError("Phase 1 production imports and migrations are disabled")
    if not Path(db_path).is_file():
        raise ValueError("Explicitly initialize a staging database first")
    if not result.observed_at:
        raise ValueError("Commit requires an evidenced observation timestamp")
    run_id = str(uuid4())
    now = datetime.now(timezone.utc).isoformat()
    connection = get_connection(db_path)
    try:
        with connection:
            connection.execute("BEGIN")
            migrate(connection, now)
            connection.execute("""INSERT INTO ingestion_runs
                (id,source,started_at,completed_at,observed_at,origin,fingerprint,status,summary_json)
                VALUES (?, 'wse', ?, ?, ?, ?, ?, 'completed', ?)""",
                (run_id, now, now, result.observed_at, result.origin,
                 result.fingerprint, json.dumps(result.summary, sort_keys=True)))
            for item in result.items:
                listing = item["listing"]
                if item["outcome"] == "accepted":
                    previous = connection.execute("SELECT last_seen FROM listings WHERE id=?",
                                                  ("wse:" + listing["id"],)).fetchone()
                    if previous and datetime.fromisoformat(previous[0]) > datetime.fromisoformat(result.observed_at):
                        raise ValueError("Older observations cannot overwrite a newer listing")
                    listing_id = upsert_listing(listing, connection=connection, observed_at=result.observed_at)
                    p = item["provenance"]
                    connection.execute("""INSERT INTO listing_provenance
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (listing_id, run_id, listing["id"], p["original_price"], p["original_currency"],
                         p.get("fx_rate"), p.get("fx_unit"), p.get("fx_date"), p.get("fx_source")))
                else:
                    connection.execute("""INSERT INTO listing_review_items
                        (run_id,source_id,outcome,sanitized_record_json,reasons_json,related_ids_json)
                        VALUES (?, ?, ?, ?, ?, ?)""",
                        (run_id, listing.get("id"), item["outcome"],
                         json.dumps({"listing": listing, "provenance": item["provenance"]}, ensure_ascii=False),
                         json.dumps(item["errors"] + item["flags"]), json.dumps(item.get("related_ids", []))))
    finally:
        connection.close()
    return run_id
