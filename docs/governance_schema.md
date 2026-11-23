# Governance Step 1: schema only

This change provides an explicit additive migration and temporary-database tests.
It does not approve permissions, verify listings, capture observations, export
features, or modify Phase 1 ingestion. No real database has been migrated.

## Explicit migration boundary

`backend.app.db.approval_migrations.migrate_governance(db_path)` requires an explicit
existing file path and an already initialized/migrated Phase 1 database. There is
no automatic startup/import hook or command-line entry point. Missing paths are
not created. Production `DB_PATH`, resolved symlinks, and same-file hard links are
rejected before a writable connection is opened. Stop concurrent writers and
path/schema changes before using this API. This is a path guard, not a security
boundary against a process deliberately replacing files or dropping triggers.

Only temporary test databases are authorized for this implementation step. Do not
call this function on production, original staging, or replay databases yet.

The migration uses `mode=rw`, enables foreign keys, and runs all DDL and version
bookkeeping in one `BEGIN IMMEDIATE` transaction. Failure rolls back the migration.
Reapplication checks version, statement checksum, and installed table/trigger
definitions, then makes no changes. Unexpected/unversioned tables or schema drift
fail closed; they are not silently repaired. Existing Phase 1 tables and records
are unchanged. The governance version ledger is separate from the Phase 1 ledger.

## Tables

| Table | Purpose and principal constraints |
|---|---|
| `governance_schema_versions` | Positive version PK, migration checksum, actual applied timestamp. |
| `source_permission_evidence` | WSE source, nonempty private reference, lowercase SHA-256, reviewer/time, scope summary; unique source/evidence hash. No correspondence body column. |
| `source_permission_grants` | Evidence FK, noncommercial educational purpose, nonempty permitted-use JSON array, restriction JSON object, coverage/effective/decision dates, reviewer and reason. Nullable expiry/end with date ordering checks. |
| `source_permission_events` | Grant FK, withdrawal or supersession, effective/recorded timestamps, actor/reason, optional evidence FK. Supersession requires a different replacement grant; withdrawal forbids one. |
| `listing_observations` | Composite FK to accepted listing/run provenance, original source ID, observation timestamp, JSON snapshot object, material hash, schema version, capture method; unique listing/run. |
| `observation_verifications` | Composite FK to the exact observation/material hash, versioned checklist/results, passed/failed/needs_review outcome, actor/time/method; optional same-observation supersession with no self-reference or branching. |
| `feature_build_authorizations` | Run/grant FKs, requested purpose, evaluation time, policy version, allowed/denied decision and reason array. |
| `feature_build_members` | Unique authorization/observation; composite FKs enforce matching run and verification observation; insertion requires allowed authorization and passed verification. |

Timestamps must be parseable by SQLite `julianday`; operational UTC/timezone
normalization belongs to later command validation. Hashes have format checks;
the database does not calculate hashes or prove evidence authenticity. JSON checks
validate shape, not correspondence scope or snapshot privacy. Those evaluations
remain Step 2 responsibilities. Nullable expiry means unspecified, not an inferred
unlimited right to use the data.

## Append-only audit behavior

All governance rows, including evidence, membership and migration history, reject
UPDATE and DELETE. Identity-collision inserts reject even `INSERT OR REPLACE` with
`recursive_triggers=OFF`. Alternate unique-key replacement attacks are also blocked.
Corrections require new rows: a replacement grant plus a supersession event, or a
new verification referencing the prior decision. Existing decisions remain intact.
Withdrawal is a new event; it never rewrites the original grant. Repeated migration
calls are idempotent; repeated business decisions are not silently deduplicated.

Expiry/withdrawal evaluation, authorized-use membership, latest-decision selection,
source/observation consistency, rejected/quarantined exclusion, capture privacy,
technical checklist execution, and material-change re-verification are **not
implemented in Step 1**. FKs and hashes supply structural links for those policies;
their presence alone does not make data eligible. Legacy listing statuses remain
untouched. SQL clients must enable foreign keys, as the migration and tests do.

## Review and tests

Run from the repository root:

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_governance_migrations -v
```

Tests use `TemporaryDirectory` only. They cover explicit paths, production alias
rejection before connection, no import I/O, Phase 1 prerequisites, additive and
idempotent migration, DDL rollback, append-only triggers, replacement protection,
JSON/date/outcome constraints, hash/run/verification links, denied/failed build
decisions, drift detection, SQLite integrity, and foreign keys.

The four pre-existing errors in `backend/tests/test_price_index.py` remain separate:
`test_empty_dataset`, `test_invalid_values`, `test_single_listing`, and
`test_valid_statistics`. Their listing-CSV inputs do not match the published-index
service's required columns. Neither these tests nor that service is changed.
