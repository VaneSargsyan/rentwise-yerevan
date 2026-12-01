import os
import sqlite3
import json

from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager
from zoneinfo import ZoneInfo

from ..datasets.wse_weekly_policy import collection_allowed

ROOT = Path.home() / "Documents/RentWise-Private/Automation"
DB = ROOT / "wse_workflow.sqlite3"


@contextmanager
def connection(write=False):

    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)

    if (
        ROOT.resolve() != ROOT
        or ROOT.stat().st_uid != os.getuid()
        or ROOT.stat().st_mode & 0o077
    ):
        raise PermissionError("Invalid workflow directory")

    if not os.path.lexists(DB):

        if not write:
            raise FileNotFoundError("Workflow journal missing")

        try:
            fd = os.open(
                DB,
                os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                0o600
            )
            os.close(fd)
        except FileExistsError:
            pass

    if (
        not DB.is_file()
        or DB.is_symlink()
        or DB.stat().st_uid != os.getuid()
        or DB.stat().st_mode & 0o077
        or DB.stat().st_nlink != 1
    ):
        raise PermissionError("Invalid workflow database")

    mode = "rw" if write else "ro"

    db = sqlite3.connect(
        DB.as_uri() + "?mode=" + mode,
        uri=True,
        timeout=10
    )

    db.row_factory = sqlite3.Row

    try:
        if write:
            db.execute("BEGIN IMMEDIATE")
        else:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")

        yield db

        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def initialize():

    with connection(write=True) as db:

        db.execute("""
            CREATE TABLE IF NOT EXISTS attempts (
                id TEXT PRIMARY KEY,
                period_id TEXT NOT NULL UNIQUE,
                started_at TEXT NOT NULL,
                finished_at TEXT,
                status TEXT NOT NULL CHECK(status IN (
                    'started',
                    'succeeded',
                    'failed',
                    'interrupted'
                )),
                summary_json TEXT NOT NULL DEFAULT '{}',
                error_category TEXT
            )
        """)


def start_attempt():

    from ..governance.wse_weekly_authority import (
        verify_weekly_authorization
    )

    initialize()

    with connection(write=True) as db:

        authorization = verify_weekly_authorization()

        if authorization["decision"] != "allow":
            raise PermissionError("Collection not authorized")

        now = datetime.now(timezone.utc)

        local = now.astimezone(
            ZoneInfo("Asia/Yerevan")
        )

        if (
            local.weekday() != 3
            or local.hour != 12
            or local.minute != 5
        ):
            raise ValueError("Outside scheduled slot")

        year, week, _ = local.isocalendar()

        period = f"{year}-W{week:02d}"

        attempt_id = "wse-weekly-" + period.lower()

        running = db.execute("""
            SELECT 1 FROM attempts
            WHERE status='started'
        """).fetchone()

        if running:
            raise ValueError("Unfinished attempt exists")

        last = db.execute("""
            SELECT started_at FROM attempts
            ORDER BY started_at DESC
            LIMIT 1
        """).fetchone()

        last_at = (
            datetime.fromisoformat(last["started_at"])
            if last else None
        )

        if not collection_allowed(last_at, now):
            raise ValueError("Weekly interval not reached")

        exists = db.execute("""
            SELECT 1 FROM attempts
            WHERE period_id=?
        """, (period,)).fetchone()

        if exists:
            raise ValueError("Weekly attempt already exists")

        db.execute("""
            INSERT INTO attempts (
                id, period_id, started_at, status
            )
            VALUES (?, ?, ?, 'started')
        """, (
            attempt_id,
            period,
            now.isoformat()
        ))

        return attempt_id


def finish_attempt(
    attempt_id,
    status,
    summary=None,
    error_category=None
):

    if status not in (
        "succeeded", "failed", "interrupted"
    ):
        raise ValueError("Invalid final status")

    now = datetime.now(timezone.utc).isoformat()

    with connection(write=True) as db:

        cursor = db.execute("""
            UPDATE attempts
            SET status=?,
                finished_at=?,
                summary_json=?,
                error_category=?
            WHERE id=? AND status='started'
        """, (
            status,
            now,
            json.dumps(
                summary or {},
                ensure_ascii=False,
                allow_nan=False
            ),
            error_category,
            attempt_id
        ))

        if cursor.rowcount != 1:
            raise ValueError("Attempt cannot be finalized")


def list_attempts():

    with connection() as db:

        rows = db.execute("""
            SELECT * FROM attempts
            ORDER BY started_at DESC
        """).fetchall()

        result = []

        for row in rows:

            item = dict(row)

            item["summary"] = json.loads(
                item.pop("summary_json")
            )

            result.append(item)

        return result


def record_activation(attempt_id, activation):

    with connection(write=True) as db:

        row = db.execute("""
            SELECT summary_json
            FROM attempts
            WHERE id=? AND status='succeeded'
        """, (attempt_id,)).fetchone()

        if row is None:
            raise ValueError("Successful attempt required")

        summary = json.loads(row["summary_json"])

        summary.update({
            "model_activated": activation["model_activated"],
            "activation_status": activation["activation_status"],
            "active_model_version": activation.get(
                "active_model_version"
            )
        })

        db.execute("""
            UPDATE attempts
            SET summary_json=?
            WHERE id=? AND status='succeeded'
        """, (
            json.dumps(
                summary,
                ensure_ascii=False,
                allow_nan=False
            ),
            attempt_id
        ))
