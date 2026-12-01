import os
import subprocess
import sys

from typing import Literal, Optional

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query
)

from .auth import require_admin
from ..db.wse_workflow import list_attempts
from ..datasets.wse_weekly_policy import policy
from ..governance.wse_weekly_authority import (
    verify_weekly_authorization
)

router = APIRouter(
    prefix="/api/admin/real-automation",
    tags=["Real Automation"],
    dependencies=[Depends(require_admin)]
)

Status = Literal[
    "started",
    "succeeded",
    "failed",
    "interrupted"
]


def envelope(**values):

    return {
        "schema_version": "1.0.0",
        "input_kind": "wse_real_workflow",
        "source": "WSE.AM",
        "mutable_via_api": False,
        **values
    }


def read_attempts():

    try:
        return list_attempts()

    except Exception:
        raise HTTPException(
            503, "Workflow unavailable"
        ) from None



def scheduler_is_active():

    if sys.platform != "darwin":
        return False

    try:
        result = subprocess.run(
            [
                "/bin/launchctl",
                "print",
                f"gui/{os.getuid()}/am.rentwise.weekly"
            ],
            capture_output=True,
            timeout=3,
            check=False
        )

        return result.returncode == 0

    except (OSError, subprocess.TimeoutExpired):
        return False


@router.get("/summary")
def get_summary():

    attempts = read_attempts()

    schedule = policy()

    try:
        authority = verify_weekly_authorization()

    except Exception:
        authority = {
            "decision": "deny",
            "reason": "authority_unavailable",
            "evidence_verified": False
        }

    counts = {
        status: sum(
            item["status"] == status
            for item in attempts
        )
        for status in (
            "started",
            "succeeded",
            "failed",
            "interrupted"
        )
    }

    return envelope(
        total=len(attempts),
        counts=counts,
        schedule=schedule,
        authorization=authority,
        scheduler_activated=scheduler_is_active(),
        last_attempt=attempts[0] if attempts else None
    )


@router.get("/attempts")
def get_attempts(
    status: Optional[Status] = None,
    limit: int = Query(50, ge=1, le=50),
    offset: int = Query(0, ge=0, le=1000)
):

    attempts = read_attempts()

    if status:
        attempts = [
            item for item in attempts
            if item["status"] == status
        ]

    return envelope(
        total=len(attempts),
        attempts=attempts[offset:offset + limit],
        limit=limit,
        offset=offset
    )


@router.get("/attempts/{attempt_id}")
def get_attempt(attempt_id: str):

    for item in read_attempts():

        if item["id"] == attempt_id:
            return envelope(attempt=item)

    raise HTTPException(
        404, "Workflow attempt not found"
    )
