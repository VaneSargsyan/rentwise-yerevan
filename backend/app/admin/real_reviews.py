import os
import re
import json
import sqlite3

from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager
from typing import Literal, Optional, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Query
from pydantic import BaseModel, Field, ConfigDict, field_validator

from .auth import require_admin, protect_write
from .listings import get_listings
from ..api.wse_prediction import STAGE, RUN_ID
from ..governance.wse_ml_authority import verify_ml_authorization
from ..datasets.wse_snapshot_registry import authorized_receipts


router = APIRouter(
    prefix="/api/admin/real-reviews",
    tags=["Real Reviews"]
)

DB = (
    Path.home()
    / "Documents/RentWise-Private/Reviews/wse_review_queue.sqlite3"
)

Status = Literal[
    "pending", "under_review", "resolved", "dismissed"
]

TRANSITIONS = {
    "pending": ["under_review", "dismissed"],
    "under_review": ["resolved", "dismissed"],
    "resolved": [],
    "dismissed": []
}


class ReviewPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Status
    expected_revision: int = Field(ge=0)
    request_id: str = Field(pattern=r"^[A-Za-z0-9_-]{8,80}$")
    note: Optional[str] = Field(default=None, max_length=500)

    @field_validator("note")
    @classmethod
    def validate_note(cls, value):
        if value is None:
            return None

        value = value.strip()

        if re.search(
            r'[@<>\x00-\x1f\x7f]|https?://|www\.|\d{5,}',
            value,
            re.I
        ):
            raise ValueError("Invalid note")

        return value or None


@contextmanager
def connection(write=False):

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
        raise HTTPException(503, "Review database unavailable")

    authorization = authorized_receipts()

    mode = "rw" if write else "ro"

    db = sqlite3.connect(
        DB.as_uri() + "?mode=" + mode,
        uri=True,
        timeout=5
    )

    db.row_factory = sqlite3.Row

    try:
        db.execute("PRAGMA foreign_keys=ON")

        if write:
            db.execute("BEGIN IMMEDIATE")
        else:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")

        yield db, authorization

        if authorized_receipts() != authorization:
            raise HTTPException(503, "Authorization changed")

        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def envelope(**values):
    return {
        "input_kind": "wse_real_snapshot",
        "source": "WSE.AM",
        "authenticated_reviewer": True,
        "fraud_confirmed": False,
        **values
    }


def listing_map(user):
    return {
        item["listing_id"]: item
        for item in get_listings(user=user)["listings"]
    }


def serialize(row, listings):
    evidence = json.loads(row["evidence_json"])
    if "area_sqm" not in evidence or "amd_per_sqm" not in evidence:
        raise HTTPException(503, "Historical evidence unavailable")

    return {
        "id": row["id"],
        "listing_id": row["listing_id"],
        "district": evidence["district"],
        "monthly_rent_amd": evidence["asking_price_amd"],
        "area_sqm": evidence["area_sqm"],
        "monthly_rent_per_sqm_amd": evidence["amd_per_sqm"],
        "estimated_price_amd": evidence["estimated_price_amd"],
        "deviation_pct": evidence["deviation_pct"],
        "reason_codes": evidence["reason_codes"],
        "evidence": {
            "classification": evidence["risk_flag"],
            "score": evidence["mad_score"],
            "reference_count": evidence["peer_count"]
        },
        "status": row["status"],
        "revision": row["revision"],
        "note": row["note"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"]
    }


def find_review(db, review_id, sha):

    if not re.fullmatch(r"wse-[0-9a-f]{24}", review_id):
        raise HTTPException(404, "Review not found")

    placeholders = ",".join("?" for _ in sha)
    row = db.execute(f"""
        SELECT * FROM reviews
        WHERE id=? AND dataset_sha256 IN (
            {placeholders}
        )
    """, (review_id, *sha)).fetchone()

    if row is None:
        raise HTTPException(404, "Review not found")

    return row


def events(db, review_id):
    rows = db.execute("""
        SELECT * FROM review_history
        WHERE review_id=?
        ORDER BY id DESC
        LIMIT 50
    """, (review_id,)).fetchall()

    return [{
        "id": row["id"],
        "previous_status": row["previous_status"],
        "new_status": row["new_status"],
        "occurred_at": row["created_at"],
        "actor_id": row["actor"],
        "note": row["note"]
    } for row in rows]


@router.get("")
def list_reviews(
    status: Optional[Status] = None,
    limit: int = Query(50, ge=1, le=50),
    user=Depends(require_admin)
):
    listings = listing_map(user)

    with connection() as (db, auth):

        where = "dataset_sha256 IN (" + ",".join("?" for _ in auth) + ")"
        params = list(auth)

        if status:
            where += " AND status=?"
            params.append(status)

        total = db.execute(
            "SELECT COUNT(*) FROM reviews WHERE " + where,
            params
        ).fetchone()[0]

        rows = db.execute(
            "SELECT * FROM reviews WHERE " + where
            + " ORDER BY created_at DESC, id LIMIT ?",
            params + [limit]
        ).fetchall()

        return envelope(
            total=total,
            reviews=[serialize(row, listings) for row in rows]
        )


@router.get("/{review_id}")
def detail(review_id: str, user=Depends(require_admin)):

    listings = listing_map(user)

    with connection() as (db, auth):

        row = find_review(
            db, review_id, auth
        )

        return envelope(
            review=serialize(row, listings),
            history=events(db, review_id)
        )


@router.get("/{review_id}/history")
def history(review_id: str, user=Depends(require_admin)):

    with connection() as (db, auth):

        find_review(
            db, review_id, auth
        )

        return envelope(events=events(db, review_id))


@router.patch("/{review_id}")
def update(
    review_id: str,
    body: ReviewPatch,
    request: Request,
    user=Depends(require_admin)
):
    protect_write(request)

    listings = listing_map(user)

    with connection(write=True) as (db, auth):

        row = find_review(
            db, review_id, auth
        )

        if row["revision"] != body.expected_revision:
            raise HTTPException(409, "Revision conflict")

        if body.status not in TRANSITIONS[row["status"]]:
            raise HTTPException(409, "Invalid transition")

        if body.status in ("resolved", "dismissed") and not body.note:
            raise HTTPException(422, "Note required")

        now = datetime.now(timezone.utc).isoformat()

        db.execute("""
            UPDATE reviews
            SET status=?, note=?, revision=revision+1,
                updated_at=?
            WHERE id=?
        """, (
            body.status,
            body.note or row["note"],
            now,
            review_id
        ))

        db.execute("""
            INSERT INTO review_history (
                review_id, previous_status,
                new_status, note, actor, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            review_id,
            row["status"],
            body.status,
            body.note or "",
            "admin:" + str(user["id"]),
            now
        ))

        updated = find_review(
            db, review_id, auth
        )

        return envelope(
            review=serialize(updated, listings),
            history=events(db, review_id)
        )
