import os
import sqlite3

from collections import Counter
from datetime import datetime, timezone

from .wse_inventory import DB

from ..datasets.wse_staging import _read_run
from ..ingestion.wse_catalog import detail_id
from ..ingestion.wse_weekly_collector import verify_attempt
from ..ingestion.wse_weekly_storage import ROOT


def update_inventory(attempt_id):

    authorization = verify_attempt(attempt_id)

    path = ROOT / f"rentwise-wse-stage-{attempt_id}.sqlite3"

    rows, quarantine, receipt = _read_run(
        path, attempt_id, "real_data"
    )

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

    db = sqlite3.connect(
        DB.as_uri() + "?mode=rw",
        uri=True,
        timeout=10
    )

    db.row_factory = sqlite3.Row

    summary = {
        "processed_observations": 0,
        "created_inventory": 0,
        "updated_inventory": 0,
        "duplicate_observations": 0,
        "restored_listings": 0,
        "stale_listings": 0,
        "archived_listings": 0,
        "excluded_observations": 0
    }

    counts = Counter(row["source_id"] for row in rows)
    now = datetime.now(timezone.utc).isoformat()

    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")

        db.execute("""
            CREATE TABLE IF NOT EXISTS inventory_receipts (
                operation_id TEXT PRIMARY KEY,
                dataset_sha256 TEXT NOT NULL,
                applied_at TEXT NOT NULL
            )
        """)

        previous = db.execute("""
            SELECT dataset_sha256
            FROM inventory_receipts
            WHERE operation_id=?
        """, (attempt_id,)).fetchone()

        if previous:
            if previous["dataset_sha256"] != receipt:
                raise ValueError("Receipt conflict")

            db.rollback()

            return {
                **summary,
                "replayed": True
            }

        for row in rows:

            sid = row["source_id"]

            if (
                sid in quarantine
                or counts[sid] != 1
                or detail_id(row["source_url"]) != sid
                or row["asking_currency"] not in ("AMD", "USD")
            ):
                summary["excluded_observations"] += 1
                continue

            listing_id = "wse:" + str(sid)

            old = db.execute("""
                SELECT * FROM listings WHERE id=?
            """, (listing_id,)).fetchone()

            if old and row["observed_at"] <= old["last_seen_at"]:
                summary["duplicate_observations"] += 1
                continue

            summary["processed_observations"] += 1

            if old is None:

                revision = 0
                previous_status = None
                reason = "weekly_listing_created"

                db.execute("""
                    INSERT INTO listings (
                        id, source_listing_id,
                        district, area_sqm,
                        asking_amount, asking_currency,
                        status, created_at, updated_at,
                        last_seen_at, last_reason,
                        dataset_sha256
                    )
                    VALUES (
                        ?, ?, ?, ?, ?, ?,
                        'active', ?, ?, ?, ?, ?
                    )
                """, (
                    listing_id,
                    str(sid),
                    row["district"],
                    float(row["area_sqm"]),
                    float(row["asking_amount"]),
                    row["asking_currency"],
                    now,
                    now,
                    row["observed_at"],
                    reason,
                    receipt
                ))

                summary["created_inventory"] += 1

            else:

                revision = old["revision"] + 1
                previous_status = old["status"]
                reason = "weekly_listing_observed"

                if previous_status == "archived":
                    summary["restored_listings"] += 1
                    reason = "weekly_listing_restored"

                db.execute("""
                    UPDATE listings
                    SET district=?,
                        area_sqm=?,
                        asking_amount=?,
                        asking_currency=?,
                        status='active',
                        updated_at=?,
                        last_seen_at=?,
                        revision=?,
                        last_reason=?,
                        absence_dates='[]',
                        explicit_removal=0,
                        dataset_sha256=?
                    WHERE id=?
                """, (
                    row["district"],
                    float(row["area_sqm"]),
                    float(row["asking_amount"]),
                    row["asking_currency"],
                    now,
                    row["observed_at"],
                    revision,
                    reason,
                    receipt,
                    listing_id
                ))

                summary["updated_inventory"] += 1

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
                VALUES (?, ?, 'active', ?, ?, ?, ?, ?)
            """, (
                listing_id,
                previous_status,
                revision,
                now,
                reason,
                receipt,
                attempt_id
            ))

        db.execute("""
            INSERT INTO inventory_receipts
            VALUES (?, ?, ?)
        """, (
            attempt_id,
            receipt,
            now
        ))

        if verify_attempt(attempt_id) != authorization:
            raise PermissionError("Authorization changed")

        db.commit()

        return {
            **summary,
            "replayed": False
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
