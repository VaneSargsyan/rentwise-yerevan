import os
import json
import hashlib

from pathlib import Path
from datetime import datetime, timezone

from .wse_ml_authority import read_private_file


def verify_weekly_authorization():

    root = Path(
        os.environ["RENTWISE_WSE_AUTHORITY_DIR"]
    )

    if (
        not root.is_absolute()
        or root.resolve() != root
        or root.stat().st_uid != os.getuid()
        or root.stat().st_mode & 0o077
        or os.path.lexists(root / "revoked")
    ):
        raise PermissionError("Invalid authority")

    record = json.loads(
        read_private_file(
            root / "weekly-authorization.json"
        )
    )

    expected = {
        "schema_version": "1.0.0",
        "decision_id": "wse-educational-weekly-20261127",
        "source": "WSE.AM",
        "purpose": "automated_recurring_collection",
        "operation": "recurring_snapshot",
        "scope": "yerevan-long-term-apartments",
        "transport": "bounded_html_catalog",
        "minimum_interval_days": 7,
        "max_catalog_requests": 2,
        "max_detail_requests": 30,
        "noncommercial": True,
        "local_only": True,
        "attribution_required": True,
        "personal_data": False,
        "redistribution": False,
        "archive_from_partial_sample": False
    }

    for key, value in expected.items():
        actual = record.get(key)

        if type(actual) is not type(value) or actual != value:
            raise PermissionError("Scope mismatch")

    digest = record["evidence_sha256"]

    if digest != (
        "582a7da5160a21968370064ef9e693e82e"
        "3eabe778372291e4ca26a9dd2b7e52"
    ):
        raise PermissionError("Evidence mismatch")

    if record["message_ids"] != [
        88208, 88213, 88215, 88216
    ]:
        raise PermissionError("Message reference mismatch")

    evidence = read_private_file(
        root / f"evidence-{digest}.bin"
    )

    if hashlib.sha256(evidence).hexdigest() != digest:
        raise PermissionError("Evidence digest mismatch")

    now = datetime.now(timezone.utc)

    valid_from = datetime.fromisoformat(
        record["valid_from"]
    )

    valid_until = datetime.fromisoformat(
        record["valid_until"]
    )

    if valid_from.isoformat() != "2026-12-03T08:05:00+00:00":
        raise PermissionError("Invalid start date")

    if valid_until.isoformat() != "2027-01-01T00:00:00+00:00":
        raise PermissionError("Invalid expiry date")

    if os.path.lexists(root / "revoked"):
        raise PermissionError("Authorization revoked")

    active = valid_from <= now < valid_until

    return {
        "source": "WSE.AM",
        "evidence_verified": True,
        "decision": "allow" if active else "deny",
        "reason": (
            "authorized" if active
            else "outside_authorization_period"
        ),
        "valid_from": valid_from.isoformat(),
        "valid_until": valid_until.isoformat(),
        "operation": "recurring_snapshot"
    }
