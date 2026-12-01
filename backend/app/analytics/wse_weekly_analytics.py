import os
import json
import hashlib

from pathlib import Path

from ..ingestion.wse_weekly_collector import verify_attempt
from ..ingestion.wse_weekly_storage import ROOT
from ..datasets.wse_staging import _read_run
from ..datasets.wse_dataset_builder import build_dataset

from ..governance.wse_ml_authority import (
    read_private_file,
    EVIDENCE_SHA
)

from .wse_model_retraining import retrain_model
from .wse_model_storage import save_model_version
from ..db.wse_review_update import update_review_queue


def verify_weekly_dataset(attempt_id):

    authority = verify_attempt(attempt_id)

    root = Path(
        os.environ["RENTWISE_WSE_AUTHORITY_DIR"]
    )

    record = json.loads(read_private_file(
        root / "educational-ml-authorization.json"
    ))

    expected = {
        "source": "WSE.AM",
        "purpose": "ml_training",
        "mode": "educational_experimental",
        "evidence_sha256": EVIDENCE_SHA,
        "noncommercial": True,
        "local_only": True,
        "personal_data": False,
        "redistribution": False,
        "validated_market_estimation": False
    }

    for key, value in expected.items():
        if (
            type(record.get(key)) is not type(value)
            or record.get(key) != value
        ):
            raise PermissionError("ML scope mismatch")

    evidence = read_private_file(
        root / f"evidence-{EVIDENCE_SHA}.bin"
    )

    if hashlib.sha256(evidence).hexdigest() != EVIDENCE_SHA:
        raise PermissionError("Evidence mismatch")

    path = ROOT / f"rentwise-wse-stage-{attempt_id}.sqlite3"

    rows, quarantine, receipt = _read_run(
        path, attempt_id, "real_data"
    )

    if verify_attempt(attempt_id) != authority:
        raise PermissionError("Authorization changed")

    return {
        "source": "WSE.AM",
        "dataset_sha256": receipt,
        "run_id": attempt_id,
        "mode": "educational_experimental",
        "validated_market_estimation": False
    }


def run_weekly_analytics(attempt_id):

    authorization = verify_weekly_dataset(attempt_id)

    path = ROOT / f"rentwise-wse-stage-{attempt_id}.sqlite3"

    dataset = build_dataset(
        path,
        attempt_id,
        authorization["dataset_sha256"]
    )

    if dataset["total"] < 20:

        return {
            "analytics_status": "insufficient_data",
            "eligible_observations": dataset["total"],
            "model_updated": False,
            "review_queue_updated": False
        }

    model, report = retrain_model(dataset)

    if verify_weekly_dataset(attempt_id) != authorization:
        raise PermissionError("Authorization changed")

    saved = save_model_version(model, report)

    reviews = update_review_queue(
        dataset,
        lambda: verify_weekly_dataset(attempt_id)
    )

    return {
        "analytics_status": "completed",
        "eligible_observations": dataset["total"],
        "model_version": saved["version"],
        "model_name": saved["model_name"],
        "model_saved": True,
        "model_activated": False,
        "review_queue_updated": True,
        **reviews
    }
