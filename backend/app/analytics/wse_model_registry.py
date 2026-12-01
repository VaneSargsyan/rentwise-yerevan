import os
import re
import json
import hashlib

from .wse_model_storage import ROOT

from ..governance.wse_ml_authority import (
    read_private_file
)


def inspect_model_version(version):

    if not re.fullmatch(
        r"\d{8}T\d{12}-[a-f0-9]{12}",
        version
    ):
        raise ValueError("Invalid model version")

    directory = ROOT / version

    if (
        directory.resolve() != directory
        or directory.stat().st_uid != os.getuid()
        or directory.stat().st_mode & 0o077
    ):
        raise PermissionError("Unsafe model directory")

    report = json.loads(
        read_private_file(directory / "report.json")
    )

    model_bytes = read_private_file(
        directory / "model.joblib"
    )

    digest = hashlib.sha256(
        model_bytes
    ).hexdigest()

    if digest != report["model_sha256"]:
        raise ValueError("Model integrity mismatch")

    if (
        report["version"] != version
        or report["source"] != "WSE.AM"
        or report["mode"] != "educational_experimental"
        or report["validated_market_estimation"] is not False
        or version.split("-")[-1] !=
            report["dataset_sha256"][:12]
    ):
        raise ValueError("Model metadata mismatch")

    return report


def list_model_versions():

    if not ROOT.exists():
        return []

    versions = []

    for directory in sorted(
        ROOT.iterdir(),
        reverse=True
    ):

        if not re.fullmatch(
            r"\d{8}T\d{12}-[a-f0-9]{12}",
            directory.name
        ):
            continue

        report = inspect_model_version(
            directory.name
        )

        versions.append({
            "version": report["version"],
            "model_name": report["best_experimental_model"],
            "observations": report["observations"],
            "dataset_sha256": report["dataset_sha256"],
            "ingestion_run_id": report["ingestion_run_id"],
            "created_at": report["created_at"],
            "integrity_verified": True
        })

    return versions
