"""Local educational experimental ML authorization."""

import os
import json
import hashlib
import stat

from pathlib import Path

from ..datasets.wse_experimental import (
    inspect_experimental_sample
)

EVIDENCE_SHA = (
    "582a7da5160a21968370064ef9e693e82"
    "e3eabe778372291e4ca26a9dd2b7e52"
)


def read_private_file(path):
    info = path.lstat()

    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_mode & 0o077
        or info.st_uid != os.getuid()
        or info.st_nlink != 1
    ):
        raise PermissionError("Unsafe private file")

    return path.read_bytes()


def verify_ml_authorization(stage_db, run_id):
    root = Path(
        os.environ["RENTWISE_WSE_AUTHORITY_DIR"]
    )

    repo = Path(__file__).resolve().parents[3]

    if (
        not root.is_absolute()
        or root.resolve() != root
        or root.is_relative_to(repo)
        or root.stat().st_mode & 0o077
        or root.stat().st_uid != os.getuid()
    ):
        raise PermissionError("Unsafe authority directory")

    if os.path.lexists(root / "revoked"):
        raise PermissionError("Authorization revoked")

    record = json.loads(read_private_file(
        root / "educational-ml-authorization.json"
    ))

    expected = {
        "schema_version": "1.0.0",
        "source": "WSE.AM",
        "purpose": "ml_training",
        "mode": "educational_experimental",
        "evidence_sha256": EVIDENCE_SHA,
        "message_ids": [88208, 88213, 88215, 88216],
        "run_id": run_id,
        "noncommercial": True,
        "local_only": True,
        "personal_data": False,
        "redistribution": False,
        "attribution_required": True,
        "target": "displayed_monthly_price_amd",
        "validated_market_estimation": False
    }

    for key, value in expected.items():
        if (
            type(record.get(key)) is not type(value)
            or record.get(key) != value
        ):
            raise PermissionError("Authorization mismatch")

    evidence = read_private_file(
        root / f"evidence-{EVIDENCE_SHA}.bin"
    )

    if hashlib.sha256(evidence).hexdigest() != EVIDENCE_SHA:
        raise PermissionError("Evidence integrity failure")

    report = inspect_experimental_sample(
        stage_db, run_id
    )

    if report["receipt_sha256"] != record["dataset_sha256"]:
        raise PermissionError("Dataset integrity failure")

    if (
        report["candidate_observations"]
        != record["candidate_observations"]
    ):
        raise PermissionError("Dataset membership mismatch")

    if os.path.lexists(root / "revoked"):
        raise PermissionError("Authorization revoked")

    return {
        "decision": "allow",
        "mode": "educational_experimental",
        "source": "WSE.AM",
        "candidate_observations": report[
            "candidate_observations"
        ],
        "dataset_sha256": report["receipt_sha256"],
        "validated_market_estimation": False
    }
