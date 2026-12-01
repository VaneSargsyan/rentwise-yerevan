import os
import json
import hashlib
import sqlite3

from pathlib import Path
from datetime import datetime, timezone

from ..analytics.wse_price_risk import (
    analyze_dataset_risks
)

DB = (
    Path.home()
    / "Documents/RentWise-Private/Reviews"
    / "wse_review_queue.sqlite3"
)


def update_review_queue(dataset, verify_authorization):

    authorization = verify_authorization()

    receipt = dataset["dataset_sha256"]

    if authorization["dataset_sha256"] != receipt:
        raise PermissionError("Dataset mismatch")

    analysis = analyze_dataset_risks(dataset)

    if (
        not DB.is_file()
        or DB.is_symlink()
        or DB.parent.resolve() != DB.parent
        or DB.parent.stat().st_uid != os.getuid()
        or DB.parent.stat().st_mode & 0o077
        or DB.stat().st_uid != os.getuid()
        or DB.stat().st_mode & 0o077
        or DB.stat().st_nlink != 1
    ):
        raise PermissionError("Unsafe review database")

    now = datetime.now(timezone.utc).isoformat()

    db = sqlite3.connect(
        DB.as_uri() + "?mode=rw",
        uri=True,
        timeout=10
    )

    created = 0

    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")

        for item in analysis["results"]:

            if not item["review_recommended"]:
                continue

            listing_id = str(item["listing_id"])

            identity = hashlib.sha256(
                (receipt + ":" + listing_id).encode()
            ).hexdigest()[:24]

            review_id = "wse-" + identity

            cursor = db.execute("""
                INSERT OR IGNORE INTO reviews (
                    id,
                    listing_id,
                    dataset_sha256,
                    evidence_json,
                    status,
                    note,
                    revision,
                    created_at,
                    updated_at
                )
                VALUES (
                    ?, ?, ?, ?, 'pending',
                    '', 0, ?, ?
                )
            """, (
                review_id,
                listing_id,
                receipt,
                json.dumps(
                    item,
                    ensure_ascii=False,
                    allow_nan=False
                ),
                now,
                now
            ))

            if cursor.rowcount == 1:

                created += 1

                db.execute("""
                    INSERT INTO review_history (
                        review_id,
                        previous_status,
                        new_status,
                        note,
                        actor,
                        created_at
                    )
                    VALUES (
                        ?, NULL, 'pending',
                        '', 'system', ?
                    )
                """, (
                    review_id,
                    now
                ))

        if verify_authorization() != authorization:
            raise PermissionError("Authorization changed")

        db.commit()

        return {
            "analyzed_listings": analysis["total"],
            "review_candidates": analysis["review_candidates"],
            "new_reviews": created,
            "existing_reviews_preserved": (
                analysis["review_candidates"] - created
            ),
            "fraud_confirmed": False,
            "risk_summary": analysis["summary"]
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
