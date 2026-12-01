import time

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request
)

from pydantic import BaseModel
from typing import Literal

from .auth import require_admin, COOKIE_NAME
from .database import get_connection
from .security import SESSION_DURATION, hash_session_token

router = APIRouter(
    prefix="/api/admin/settings",
    tags=["Admin Settings"]
)


class Profile(BaseModel):
    id: int
    username: str
    role: Literal["admin", "editor"]


class SessionInfo(BaseModel):
    created_at: int
    expires_at: int
    duration_seconds: int


class SecurityInfo(BaseModel):
    password_algorithm: Literal["Argon2"] = "Argon2"
    minimum_password_length: Literal[12] = 12
    maximum_password_length: Literal[128] = 128
    local_access_only: Literal[True] = True


class DataConfiguration(BaseModel):
    review_configured: bool
    inventory_configured: bool
    workflow_configured: bool
    input_kind: Literal["synthetic_only"] = "synthetic_only"
    operational_authorization: Literal[False] = False


class SettingsResponse(BaseModel):
    profile: Profile
    session: SessionInfo
    security: SecurityInfo
    data: DataConfiguration
    timezone: Literal["Asia/Yerevan"] = "Asia/Yerevan"
    supported_languages: list[str]
    default_language: Literal["hy"] = "hy"
    read_only: Literal[True] = True


@router.get("", response_model=SettingsResponse)
def settings(
    request: Request,
    user=Depends(require_admin)
):
    if request.query_params:
        raise HTTPException(
            422,
            "Invalid query parameters"
        )

    token = request.cookies.get(COOKIE_NAME)
    now = int(time.time())

    with get_connection() as db:
        db.execute("PRAGMA query_only = ON")

        session = db.execute("""
            SELECT created_at, expires_at
            FROM sessions
            WHERE token_hash = ?
              AND user_id = ?
              AND revoked_at IS NULL
              AND expires_at > ?
        """, (
            hash_session_token(token),
            user["id"],
            now
        )).fetchone()

    if not session:
        raise HTTPException(
            401,
            "Invalid or expired session"
        )

    state = request.app.state

    return SettingsResponse(
        profile=Profile(**user),

        session=SessionInfo(
            created_at=session["created_at"],
            expires_at=session["expires_at"],
            duration_seconds=SESSION_DURATION
        ),

        security=SecurityInfo(),

        data=DataConfiguration(
            review_configured=bool(
                getattr(state, "synthetic_review_path", None)
            ),
            inventory_configured=bool(
                getattr(state, "synthetic_inventory_path", None)
            ),
            workflow_configured=bool(
                getattr(state, "synthetic_workflow_path", None)
            )
        ),

        supported_languages=["hy", "en", "ru"]
    )


from fastapi import Response
from pydantic import Field
from .auth import protect_write
from .security import hash_password, verify_password


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(
        min_length=1,
        max_length=128,
        repr=False
    )

    new_password: str = Field(
        min_length=12,
        max_length=128,
        repr=False
    )


@router.post("/password")
def change_password(
    body: PasswordChangeRequest,
    request: Request,
    response: Response,
    user=Depends(require_admin)
):
    protect_write(request)

    if body.current_password == body.new_password:
        raise HTTPException(
            422,
            "New password must be different"
        )

    token = request.cookies.get(COOKIE_NAME)
    changed = False

    with get_connection() as db:
        db.execute("BEGIN IMMEDIATE")

        now = int(time.time())

        account = db.execute("""
            SELECT u.password_hash
            FROM users u
            JOIN sessions s ON s.user_id = u.id
            WHERE u.id = ?
              AND u.is_active = 1
              AND u.role = 'admin'
              AND s.token_hash = ?
              AND s.revoked_at IS NULL
              AND s.expires_at > ?
        """, (
            user["id"],
            hash_session_token(token),
            now
        )).fetchone()

        if not account:
            raise HTTPException(
                401,
                "Invalid or expired session"
            )

        attempts = db.execute("""
            SELECT COUNT(*)
            FROM password_change_attempts
            WHERE user_id = ?
              AND created_at > ?
        """, (
            user["id"],
            now - 900
        )).fetchone()[0]

        if attempts >= 5:
            raise HTTPException(
                429,
                "Try again later"
            )

        valid = verify_password(
            body.current_password,
            account["password_hash"]
        )

        if not valid:
            db.execute("""
                INSERT INTO password_change_attempts
                (user_id, created_at)
                VALUES (?, ?)
            """, (user["id"], now))

        else:
            new_hash = hash_password(
                body.new_password
            )

            db.execute("""
                UPDATE users
                SET password_hash = ?
                WHERE id = ?
            """, (new_hash, user["id"]))

            db.execute("""
                UPDATE sessions
                SET revoked_at = ?
                WHERE user_id = ?
                  AND revoked_at IS NULL
            """, (now, user["id"]))

            db.execute("""
                DELETE FROM password_change_attempts
                WHERE user_id = ?
            """, (user["id"],))

            db.execute("""
                INSERT INTO audit_logs
                (user_id, action, created_at)
                VALUES (?, 'password_changed', ?)
            """, (user["id"], now))

            changed = True

    if not changed:
        raise HTTPException(
            401,
            "Incorrect current password"
        )

    response.delete_cookie(
        COOKIE_NAME,
        path="/api/admin",
        httponly=True,
        samesite="strict"
    )

    response.headers["Cache-Control"] = "no-store"

    return {
        "success": True,
        "reauthentication_required": True
    }
