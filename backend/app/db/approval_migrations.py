"""Explicit governance schema migration. Importing this module performs no I/O.

No approval, verification, snapshot capture, or export operations are implemented here.
"""
import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .database import DB_PATH

VERSION = 1


def _timestamp(column):
    return f"{column} TEXT NOT NULL CHECK(julianday({column}) IS NOT NULL)"


def _hash(column):
    return (f"{column} TEXT NOT NULL CHECK(length({column})=64 "
            f"AND {column} NOT GLOB '*[^0-9a-f]*')")


TABLES = {
    "governance_schema_versions": """
        version INTEGER PRIMARY KEY CHECK(version > 0),
        checksum TEXT NOT NULL,
        applied_at TEXT NOT NULL CHECK(julianday(applied_at) IS NOT NULL)
    """,
    "source_permission_evidence": f"""
        id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id)) > 0),
        source TEXT NOT NULL CHECK(source='wse'),
        evidence_reference TEXT NOT NULL CHECK(length(trim(evidence_reference)) > 0),
        {_hash('evidence_sha256')},
        {_timestamp('recorded_at')},
        recorded_by TEXT NOT NULL CHECK(length(trim(recorded_by)) > 0),
        scope_summary TEXT NOT NULL CHECK(length(trim(scope_summary)) > 0),
        UNIQUE(source, evidence_sha256)
    """,
    "source_permission_grants": f"""
        id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id)) > 0),
        evidence_id TEXT NOT NULL REFERENCES source_permission_evidence(id),
        purpose TEXT NOT NULL CHECK(purpose='noncommercial_education'),
        permitted_uses_json TEXT NOT NULL CHECK(
            json_valid(permitted_uses_json) AND json_type(permitted_uses_json)='array'
            AND json_array_length(permitted_uses_json)>0),
        restrictions_json TEXT NOT NULL CHECK(
            json_valid(restrictions_json) AND json_type(restrictions_json)='object'),
        {_timestamp('coverage_start')},
        coverage_end TEXT CHECK(coverage_end IS NULL OR
            (julianday(coverage_end) IS NOT NULL AND julianday(coverage_end)>=julianday(coverage_start))),
        {_timestamp('effective_at')},
        expires_at TEXT CHECK(expires_at IS NULL OR
            (julianday(expires_at) IS NOT NULL AND julianday(expires_at)>julianday(effective_at))),
        {_timestamp('decided_at')},
        decided_by TEXT NOT NULL CHECK(length(trim(decided_by)) > 0),
        decision_reason TEXT NOT NULL CHECK(length(trim(decision_reason)) > 0)
    """,
    "source_permission_events": f"""
        id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id)) > 0),
        grant_id TEXT NOT NULL REFERENCES source_permission_grants(id),
        event_type TEXT NOT NULL CHECK(event_type IN ('withdrawn','superseded')),
        replacement_grant_id TEXT REFERENCES source_permission_grants(id),
        {_timestamp('effective_at')}, {_timestamp('recorded_at')},
        actor TEXT NOT NULL CHECK(length(trim(actor)) > 0),
        reason TEXT NOT NULL CHECK(length(trim(reason)) > 0),
        evidence_id TEXT REFERENCES source_permission_evidence(id),
        CHECK((event_type='withdrawn' AND replacement_grant_id IS NULL) OR
              (event_type='superseded' AND replacement_grant_id IS NOT NULL
               AND replacement_grant_id<>grant_id))
    """,
    "listing_observations": f"""
        id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id)) > 0),
        listing_id TEXT NOT NULL,
        ingestion_run_id TEXT NOT NULL,
        source_id TEXT NOT NULL CHECK(length(trim(source_id)) > 0),
        {_timestamp('observed_at')},
        snapshot_json TEXT NOT NULL CHECK(json_valid(snapshot_json) AND json_type(snapshot_json)='object'),
        {_hash('material_sha256')},
        snapshot_schema_version INTEGER NOT NULL CHECK(snapshot_schema_version > 0),
        capture_method TEXT NOT NULL CHECK(capture_method IN ('staging_reconstruction','ingestion_snapshot')),
        FOREIGN KEY(listing_id, ingestion_run_id) REFERENCES listing_provenance(listing_id, run_id),
        UNIQUE(listing_id, ingestion_run_id), UNIQUE(id, ingestion_run_id)
    """,
    "observation_verifications": f"""
        id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id)) > 0),
        observation_id TEXT NOT NULL,
        {_hash('material_sha256')},
        checklist_version INTEGER NOT NULL CHECK(checklist_version > 0),
        outcome TEXT NOT NULL CHECK(outcome IN ('passed','failed','needs_review')),
        checks_json TEXT NOT NULL CHECK(json_valid(checks_json) AND json_type(checks_json)='object'),
        {_timestamp('decided_at')},
        decided_by TEXT NOT NULL CHECK(length(trim(decided_by)) > 0),
        decision_method TEXT NOT NULL CHECK(decision_method IN ('automated','manual')),
        supersedes_id TEXT UNIQUE,
        FOREIGN KEY(observation_id, material_sha256) REFERENCES listing_observations(id, material_sha256),
        FOREIGN KEY(supersedes_id, observation_id) REFERENCES observation_verifications(id, observation_id),
        CHECK(supersedes_id IS NULL OR supersedes_id<>id),
        UNIQUE(id, observation_id)
    """,
    "feature_build_authorizations": f"""
        id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id)) > 0),
        ingestion_run_id TEXT NOT NULL REFERENCES ingestion_runs(id),
        permission_grant_id TEXT NOT NULL REFERENCES source_permission_grants(id),
        purpose TEXT NOT NULL CHECK(purpose IN ('statistical_analysis','ml_training','educational_presentation')),
        {_timestamp('evaluated_at')},
        policy_version INTEGER NOT NULL CHECK(policy_version > 0),
        outcome TEXT NOT NULL CHECK(outcome IN ('allowed','denied')),
        reason_codes_json TEXT NOT NULL CHECK(json_valid(reason_codes_json) AND json_type(reason_codes_json)='array'),
        UNIQUE(id, ingestion_run_id)
    """,
    "feature_build_members": """
        authorization_id TEXT NOT NULL,
        observation_id TEXT NOT NULL,
        verification_id TEXT NOT NULL,
        ingestion_run_id TEXT NOT NULL,
        PRIMARY KEY(authorization_id, observation_id),
        FOREIGN KEY(authorization_id, ingestion_run_id) REFERENCES feature_build_authorizations(id, ingestion_run_id),
        FOREIGN KEY(observation_id, ingestion_run_id) REFERENCES listing_observations(id, ingestion_run_id),
        FOREIGN KEY(verification_id, observation_id) REFERENCES observation_verifications(id, observation_id)
    """,
}

