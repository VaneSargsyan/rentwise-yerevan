import os
import re
import json
import hashlib
import tempfile
import joblib

from pathlib import Path
from datetime import datetime, timezone

from .ml_models import FEATURES

ROOT = Path.home() / "Documents/RentWise-Private/ML/versions"


def save_model_version(model, report):

    if (
        report["source"] != "WSE.AM"
        or report["mode"] != "educational_experimental"
        or report["validated_market_estimation"] is not False
        or report["features"] != list(FEATURES)
    ):
        raise ValueError("Invalid model report")

    receipt = report["dataset_sha256"]

    if not re.fullmatch(r"[a-f0-9]{64}", receipt):
        raise ValueError("Invalid dataset receipt")

    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)

    if (
        ROOT.resolve() != ROOT
        or ROOT.stat().st_uid != os.getuid()
        or ROOT.stat().st_mode & 0o077
    ):
        raise PermissionError("Unsafe model directory")

    now = datetime.now(timezone.utc)

    version = (
        now.strftime("%Y%m%dT%H%M%S%f")
        + "-"
        + receipt[:12]
    )

    artifact = {
        "model": model,
        "model_name": report["best_experimental_model"],
        "source": "WSE.AM",
        "features": list(FEATURES),
        "training_count": report["observations"],
        "dataset_sha256": receipt,
        "ingestion_run_id": report["ingestion_run_id"],
        "target": report["target"],
        "created_at": now.isoformat(),
        "mode": "educational_experimental",
        "validated_market_estimation": False
    }

    with tempfile.TemporaryDirectory(
        dir=ROOT,
        prefix=".pending-"
    ) as temporary:

        temp = Path(temporary)

        model_path = temp / "model.joblib"
        report_path = temp / "report.json"

        joblib.dump(model, model_path)

        # Store the model together with provenance metadata.
        joblib.dump(artifact, model_path)

        model_path.chmod(0o600)

        digest = hashlib.sha256(
            model_path.read_bytes()
        ).hexdigest()

        saved_report = {
            **report,
            "version": version,
            "created_at": now.isoformat(),
            "model_sha256": digest
        }

        report_path.write_text(
            json.dumps(
                saved_report,
                indent=2,
                ensure_ascii=False,
                allow_nan=False
            ),
            encoding="utf-8"
        )

        report_path.chmod(0o600)

        destination = ROOT / version

        destination.mkdir(mode=0o700)

        try:
            os.replace(
                model_path,
                destination / "model.joblib"
            )

            os.replace(
                report_path,
                destination / "report.json"
            )

        except Exception:
            for path in destination.iterdir():
                path.unlink()

            destination.rmdir()
            raise

    return {
        "version": version,
        "model_name": report["best_experimental_model"],
        "observations": report["observations"],
        "dataset_sha256": receipt,
        "model_sha256": digest,
        "saved": True
    }
