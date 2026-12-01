from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query, Request, HTTPException
from pydantic import BaseModel

from .auth import require_admin
from .database import get_connection

router = APIRouter(
    prefix="/api/admin/audit",
    tags=["Admin Activity Logs"],
    dependencies=[Depends(require_admin)]
)

Action = Literal[
    "admin_created",
    "login_success",
    "logout",
    "password_changed",
    "other"
]

ACTIONS = (
    "admin_created",
    "login_success",
    "logout",
    "password_changed",
    "other"
)

ACTION_SQL = """
    CASE
        WHEN a.action IN (
            'admin_created',
            'login_success',
            'logout',
            'password_changed'
        )
        THEN a.action
        ELSE 'other'
    END
"""


class AuditLog(BaseModel):
    id: int
    username: Optional[str]
    action: Action
    created_at: int


class AuditSummary(BaseModel):
    total: int
    action_counts: dict[Action, int]
    read_only: Literal[True] = True


class AuditList(BaseModel):
    logs: list[AuditLog]
    total: int
    limit: int
    offset: int
    read_only: Literal[True] = True


def validate_query(request, allowed):
    keys = list(request.query_params.keys())

    if any(
        key not in allowed or
        len(request.query_params.getlist(key)) != 1
        for key in keys
    ):
        raise HTTPException(422, "Invalid query parameters")


@router.get("/summary", response_model=AuditSummary)
def summary(request: Request):
    validate_query(request, set())

    counts = {action: 0 for action in ACTIONS}

    with get_connection() as db:
        db.execute("PRAGMA query_only = ON")

        rows = db.execute(f"""
            SELECT
                {ACTION_SQL} AS action,
                COUNT(*) AS total
            FROM audit_logs a
            GROUP BY 1
        """).fetchall()

        for row in rows:
            counts[row["action"]] = row["total"]

    return {
        "total": sum(counts.values()),
        "action_counts": counts,
        "read_only": True
    }


@router.get("/logs", response_model=AuditList)
def logs(
    request: Request,
    action: Optional[Action] = None,
    limit: int = Query(default=50, ge=1, le=50),
    offset: int = Query(default=0, ge=0, le=10000)
):
    validate_query(
        request,
        {"action", "limit", "offset"}
    )

    condition = ""
    params = []

    if action is not None:
        condition = f"WHERE ({ACTION_SQL}) = ?"
        params.append(action)

    with get_connection() as db:
        db.execute("PRAGMA query_only = ON")
        db.execute("BEGIN")

        total = db.execute(f"""
            SELECT COUNT(*)
            FROM audit_logs a
            {condition}
        """, params).fetchone()[0]

        rows = db.execute(f"""
            SELECT
                a.id,
                u.username,
                {ACTION_SQL} AS action,
                a.created_at
            FROM audit_logs a
            LEFT JOIN users u ON u.id = a.user_id
            {condition}
            ORDER BY a.created_at DESC, a.id DESC
            LIMIT ? OFFSET ?
        """, [*params, limit, offset]).fetchall()

    return {
        "logs": [dict(row) for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
        "read_only": True
    }
