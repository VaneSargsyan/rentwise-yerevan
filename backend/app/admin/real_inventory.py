import os
import json
import sqlite3

from contextlib import contextmanager
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from .auth import require_admin
from ..db.wse_inventory import DB
from ..api.wse_prediction import STAGE, RUN_ID
from ..governance.wse_ml_authority import verify_ml_authorization
from ..datasets.wse_snapshot_registry import authorized_receipts


router = APIRouter(
    prefix="/api/admin/real-inventory",
    tags=["Real Inventory"],
    dependencies=[Depends(require_admin)]
)

Status = Literal[
    "unverified",
    "active",
    "temporarily_unavailable",
    "stale_candidate",
    "archived"
]


@contextmanager
def connection():

    try:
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
            raise PermissionError()

        authorization = authorized_receipts()

        db = sqlite3.connect(
            DB.as_uri() + "?mode=ro",
            uri=True,
            timeout=5
        )

        db.row_factory = sqlite3.Row

        try:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")

            yield db, authorization

            if authorized_receipts() != authorization:
                raise PermissionError()

        finally:
            db.close()

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            503, "Inventory unavailable"
        ) from None


def envelope(**values):
    return {
        "schema_version": "1.0.0",
        "input_kind": "wse_real_snapshot",
        "source": "WSE.AM",
        "mutable_via_api": False,
        **values
    }


def serialize(row):
    data = dict(row)

    data["absence_dates"] = json.loads(
        data["absence_dates"]
    )

    data["explicit_removal"] = bool(
        data["explicit_removal"]
    )

    data["monthly_rent_amd"] = (
        data["asking_amount"]
        if data["asking_currency"] == "AMD"
        else None
    )

    data["original_currency_verified"] = False

    return data


def find_listing(db, listing_id, sha):
    placeholders = ",".join("?" for _ in sha)
    row = db.execute(f"""
        SELECT * FROM listings
        WHERE id=? AND dataset_sha256 IN (
            {placeholders}
        )
    """, (listing_id, *sha)).fetchone()

    if row is None:
        raise HTTPException(404, "Listing not found")

    return row


@router.get("")
def list_inventory(
    status: Optional[Status] = None,
    limit: int = Query(50, ge=1, le=50),
    offset: int = Query(0, ge=0, le=1000)
):

    with connection() as (db, sha):

        where = "dataset_sha256 IN (" + ",".join("?" for _ in sha) + ")"
        params = list(sha)

        if status:
            where += " AND status=?"
            params.append(status)

        total = db.execute(
            "SELECT COUNT(*) FROM listings WHERE " + where,
            params
        ).fetchone()[0]

        rows = db.execute(
            "SELECT * FROM listings WHERE " + where
            + " ORDER BY last_seen_at DESC, id LIMIT ? OFFSET ?",
            params + [limit, offset]
        ).fetchall()

        return envelope(
            total=total,
            listings=[serialize(row) for row in rows],
            limit=limit,
            offset=offset
        )


@router.get("/{listing_id}")
def get_listing(listing_id: str):

    with connection() as (db, sha):

        row = find_listing(db, listing_id, sha)

        return envelope(listing=serialize(row))


@router.get("/{listing_id}/history")
def get_history(
    listing_id: str,
    limit: int = Query(50, ge=1, le=50),
    offset: int = Query(0, ge=0, le=1000)
):

    with connection() as (db, sha):

        find_listing(db, listing_id, sha)

        total = db.execute("""
            SELECT COUNT(*) FROM inventory_history
            WHERE listing_id=?
        """, (listing_id,)).fetchone()[0]

        rows = db.execute("""
            SELECT * FROM inventory_history
            WHERE listing_id=?
            ORDER BY id DESC
            LIMIT ? OFFSET ?
        """, (listing_id, limit, offset)).fetchall()

        return envelope(
            total=total,
            events=[dict(row) for row in rows],
            limit=limit,
            offset=offset
        )
