"""Explicit additive Phase 1 migration; importing this module performs no I/O."""

MIGRATION_VERSION = 1
STATEMENTS = (
    """CREATE TABLE IF NOT EXISTS ingestion_schema_versions (
        version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS ingestion_runs (
        id TEXT PRIMARY KEY, source TEXT NOT NULL, started_at TEXT NOT NULL,
        completed_at TEXT NOT NULL, observed_at TEXT NOT NULL,
        origin TEXT NOT NULL CHECK(origin IN ('fixture','live')),
        fingerprint TEXT NOT NULL, status TEXT NOT NULL CHECK(status = 'completed'),
        completeness_verified INTEGER NOT NULL DEFAULT 0 CHECK(completeness_verified = 0),
        summary_json TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS listing_provenance (
        listing_id TEXT NOT NULL REFERENCES listings(id),
        run_id TEXT NOT NULL REFERENCES ingestion_runs(id),
        source_id TEXT NOT NULL, original_price TEXT NOT NULL,
        original_currency TEXT NOT NULL CHECK(original_currency IN ('AMD','USD')),
        fx_rate TEXT, fx_unit TEXT, fx_date TEXT, fx_source TEXT,
        PRIMARY KEY(listing_id, run_id))""",
    """CREATE TABLE IF NOT EXISTS listing_review_items (
        id INTEGER PRIMARY KEY, run_id TEXT NOT NULL REFERENCES ingestion_runs(id),
        source_id TEXT, outcome TEXT NOT NULL CHECK(outcome IN ('rejected','quarantined')),
        sanitized_record_json TEXT NOT NULL, reasons_json TEXT NOT NULL,
        related_ids_json TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending')""",
)


def migrate(connection, applied_at):
    if not connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='listings'").fetchone():
        raise ValueError("Initialize the existing listings schema explicitly before migration")
    for statement in STATEMENTS:
        connection.execute(statement)
    connection.execute("INSERT OR IGNORE INTO ingestion_schema_versions VALUES (?, ?)",
                       (MIGRATION_VERSION, applied_at))
