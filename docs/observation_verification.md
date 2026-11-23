# Governance Step 3: observation capture and technical verification

Step 3 reuses governance schema v1, the Step 2 guarded transactional connections,
and Phase 1 run/provenance records. No schema migration, ingestion hook, permission
registration, feature-build eligibility, or export is added. Existing ingestion
never creates verification decisions. Legacy `verification_status` and
`usage_permission` are untouched.

Only temporary SQLite databases were used for implementation and tests. Production,
original staging, replay, and the 1,042 staging listings were not modified.

## Preview and explicit writes

From the repository root:

```sh
backend/venv/bin/python -B scripts/manage_observations.py --db TEMP_DB capture --metadata CAPTURE_JSON
backend/venv/bin/python -B scripts/manage_observations.py --db TEMP_DB verify --metadata VERIFY_JSON
```

Both commands are report-only unless explicitly repeated with `--commit`. Commit
revalidates within `BEGIN IMMEDIATE`; all failures roll back. No command creates or
migrates a database. Do not run write commands on real project databases yet.
The shared path guard blocks production and paths identified by `RENTWISE_STAGE_DB`
and `RENTWISE_REPLAY_DB`, including symlinks and hard links. Other paths cannot be
identified automatically; choose temporary databases explicitly. Keep protected
path environment variables intact. Concurrent filesystem/schema replacement is
outside this application guard's threat model.

Capture metadata has exactly `id`, `listing_id`, `ingestion_run_id`, `run_items`.
`run_items` must contain the original ordered sanitized Phase 1 `IngestionResult.items`
array, whose JSON SHA-256 must equal the selected run fingerprint. It is input
validation evidence, never stored or echoed by this command. Do not supply raw WSE
responses or contact data. If this artifact is unavailable, reconstruction is
refused. A listing timestamp alone cannot establish historical material values.
Do not synthesize an artifact from current listings to bypass this requirement.

Capture requires completed WSE run provenance, numeric WSE source identity,
matching listing/source IDs, timezone-aware collection/last-seen timestamps equal
to the run observation time, ordered run times, quality policy v1, and an accepted
artifact item with no errors or flags. Any rejected/quarantined review item for
that run/source excludes capture, even if its review status later changes.
Current material values must match the fingerprint-bound original artifact.
The standard Phase 1 quality checks must still pass. No historical backfill from
a later listing state is permitted.

Verify metadata has exactly `id`, `observation_id`, `decided_at`, `decided_by`, and
optional `supersedes_id`. IDs/reviewer IDs must be opaque tokens. Decision time
requires a timezone and cannot precede run completion. A new decision on the same
observation must explicitly supersede its latest decision, without backdating.
The application computes results; callers cannot submit a desired outcome.

## Snapshot and checklist v1

Snapshot v1 contains only source, numeric source ID, canonical district,
area, rooms, floor, total floors, latitude, longitude, monthly AMD rent, original
price/currency, and FX rate/unit/date/source. It excludes addresses, arbitrary
condition text, descriptions, names, phone numbers, emails, URLs, and contacts.
The FX source is restricted to the fixed CBA endpoint. Dates and district values
are validated against controlled formats/vocabulary.

Material SHA-256 hashes UTF-8 JSON with sorted keys, compact separators, canonical
finite decimal strings and fixed field names. Equivalent numbers (60, 60.0, 60.00)
hash identically. Every snapshot field participates, including original currency
and FX evidence. Run IDs and observation times are separate immutable links,
so identical property observations can share a material hash across runs.

Checklist v1 records source/rental scope inherited from accepted Phase 1 filtering,
required numeric values, canonical Yerevan districts and the Phase 1 broad coordinate
envelope, floor consistency, currency arithmetic and dated CBA provenance, quality
flags/quarantine exclusions, privacy, current material matching and observation
identity. USD conversion uses Phase 1 decimal rounding and an effective CBA date
within seven days on/before observation. AMD must have no FX conversion fields.
The coordinate envelope does not prove district membership. The stored CBA metadata
does not independently authenticate the provider response.

A technical pass is consistency checking only. It proves neither ownership,
availability, nor listing/property authenticity, and grants no usage permission.
Source permission remains a separate Step 2 policy decision. Step 3 deliberately
allows technical inspection without registering actual permission; it does not
perform any new collection or authorize downstream use.

## Freshness and immutable history

```sh
backend/venv/bin/python -B scripts/manage_observations.py --db TEMP_DB status --observation-id OBSERVATION_ID
```

This read-only command rechecks provenance, snapshot/hash integrity, current
material values and checklist version. Consumers must use this freshness check;
a historical `passed` row alone never establishes current technical verification.
A changed observation requires renewed verification. A later run needs its own
capture and explicit decision, even for identical values. Old passing decisions
remain immutable audit facts. A same-run material change can receive a failed
superseding decision; a run/time mismatch refuses verification outright. Fixes
require ingestion of a new run and a new observation, rather than rewriting history.
Append-only and replacement protection are provided by the unchanged Step 1 schema.

The run fingerprint detects accidental changes to the supplied historical artifact;
it is not a signature or protection against an actor rewriting Phase 1 tables.

## Validation and next read-only check

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_governance_migrations backend.tests.test_source_permissions backend.tests.test_observation_verification backend.tests.test_wse_ingestion -v
```

For the original unmigrated staging database, the next safe read-only command is:

```sh
backend/venv/bin/python -B scripts/manage_source_permission.py --db "$RENTWISE_STAGE_DB" status
```

It reports schema availability without migration. Feature-build eligibility and
Phase 2 exports remain deferred pending approval.
