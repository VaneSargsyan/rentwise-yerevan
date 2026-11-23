import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[3]
DB_PATH = BASE_DIR / "data" / "rentwise.db"


def get_connection(db_path=DB_PATH):
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def initialize_database(db_path=DB_PATH):
    with get_connection(db_path) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS listings (
                id TEXT PRIMARY KEY,
                district TEXT NOT NULL,
                area_sqm REAL,
                rooms INTEGER,
                floor INTEGER,
                total_floors INTEGER,
                condition TEXT,
                latitude REAL,
                longitude REAL,
                monthly_rent_amd REAL,
                source TEXT NOT NULL,
                source_url TEXT,
                collected_at TEXT,
                first_seen TEXT NOT NULL,
                last_seen TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1
                    CHECK (is_active IN (0, 1)),
                verification_status TEXT NOT NULL DEFAULT 'pending',
                usage_permission TEXT NOT NULL DEFAULT 'unknown'
            )
        """)


if __name__ == "__main__":
    initialize_database()
    print(f"Database initialized: {DB_PATH}")
