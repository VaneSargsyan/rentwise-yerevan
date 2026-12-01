import os
import re
import sqlite3

from pathlib import Path

from .wse_catalog import Listing, detail_id

from .wse_catalog_storage import (
    staging_path,
    _write
)

from .wse_weekly_collector import verify_attempt

ROOT = (
    Path.home()
    / "Documents/RentWise-Private/WSE-Stage"
)


def store_weekly(attempt_id, batch):

    authorization = verify_attempt(attempt_id)

    if not re.fullmatch(
        r"wse-weekly-\d{4}-w\d{2}", attempt_id
    ):
        raise ValueError("Invalid attempt ID")

    if (
        batch["input_kind"] != "real_data"
        or batch["coverage"] != "bounded_partial_sample"
        or batch["stop_reason"] is not None
        or not 0 < len(batch["listings"]) <= 30
    ):
        raise ValueError("Invalid weekly batch")

    rows = batch["listings"]

    if any(
        type(row) is not Listing
        or detail_id(row.source_url) != row.source_id
        or row.location_precision != "district"
        or row.condition is not None
        or row.listing_status != "listed_in_catalog"
        for row in rows
    ):
        raise ValueError("Invalid observation")

    ids = [row.source_id for row in rows]

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate listings")

    quarantined = {
        row["source_id"]
        for row in batch["quarantine"]
    }

    if set(ids) & quarantined:
        raise ValueError("Quarantine conflict")

    if (
        ROOT.resolve() != ROOT
        or ROOT.stat().st_uid != os.getuid()
        or ROOT.stat().st_mode & 0o077
    ):
        raise PermissionError("Invalid storage directory")

    path = staging_path(
        ROOT / f"rentwise-wse-stage-{attempt_id}.sqlite3"
    )

    if verify_attempt(attempt_id) != authorization:
        raise PermissionError("Authorization changed")

    try:
        path.touch(mode=0o600, exist_ok=False)
    except FileExistsError:
        pass

    if (
        path.is_symlink()
        or not path.is_file()
        or path.stat().st_uid != os.getuid()
        or path.stat().st_mode & 0o077
        or path.stat().st_nlink != 1
    ):
        raise PermissionError("Invalid storage file")

    db = sqlite3.connect(
        path.as_uri() + "?mode=rw",
        uri=True,
        timeout=5
    )

    try:
        if verify_attempt(attempt_id) != authorization:
            raise PermissionError("Authorization changed")

        report = _write(
            db,
            attempt_id,
            batch,
            str(path)
        )

        return report

    finally:
        db.close()
