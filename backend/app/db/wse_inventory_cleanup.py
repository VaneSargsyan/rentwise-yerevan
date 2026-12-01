import os
import sqlite3

from datetime import datetime, timezone, timedelta

from .wse_inventory import DB

from ..ingestion.wse_weekly_collector import (
    verify_attempt
)

STALE_AFTER_DAYS = 14
ARCHIVE_AFTER_DAYS = 30


def cleanup_status(
    status,
    last_seen_at,
    explicit_removal,
    now
):

    last_seen = datetime.fromisoformat(last_seen_at)

    if last_seen.tzinfo is None or now.tzinfo is None:
        raise ValueError("Timezone required")

    age = now - last_seen

    if age < timedelta(0):
        raise ValueError("Invalid observation date")

    if status == "archived":
        return status, None

    if (
        explicit_removal
        and age >= timedelta(days=ARCHIVE_AFTER_DAYS)
    ):
        return "archived", "confirmed_removal"

    if (
        status != "stale_candidate"
        and age >= timedelta(days=STALE_AFTER_DAYS)
    ):
        return "stale_candidate", "observation_expired"

    return status, None


def cleanup_inventory(attempt_id):

    authorization = verify_attempt(attempt_id)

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
        raise PermissionError("Invalid inventory database")

    now = datetime.now(timezone.utc)

    db = sqlite3.connect(
        DB.as_uri() + "?mode=rw",
        uri=True,
        timeout=10
    )

    db.row_factory = sqlite3.Row

    summary = {
        "stale_listings": 0,
        "archived_listings": 0,
        "unchanged_listings": 0
    }

    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")

        receipt = db.execute("""
            SELECT dataset_sha256
            FROM inventory_receipts
            WHERE operation_id=?
        """, (attempt_id,)).fetchone()

        if receipt is None:
            raise ValueError("Inventory update required")

        rows = db.execute(
            "SELECT * FROM listings"
        ).fetchall()

        for row in rows:

            new_status, reason = cleanup_status(
                row["status"],
                row["last_seen_at"],
                bool(row["explicit_removal"]),
                now
            )

            if new_status == row["status"]:
                summary["unchanged_listings"] += 1
                continue

            revision = row["revision"] + 1

            db.execute("""
                UPDATE listings
                SET status=?,
                    updated_at=?,
                    revision=?,
                    last_reason=?
                WHERE id=?
            """, (
                new_status,
                now.isoformat(),
                revision,
                reason,
                row["id"]
            ))

            db.execute("""
                INSERT INTO inventory_history (
                    listing_id,
                    previous_status,
                    new_status,
                    revision,
                    occurred_at,
                    reason,
                    evidence_reference,
                    operation_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                row["id"],
                row["status"],
                new_status,
                revision,
                now.isoformat(),
                reason,
                row["dataset_sha256"],
                attempt_id + "-cleanup"
            ))

            if new_status == "stale_candidate":
                summary["stale_listings"] += 1

            elif new_status == "archived":
                summary["archived_listings"] += 1

        if verify_attempt(attempt_id) != authorization:
            raise PermissionError("Authorization changed")

        db.commit()

        return summary

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
