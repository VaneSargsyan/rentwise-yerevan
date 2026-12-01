import re

from pathlib import Path

from ..api.wse_prediction import STAGE, RUN_ID
from .wse_staging import _read_run

from ..governance.wse_ml_authority import (
    verify_ml_authorization
)

from ..db.wse_workflow import list_attempts

ROOT = Path.home() / "Documents/RentWise-Private/WSE-Stage"


def authorized_receipts():

    initial = verify_ml_authorization(
        STAGE, RUN_ID
    )

    receipts = {
        initial["dataset_sha256"]
    }

    for attempt in list_attempts():

        if attempt["status"] != "succeeded":
            continue

        run_id = attempt["id"]

        if not re.fullmatch(
            r"wse-weekly-\d{4}-w\d{2}", run_id
        ):
            continue

        path = ROOT / f"rentwise-wse-stage-{run_id}.sqlite3"

        if not path.is_file():
            continue

        rows, quarantine, receipt = _read_run(
            path, run_id, "real_data"
        )

        if attempt["summary"].get("dataset_sha256") != receipt:
            continue

        receipts.add(receipt)

    if verify_ml_authorization(STAGE, RUN_ID) != initial:
        raise PermissionError("Authorization changed")

    return tuple(sorted(receipts))
