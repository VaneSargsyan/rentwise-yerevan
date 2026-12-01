import re
import time
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .database import get_connection
from .security import (
    hash_password,
    verify_password,
    generate_session_token,
    hash_session_token,
    SESSION_DURATION
)
from ..api.synthetic_reviews import local_only

router = APIRouter(prefix="/api/admin", tags=["Admin"])

COOKIE_NAME = "rentwise_admin_session"
MAX_ATTEMPTS = 5
ATTEMPT_WINDOW = 900
DUMMY_HASH = hash_password(secrets.token_urlsafe(32))


class LoginRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=1, max_length=128)


def protect_write(request):
    local_only(request)

    expected = "http://" + request.headers.get("host", "")

    if request.headers.get("origin") != expected:
        raise HTTPException(403, "Invalid origin")

    if request.headers.get("x-rentwise-admin") != "1":
        raise HTTPException(403, "Invalid request")


def current_user(request: Request):
    local_only(request)

    token = request.cookies.get(COOKIE_NAME)

    if not token or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
        raise HTTPException(401, "Authentication required")

    with get_connection() as db:
        user = db.execute("""
            SELECT u.id, u.username, u.role
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ?
              AND s.revoked_at IS NULL
              AND s.expires_at > ?
              AND u.is_active = 1
        """, (
            hash_session_token(token),
            int(time.time())
        )).fetchone()

    if not user:
        raise HTTPException(401, "Invalid or expired session")

    return dict(user)


def require_admin(user=Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admin access required")

    return user


@router.post("/login")
def login(body: LoginRequest, request: Request, response: Response):
    protect_write(request)

    username = body.username.strip().lower()

    if not re.fullmatch(r"[a-z0-9_.-]{3,64}", username):
        raise HTTPException(401, "Invalid credentials")

    now = int(time.time())
    token = None

    with get_connection() as db:
        db.execute("BEGIN IMMEDIATE")

        attempts = db.execute("""
            SELECT COUNT(*) FROM login_attempts
            WHERE success = 0
              AND created_at > ?
        """, (now - ATTEMPT_WINDOW,)).fetchone()[0]

        if attempts >= MAX_ATTEMPTS:
            raise HTTPException(429, "Try again later")

        user = db.execute("""
            SELECT * FROM users WHERE username = ?
        """, (username,)).fetchone()

        valid = verify_password(
            body.password,
            user["password_hash"] if user else DUMMY_HASH
        )

        success = bool(user and user["is_active"] and valid)

        db.execute("""
            INSERT INTO login_attempts
            (username, success, created_at)
            VALUES (?, ?, ?)
        """, (username, int(success), now))

        if success:
            token = generate_session_token()

            db.execute("""
                UPDATE sessions SET revoked_at = ?
                WHERE user_id = ? AND revoked_at IS NULL
            """, (now, user["id"]))

            db.execute("""
                INSERT INTO sessions
                (token_hash, user_id, created_at, expires_at)
                VALUES (?, ?, ?, ?)
            """, (
                hash_session_token(token),
                user["id"],
                now,
                now + SESSION_DURATION
            ))

            db.execute("""
                INSERT INTO audit_logs
                (user_id, action, created_at)
                VALUES (?, 'login_success', ?)
            """, (user["id"], now))

    if not token:
        raise HTTPException(401, "Invalid credentials")

    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=SESSION_DURATION,
        httponly=True,
        secure=False,
        samesite="strict",
        path="/api/admin"
    )

    response.headers["Cache-Control"] = "no-store"

    return {
        "id": user["id"],
        "username": user["username"],
        "role": user["role"]
    }


@router.get("/me")
def me(response: Response, user=Depends(current_user)):
    response.headers["Cache-Control"] = "no-store"
    return user


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    user=Depends(current_user)
):
    protect_write(request)

    token = request.cookies.get(COOKIE_NAME)
    now = int(time.time())

    with get_connection() as db:
        db.execute("""
            UPDATE sessions SET revoked_at = ?
            WHERE token_hash = ?
              AND revoked_at IS NULL
        """, (now, hash_session_token(token)))

        db.execute("""
            INSERT INTO audit_logs
            (user_id, action, created_at)
            VALUES (?, 'logout', ?)
        """, (user["id"], now))

    response.delete_cookie(
        COOKIE_NAME,
        path="/api/admin",
        httponly=True,
        samesite="strict"
    )

    response.headers["Cache-Control"] = "no-store"

    return {"success": True}
