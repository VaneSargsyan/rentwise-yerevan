import os
import json
import tempfile

from pathlib import Path

from ..analytics.wse_model_registry import (
    inspect_model_version
)

from ..governance.wse_ml_authority import (
    verify_ml_authorization,
    read_private_file
)

from .wse_dataset_builder import build_dataset

ROOT = Path.home() / "Documents/RentWise-Private"

STAGE_ROOT = ROOT / "WSE-Stage"

INITIAL_STAGE = (
    STAGE_ROOT / "rentwise-wse-stage-initial.sqlite3"
)

INITIAL_RUN = "wse-yerevan-initial-pilot"

ACTIVE = ROOT / "ML/active-model.json"


def verify_initial_version(version):

    report = inspect_model_version(version)

    authorization = verify_ml_authorization(
        INITIAL_STAGE,
        INITIAL_RUN
    )

    if (
        report["ingestion_run_id"] != INITIAL_RUN
        or report["dataset_sha256"]
            != authorization["dataset_sha256"]
        or report["observations"]
            != authorization["candidate_observations"]
    ):
        raise PermissionError("Model dataset mismatch")

    return report, authorization


def activate_initial_model(version):

    report, authorization = verify_initial_version(version)

    parent = ACTIVE.parent

    if (
        parent.resolve() != parent
        or parent.stat().st_uid != os.getuid()
        or parent.stat().st_mode & 0o077
    ):
        raise PermissionError("Unsafe registry directory")

    record = {
        "schema_version": "1.0.0",
        "version": version,
        "run_id": INITIAL_RUN,
        "dataset_sha256": authorization["dataset_sha256"]
    }

    fd, name = tempfile.mkstemp(
        prefix=".active-",
        dir=parent
    )

    try:

        with os.fdopen(fd, "w") as handle:
            json.dump(record, handle, indent=2)
            handle.flush()
            os.fsync(handle.fileno())

        if verify_initial_version(version) != (
            report, authorization
        ):
            raise PermissionError("Authorization changed")

        os.replace(name, ACTIVE)

    finally:
        if os.path.exists(name):
            os.unlink(name)

    return record


def get_active_context():

    record = json.loads(read_private_file(ACTIVE))

    if record["schema_version"] != "1.0.0":
        raise ValueError("Invalid registry schema")

    if record["run_id"] != INITIAL_RUN:

        context = verify_weekly_version(
            record["version"]
        )

        if (
            context["run_id"] != record["run_id"]
            or context["authorization"]["dataset_sha256"]
                != record["dataset_sha256"]
        ):
            raise PermissionError("Registry mismatch")

        return context

    report, authorization = verify_initial_version(
        record["version"]
    )

    if (
        record["run_id"] != INITIAL_RUN
        or record["dataset_sha256"]
            != authorization["dataset_sha256"]
    ):
        raise PermissionError("Registry mismatch")

    return {
        "stage": INITIAL_STAGE,
        "run_id": INITIAL_RUN,
        "version": record["version"],
        "authorization": authorization,
        "report": report
    }


def get_active_dataset():

    context = get_active_context()

    dataset = build_dataset(
        context["stage"],
        context["run_id"],
        context["authorization"]["dataset_sha256"]
    )

    if (
        dataset["total"]
        != context["authorization"]["candidate_observations"]
    ):
        raise PermissionError("Dataset membership mismatch")

    if get_active_context() != context:
        raise PermissionError("Active context changed")

    return dataset


def verify_weekly_version(version):

    from ..db.wse_workflow import list_attempts
    from .wse_snapshot_registry import authorized_receipts

    report = inspect_model_version(version)

    run_id = report["ingestion_run_id"]

    attempts = list_attempts()

    matching = [
        item for item in attempts
        if item["id"] == run_id
        and item["status"] == "succeeded"
    ]

    if len(matching) != 1:
        raise PermissionError("Successful workflow required")

    summary = matching[0]["summary"]

    if (
        summary.get("analytics_status") != "completed"
        or summary.get("model_version") != version
        or summary.get("dataset_sha256") != report["dataset_sha256"]
        or summary.get("model_saved") is not True
        or summary.get("review_queue_updated") is not True
    ):
        raise PermissionError("Incomplete workflow")

    receipt = report["dataset_sha256"]

    if receipt not in authorized_receipts():
        raise PermissionError("Snapshot not authorized")

    stage = (
        STAGE_ROOT / f"rentwise-wse-stage-{run_id}.sqlite3"
    )

    dataset = build_dataset(
        stage, run_id, receipt
    )

    if (
        dataset["total"] < 20
        or dataset["total"] != report["observations"]
    ):
        raise ValueError("Dataset membership mismatch")

    return {
        "stage": stage,
        "run_id": run_id,
        "version": version,
        "authorization": {
            "dataset_sha256": receipt,
            "candidate_observations": dataset["total"],
            "validated_market_estimation": False
        },
        "report": report
    }


def activate_weekly_model(version):

    context = verify_weekly_version(version)

    record = {
        "schema_version": "1.0.0",
        "version": version,
        "run_id": context["run_id"],
        "dataset_sha256": context["authorization"]["dataset_sha256"]
    }

    parent = ACTIVE.parent

    if (
        parent.resolve() != parent
        or parent.stat().st_uid != os.getuid()
        or parent.stat().st_mode & 0o077
    ):
        raise PermissionError("Unsafe registry directory")

    fd, name = tempfile.mkstemp(
        prefix=".active-",
        dir=parent
    )

    try:

        with os.fdopen(fd, "w") as handle:
            json.dump(record, handle, indent=2)
            handle.flush()
            os.fsync(handle.fileno())

        if verify_weekly_version(version) != context:
            raise PermissionError("Context changed")

        os.replace(name, ACTIVE)

    finally:
        if os.path.exists(name):
            os.unlink(name)

    return record


def activate_latest_successful_model():

    from ..db.wse_workflow import list_attempts

    current = get_active_context()

    attempts = sorted(
        list_attempts(),
        key=lambda item: item["started_at"],
        reverse=True
    )

    for attempt in attempts:

        if attempt["status"] != "succeeded":
            continue

        summary = attempt["summary"]

        if summary.get("analytics_status") != "completed":
            continue

        version = summary.get("model_version")

        if not version:
            continue

        if version == current["version"]:
            return {
                "activated": False,
                "reason": "already_active",
                "version": version
            }

        context = verify_weekly_version(version)

        if (
            context["report"]["created_at"]
            <= current["report"]["created_at"]
        ):
            return {
                "activated": False,
                "reason": "older_model",
                "version": current["version"]
            }

        activate_weekly_model(version)

        return {
            "activated": True,
            "reason": "new_weekly_model",
            "version": version
        }

    return {
        "activated": False,
        "reason": "no_successful_weekly_model",
        "version": current["version"]
    }