# Composite parent key binds verification to the exact immutable material hash.
TABLES['listing_observations'] += ", UNIQUE(id, material_sha256)"


def _statements():
    statements = [f"CREATE TABLE {name} ({body})" for name, body in TABLES.items()]
    for name in TABLES:
        for operation in ('UPDATE', 'DELETE'):
            statements.append(f"""CREATE TRIGGER {name}_no_{operation.lower()}
                BEFORE {operation} ON {name} BEGIN
                SELECT RAISE(ABORT, 'Governance records are append-only'); END""")
        # REPLACE can bypass delete triggers when recursive_triggers is off.
        key = 'version' if name == 'governance_schema_versions' else 'id'
        predicate = ("authorization_id=NEW.authorization_id AND observation_id=NEW.observation_id"
                     if name == 'feature_build_members' else f"{key}=NEW.{key}")
        statements.append(f"""CREATE TRIGGER {name}_no_replace BEFORE INSERT ON {name}
            WHEN EXISTS(SELECT 1 FROM {name} WHERE {predicate}) BEGIN
            SELECT RAISE(ABORT, 'Governance identity already exists'); END""")
    # Guard alternate unique-key REPLACE attacks as well as primary-key collisions.
    for name, predicate in (
        ('source_permission_evidence', 'source=NEW.source AND evidence_sha256=NEW.evidence_sha256'),
        ('listing_observations', 'listing_id=NEW.listing_id AND ingestion_run_id=NEW.ingestion_run_id'),
        ('observation_verifications', 'NEW.supersedes_id IS NOT NULL AND supersedes_id=NEW.supersedes_id'),
    ):
        statements.append(f"""CREATE TRIGGER {name}_no_unique_replace BEFORE INSERT ON {name}
            WHEN EXISTS(SELECT 1 FROM {name} WHERE {predicate}) BEGIN
            SELECT RAISE(ABORT, 'Governance unique key already exists'); END""")
    statements.append("""CREATE TRIGGER feature_build_members_require_passing_decisions
        BEFORE INSERT ON feature_build_members WHEN
        NOT EXISTS(SELECT 1 FROM feature_build_authorizations
                   WHERE id=NEW.authorization_id AND outcome='allowed') OR
        NOT EXISTS(SELECT 1 FROM observation_verifications
                   WHERE id=NEW.verification_id AND outcome='passed')
        BEGIN SELECT RAISE(ABORT, 'Build membership requires passing decisions'); END""")
    return tuple(statements)


