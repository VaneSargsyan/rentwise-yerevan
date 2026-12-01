import re
import time
import sqlite3
from getpass import getpass

from .database import initialize_database, get_connection
from .security import hash_password


def main():
    initialize_database()

    username = input("Admin username: ").strip().lower()

    if not re.fullmatch(r"[a-z0-9_.-]{3,64}", username):
        print("Invalid username")
        return

    password = getpass("Password: ")
    confirmation = getpass("Confirm password: ")

    if password != confirmation:
        print("Passwords do not match")
        return

    if not 12 <= len(password) <= 128:
        print("Password must contain 12-128 characters")
        return

    hashed = hash_password(password)
    now = int(time.time())

    try:
        with get_connection() as db:
            cursor = db.execute("""
                INSERT INTO users
                (username, password_hash, role, is_active, created_at)
                VALUES (?, ?, 'admin', 1, ?)
            """, (username, hashed, now))

            db.execute("""
                INSERT INTO audit_logs
                (user_id, action, created_at)
                VALUES (?, 'admin_created', ?)
            """, (cursor.lastrowid, now))

        print("Admin account created successfully")

    except sqlite3.IntegrityError:
        print("Account already exists")


if __name__ == "__main__":
    main()
