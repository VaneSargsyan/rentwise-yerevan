# Governance Step 4: feature-build eligibility

This step adds run-specific eligibility and append-only authorization using the
existing governance schema. It does not migrate databases, register permission,
capture observations, verify listings, clean data, generate geographic features,
or export CSVs. Technical consistency is still distinct from ownership,
authenticity and availability. Legacy listing status strings are never consulted.

## Explicit preview and commit

```sh
backend/venv/bin/python -B scripts/authorize_features.py --db TEMP_DB --metadata REQUEST_JSON
```

The command is report-only by default. Add `--commit` only for an explicitly
reviewed temporary database request. Commit recomputes eligibility under the
shared Step 2 `BEGIN IMMEDIATE` transaction, then appends authorization and all
members atomically. Any error rolls back both. Nothing is migrated automatically.

Request keys are exactly:

- `id`: a new opaque authorization ID.
- `ingestion_run_id`: the completed WSE run's opaque ID.
- `purpose`: `statistical_analysis`, `ml_training`, or `educational_presentation`.
- `evaluated_at`: explicit timezone-aware evaluation timestamp.
- `noncommercial` and `excludes_personal_data`: explicit booleans.
- Optional `attribution`: explicit boolean, required true for presentation.

Metadata must contain no contact data, source responses, evidence correspondence,
paths, or arbitrary reasons. The report contains opaque IDs, material digests,
controlled reason codes, exclusion reasons, normalized timestamps and permission
policy results. No snapshot, coordinates, listing text, evidence reference, or
private evidence digest is printed. Errors never echo supplied metadata.

## Policy version 1

The selected run must be completed, WSE, and completed on/before evaluation with
consistent observation/start/completion dates. Permission is evaluated with the
unchanged Step 2 policy at the explicit evaluation time and run observation date:
coverage is inclusive, expiry exclusive, and effective withdrawal/supersession
blocks a grant. Overlapping eligible grants deny the request. The application
never follows supersession silently or chooses a convenient overlapping grant.
All known events apply conservatively, as in Step 2. Evaluation is deterministic
for a fixed database and request; it does not consult the wall clock. Operators
must supply the actual evaluation time when making an actual authorization.

Every accepted run provenance record is examined. The accepted count must match
run provenance. Current listing/provenance identity, timestamps, currency evidence,
quality checks and snapshot schema/hash must agree. A newer completed run for the
same listing makes the older selected run incompatible, including a same-time
replay. Any current-data/provenance or material incompatibility denies the whole
build; the operator cannot silently select the unaffected portion of a stale run.

Rejected/quarantined run/source records are excluded regardless of subsequent
review status. Current quality/review flags cannot be accepted by legacy status
strings. Missing observations or missing/incompatible decisions are excluded.
At least one eligible member is required. A compatible run may authorize a subset
when some records have not yet been captured or verified; the report counts those
exclusions via its `excluded` list. No record from another run can supply a member
or verification.

The sole latest unsuperseded verification must pass, match the exact observation
and hash, use checklist v1 and the Step 3 automated decision method, contain exactly
the expected true checks, and have a decision timestamp between run completion
and evaluation. Manual, outdated, malformed, failed, ambiguous, or future decisions
are excluded. An older passing decision is never used as a fallback. Snapshot
privacy and checklist calculations are recomputed using Step 3 functions.

## Audit behavior and schema limitation

An allowed commit stores policy version, run, purpose, evaluation time, selected
grant, controlled reason codes and exact observation/verification member pairs.
The material hash remains bound through immutable observation and verification
foreign keys. Duplicate authorization IDs fail explicitly; duplicate members
within an authorization are prevented by the existing primary key. A separately
identified authorization is a new audit decision, even for the same run/purpose.
Append-only and replacement protections remain unchanged.

The existing schema requires a non-null grant FK for **every** authorization row.
A denial with exactly one known grant candidate can be persisted referencing that
rejected candidate, with `outcome=denied` and no members. This does not approve the
grant. Missing grants or multiple rejected/ambiguous candidates produce a denied
preview, but explicit writes are refused because there is no honest unambiguous
grant reference to persist. No placeholder grant is created and no schema change
is introduced. The nested permission result identifies an actually allowed grant
only when permission is allowed.

Authorizations are decisions at their recorded evaluation time, not perpetual
rights. Later permission events or listing changes do not rewrite audit rows.
Any future export must reevaluate current permission, observation freshness and
eligibility; this step provides no export API or continuing-use guarantee. Phase 1
provenance is trusted as in Step 3; fingerprints are not signatures against an
actor rewriting Phase 1 tables directly.

## Safety and tests

All tests write only temporary SQLite databases. The shared Step 2 path guard
rejects production, `RENTWISE_STAGE_DB`, and `RENTWISE_REPLAY_DB`, including resolved
symlinks and same-file hard links, before a writable connection. Explicit existing
paths are required. Unknown project copies cannot be identified automatically;
keep protected environment variables intact and use temporary files only. No real
permission or authorization was registered. Original staging remains untouched.

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_governance_migrations backend.tests.test_source_permissions backend.tests.test_observation_verification backend.tests.test_feature_authorization backend.tests.test_wse_ingestion -v
```

Next read-only check for original unmigrated staging (no migration or approval):

```sh
backend/venv/bin/python -B scripts/manage_source_permission.py --db "$RENTWISE_STAGE_DB" status
```

Phase 2 cleaning and geographic feature exports require separate approval.
