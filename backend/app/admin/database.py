import os
import sqlite3
from pathlib import Path
from contextlib import contextmanager

ADMIN_DIR = Path.home() / ".rentwise-admin"
DB_PATH = ADMIN_DIR / "admin.sqlite3"


@contextmanager
def get_connection():
    ADMIN_DIR.mkdir(mode=0o700, exist_ok=True)

    if ADMIN_DIR.is_symlink() or DB_PATH.is_symlink():
        raise RuntimeError("Unsafe admin database path")

    os.chmod(ADMIN_DIR, 0o700)

    fd = os.open(
        DB_PATH,
        os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW,
        0o600
    )
    os.close(fd)
    os.chmod(DB_PATH, 0o600)

    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database():
    with get_connection() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'admin'
                    CHECK(role IN ('admin', 'editor')),
                is_active INTEGER NOT NULL DEFAULT 1
                    CHECK(is_active IN (0, 1)),
                created_at INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at INTEGER NOT NULL,
                expires_at INTEGER NOT NULL,
                revoked_at INTEGER,
                FOREIGN KEY(user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                action TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS login_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                success INTEGER NOT NULL
                    CHECK(success IN (0, 1)),
                created_at INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS password_change_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                created_at INTEGER NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            );

            CREATE INDEX IF NOT EXISTS idx_password_change_attempts
            ON password_change_attempts(user_id, created_at);

            CREATE INDEX IF NOT EXISTS idx_sessions_user
            ON sessions(user_id);

            CREATE INDEX IF NOT EXISTS idx_login_attempts
            ON login_attempts(username, created_at);
        """)