STATEMENTS = _statements()
CHECKSUM = hashlib.sha256('\n'.join(STATEMENTS).encode()).hexdigest()


def _verify_schema(connection):
    for statement in STATEMENTS:
        name = statement.split()[2]
        stored = connection.execute('SELECT sql FROM sqlite_master WHERE name=?', (name,)).fetchone()
        if stored is None or ' '.join(stored[0].split()) != ' '.join(statement.split()):
            raise ValueError('Governance schema differs from recorded migration')


def migrate_governance(db_path):
    """Explicitly migrate an existing Phase 1 NON-production database atomically.

    No default path, implicit initialization, or automatic ingestion hook exists.
    Callers must stop concurrent schema/path changes during this operation.
    """
    if not str(db_path).strip():
        raise ValueError('An explicit database path is required')
    path = Path(db_path).expanduser().resolve(strict=True)
    production = DB_PATH.resolve()
    if path == production or (production.exists() and path.samefile(production)):
        raise ValueError('Production governance migrations are disabled')
    if not path.is_file():
        raise ValueError('An existing Phase 1 database is required')
    connection = sqlite3.connect(path.as_uri() + '?mode=rw', uri=True)
    try:
        connection.execute('PRAGMA foreign_keys=ON')
        with connection:
            connection.execute('BEGIN IMMEDIATE')
            required = {'listings', 'listing_provenance', 'ingestion_runs', 'listing_review_items',
                        'ingestion_schema_versions'}
            existing = {row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            if not required <= existing:
                raise ValueError('Phase 1 schema must already be migrated explicitly')
            if not connection.execute('SELECT 1 FROM ingestion_schema_versions WHERE version=1').fetchone():
                raise ValueError('Phase 1 migration version 1 is required')
            if 'governance_schema_versions' in existing:
                history = connection.execute('SELECT version,checksum FROM governance_schema_versions').fetchall()
                if history != [(VERSION, CHECKSUM)] or not TABLES.keys() <= existing:
                    raise ValueError('Unsupported or inconsistent governance migration history')
                _verify_schema(connection)
                return VERSION
            if TABLES.keys() & existing:
                raise ValueError('Unversioned governance tables already exist')
            for statement in STATEMENTS:
                connection.execute(statement)
            connection.execute('INSERT INTO governance_schema_versions VALUES (?,?,?)',
                               (VERSION, CHECKSUM, datetime.now(timezone.utc).isoformat()))
            _verify_schema(connection)
            if connection.execute('PRAGMA foreign_key_check').fetchone():
                raise ValueError('Foreign-key integrity check failed')
        return VERSION
    finally:
        connection.close()
