import os
import json
import sqlite3

from collections import Counter
from pathlib import Path
from datetime import datetime, timezone

from ..api.wse_prediction import STAGE, RUN_ID
from ..datasets.wse_staging import _read_run
from ..governance.wse_ml_authority import verify_ml_authorization
from ..ingestion.wse_catalog import detail_id

ROOT = Path.home() / "Documents/RentWise-Private/Inventory"
DB = ROOT / "wse_inventory.sqlite3"

STATUSES = (
    "unverified",
    "active",
    "temporarily_unavailable",
    "stale_candidate",
    "archived"
)


def initialize_inventory():

    authorization = verify_ml_authorization(STAGE, RUN_ID)

    rows, quarantine, receipt = _read_run(
        STAGE, RUN_ID, "real_data"
    )

    if receipt != authorization["dataset_sha256"]:
        raise PermissionError("Dataset mismatch")

    os.umask(0o077)

    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)

    if (
        ROOT.resolve() != ROOT
        or ROOT.stat().st_uid != os.getuid()
        or ROOT.stat().st_mode & 0o077
    ):
        raise PermissionError("Invalid inventory directory")

    if os.path.lexists(DB):
        if (
            not DB.is_file()
            or DB.is_symlink()
            or DB.stat().st_uid != os.getuid()
            or DB.stat().st_mode & 0o077
            or DB.stat().st_nlink != 1
        ):
            raise PermissionError("Invalid inventory database")

    now = datetime.now(timezone.utc).isoformat()

    counts = Counter(row["source_id"] for row in rows)

    db = sqlite3.connect(DB)

    inserted = 0

    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")

        db.execute("""
            CREATE TABLE IF NOT EXISTS listings (
                id TEXT PRIMARY KEY,
                source_listing_id TEXT NOT NULL UNIQUE,
                district TEXT NOT NULL,
                area_sqm REAL NOT NULL,
                asking_amount REAL NOT NULL,
                asking_currency TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN (
                    'unverified',
                    'active',
                    'temporarily_unavailable',
                    'stale_candidate',
                    'archived'
                )),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL,
                revision INTEGER NOT NULL DEFAULT 0,
                last_reason TEXT NOT NULL,
                absence_dates TEXT NOT NULL DEFAULT '[]',
                explicit_removal INTEGER NOT NULL DEFAULT 0,
                dataset_sha256 TEXT NOT NULL
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS inventory_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                listing_id TEXT NOT NULL,
                previous_status TEXT,
                new_status TEXT NOT NULL,
                revision INTEGER NOT NULL,
                occurred_at TEXT NOT NULL,
                reason TEXT NOT NULL,
                evidence_reference TEXT NOT NULL,
                operation_id TEXT NOT NULL,
                FOREIGN KEY(listing_id) REFERENCES listings(id)
            )
        """)

        for row in rows:

            sid = row["source_id"]

            if sid in quarantine or counts[sid] != 1:
                continue

            if detail_id(row["source_url"]) != sid:
                continue

            if row["asking_currency"] not in ("AMD", "USD"):
                continue

            listing_id = "wse:" + str(sid)

            cursor = db.execute("""
                INSERT OR IGNORE INTO listings (
                    id, source_listing_id, district,
                    area_sqm, asking_amount, asking_currency,
                    status, created_at, updated_at,
                    last_seen_at, last_reason, dataset_sha256
                )
                VALUES (
                    ?, ?, ?, ?, ?, ?, 'unverified',
                    ?, ?, ?, 'snapshot_imported', ?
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
                receipt
            ))

            if cursor.rowcount:

                inserted += 1

                db.execute("""
                    INSERT INTO inventory_history (
                        listing_id, previous_status,
                        new_status, revision, occurred_at,
                        reason, evidence_reference, operation_id
                    )
                    VALUES (
                        ?, NULL, 'unverified', 0, ?,
                        'snapshot_imported', ?, ?
                    )
                """, (
                    listing_id,
                    now,
                    receipt,
                    RUN_ID
                ))

        if verify_ml_authorization(STAGE, RUN_ID) != authorization:
            raise PermissionError("Authorization changed")

        total = db.execute(
            "SELECT COUNT(*) FROM listings"
        ).fetchone()[0]

        currencies = dict(db.execute("""
            SELECT asking_currency, COUNT(*)
            FROM listings
            GROUP BY asking_currency
        """).fetchall())

        statuses = dict(db.execute("""
            SELECT status, COUNT(*)
            FROM listings
            GROUP BY status
        """).fetchall())

        db.commit()

        return {
            "source": "WSE.AM",
            "inserted": inserted,
            "total": total,
            "currencies": currencies,
            "statuses": statuses
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
