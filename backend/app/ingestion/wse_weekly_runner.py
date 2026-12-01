import fcntl
import os

from contextlib import contextmanager

from ..db.wse_workflow import (
    ROOT,
    initialize,
    start_attempt,
    finish_attempt
)

from .wse_weekly_collector import collect_weekly
from .wse_weekly_storage import store_weekly

from ..db.wse_inventory_update import update_inventory
from ..db.wse_inventory_cleanup import cleanup_inventory

from ..analytics.wse_weekly_analytics import run_weekly_analytics



@contextmanager
def workflow_lock():

    initialize()

    path = ROOT / "weekly-run.lock"

    fd = os.open(
        path,
        os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW,
        0o600
    )

    try:
        info = os.fstat(fd)

        if (
            info.st_uid != os.getuid()
            or info.st_mode & 0o077
            or info.st_nlink != 1
        ):
            raise PermissionError("Invalid workflow lock")

        fcntl.flock(
            fd,
            fcntl.LOCK_EX | fcntl.LOCK_NB
        )

        yield

    finally:
        os.close(fd)


def run_weekly():

    with workflow_lock():

        attempt_id = start_attempt()

        summary = {
            "source": "WSE.AM",
            "attempt_id": attempt_id
        }

        stage = "collection"

        try:
            batch = collect_weekly(attempt_id)

            summary["collected_observations"] = len(
                batch["listings"]
            )

            summary["quarantine_count"] = len(
                batch["quarantine"]
            )

            summary["coverage"] = batch["coverage"]

            stage = "storage"

            report = store_weekly(attempt_id, batch)

            summary["imported"] = report["imported"]

            from ..datasets.wse_staging import _read_run
            from .wse_weekly_storage import ROOT as STAGE_ROOT

            stage_path = (
                STAGE_ROOT
                / f"rentwise-wse-stage-{attempt_id}.sqlite3"
            )

            _, _, receipt = _read_run(
                stage_path, attempt_id, "real_data"
            )

            summary["dataset_sha256"] = receipt


            stage = "inventory_update"

            inventory = update_inventory(attempt_id)

            summary.update(inventory)

            stage = "inventory_cleanup"

            cleanup = cleanup_inventory(attempt_id)

            summary.update(cleanup)

            stage = "analytics"

            analytics = run_weekly_analytics(attempt_id)

            summary.update(analytics)


            finish_attempt(
                attempt_id,
                "succeeded",
                summary=summary
            )


        except (KeyboardInterrupt, SystemExit):

            finish_attempt(
                attempt_id,
                "interrupted",
                summary=summary,
                error_category=stage + "_interrupted"
            )

            raise

        except Exception:

            finish_attempt(
                attempt_id,
                "failed",
                summary=summary,
                error_category=stage + "_failed"
            )

            raise


        try:
            from ..datasets.wse_active_dataset import (
                activate_latest_successful_model
            )

            activation = activate_latest_successful_model()

            summary["model_activated"] = activation["activated"]
            summary["activation_status"] = activation["reason"]
            summary["active_model_version"] = activation["version"]

        except Exception:
            summary["model_activated"] = False
            summary["activation_status"] = "activation_failed"

        from ..db.wse_workflow import record_activation

        record_activation(attempt_id, summary)

        return summary
