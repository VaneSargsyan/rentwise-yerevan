import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4
)

SESSION_DURATION = 8 * 60 * 60


def hash_password(password: str) -> str:
    if not 12 <= len(password) <= 128:
        raise ValueError("Password must contain 12-128 characters")

    return password_hasher.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    if len(password) > 128:
        return False

    try:
        return password_hasher.verify(hashed, password)
    except (VerificationError, InvalidHashError):
        return False


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
