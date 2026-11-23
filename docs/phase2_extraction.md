# Phase 2, Implementation Step 1: read-only extraction and cleaning

This implementation extracts an in-memory Pandas DataFrame and safe preview report.
It does not export a CSV, migrate/write any database, authorize builds, register
permission, verify listings, add geographic features, train models, or modify the
frontend. All new tests use synthetic temporary databases. No actual WSE permission
or authorization of the 1,042 staging listings was created.

## Read-only preview

Set the variables to an existing database, completed run, existing authorization,
and actual timezone-aware evaluation time:

```sh
backend/venv/bin/python -B scripts/preview_rental_dataset.py \
  --db "$RENTWISE_DATASET_DB" \
  --run-id "$RENTWISE_RUN_ID" \
  --authorization-id "$RENTWISE_AUTHORIZATION_ID" \
  --purpose statistical_analysis \
  --evaluated-at "$RENTWISE_EVALUATED_AT" \
  --noncommercial --exclude-personal-data
```

Presentation also requires `--attribution`. These declarations describe the intended
use; they do not establish a real permission grant. All three Step 4 educational
purposes are supported; choosing `ml_training` does not train a model.

The CLI prints row count, fixed output columns, controlled reason codes and reason
counts, policy/cleaning versions, normalized request identity/time, and a dataset
SHA-256. It prints no dataset rows or evidence references. Exit status is 0 for a
ready report, 2 for an evaluated denial, and 1 for invalid inputs, missing files,
unavailable schema, or incompatible malformed records. Errors are generic and do
not echo input metadata. No database is created or implicitly migrated. The original
unmigrated staging database therefore cannot yield data through this command.

There is deliberately no `--commit`, output path, or CSV export action in this step.
The digest serializes CSV in memory only. Local export requires separate work and
an explicit action after a preview; an old preview will not authorize future export.

## Access boundary

`backend.app.datasets.extraction.extract_dataset` requires an explicit database
path, run ID, authorization ID, educational purpose and evaluation time. It returns
`(frame, report)`. It uses the existing guarded `permission_connection` with SQLite
`mode=ro`, `query_only=ON` and one transaction. Schema verification, authorization,
current permission, provenance, technical decisions and extraction share a consistent
snapshot. No secondary connection is opened to fetch rows after the gate.

The authorization must be allowed, use the current Step 4 policy, match the requested
run/purpose, and not postdate evaluation. The existing Step 4 evaluator rechecks
permission and run/observation/verification freshness inside that transaction. Its
new internal `check_identity=False` option only skips the new-write identity collision
check for this existing authorization; all eligibility checks still execute. Existing
authorization writes retain their original identity checks.

Current permission must select the exact grant referenced by the authorization.
Missing, expired, withdrawn, superseded, ambiguous or newly replaced grants cannot
be bypassed. Explicit evaluation time must reflect the actual extraction time.
As in Steps 2–4, results are deterministic for a fixed request and database; all
known effective events are applied conservatively. No wall clock is consulted.

Only stored authorization members can enter the frame. Each member must match the
selected run, exact observation, exact verification, and exact immutable material
hash, and remain among Step 4's currently eligible pairs. A new verification does
not replace the stored verification silently. A newly eligible observation is not
added to an old authorization. Both require a new authorization where appropriate.
A current run/material/provenance incompatibility denies extraction as required by
Step 4. Legacy `verification_status` and `usage_permission` never establish access.

An evaluated denial returns the fixed-schema empty DataFrame with reason codes;
it never falls back to unverified/current listings to obtain nonempty data.
Malformed input/schema failures raise an error and the CLI refuses output. Per-record
exclusions report controlled codes for stale membership, records outside authorization,
rejected/quarantined run records, Step 4 eligibility exclusions, and cleaning failures.
Reason counts are diagnostic events and may overlap; they are not disjoint row totals.

## Cleaning version 1 and output schema

The projection contains only:

- Authorization ID, run ID, observation ID, verification ID, namespaced listing ID,
  observation timestamp and immutable material SHA-256.
- WSE source and numeric original source ID, canonical district, area, rooms, floor,
  total floors, latitude, longitude and monthly rent in AMD.
- Original price/currency, FX rate/unit/date and the fixed CBA evidence source.
- Nullable `condition` and `source_url`, and `monthly_rent_per_sqm_amd`.

Snapshots are checked with the existing Step 3 allowlist/hash. No personal/contact
fields, arbitrary descriptions, addresses, evidence correspondence or private
references are projected. Opaque operational IDs must not encode personal data.
The only non-null URL is the controlled CBA provenance endpoint.

All 12 districts use the Phase 1 Russian-to-canonical-Armenian mapping; unknown
values are excluded. `pd.to_numeric(errors='coerce')` normalizes numeric inputs.
Required missing values, booleans, nonfinite values, overflow and fractional integer
fields are excluded, followed by existing Phase 1/Step 3 quality and currency
checks. Rooms/floor/total floors use nullable `Int64`; property measurements/rent
use nullable `Float64`. Floor zero remains zero. Rent per square meter is monthly
AMD rent divided by area, without rounding the analytical value.

Currency evidence decimal strings remain exact canonical strings after numeric
validation, avoiding binary floating-point changes to original price/rate/unit.
Source identity and material hashes remain linked to the original snapshot.
Unknown input fields and non-null optional text/URL values are rejected by the
internal cleaner. Every occurrence of duplicate observation or run/listing identity
is excluded, rather than selecting an arbitrary winner.

Rows have a fixed column order, stable sorting by source ID then observation ID,
normalized UTC timestamps, fixed nullable dtypes and a reset index. The SHA-256 uses
UTF-8 in-memory CSV with LF newlines, fixed null formatting and 12-significant-digit
float formatting. It is a reproducibility digest, not the governance material hash.
Reproduction assumes the same records, request and pinned Pandas/runtime environment.

## Limits

Snapshot v1 intentionally has no historical condition text or listing URL. Both
output columns therefore remain null. Mutable listing text is not backfilled:
it may describe a newer state or contain private data. Supporting safe non-null
historical optional metadata needs a separately reviewed snapshot version.

The standalone cleaner is an internal transformation, not an access authorization
API. Consumers must call the gated extractor. A returned DataFrame is an extraction
at the requested time, not a permanent entitlement. Future persistence/export must
recheck permission and membership then. Existing read-only path handling permits
inspection of protected databases, but never opens them writable. SQLite may require
existing WAL/SHM files for reading active WAL databases; failures are refused, never
worked around with a writable connection or `immutable=1`.

## Tests

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_phase2_extraction backend.tests.test_governance_migrations backend.tests.test_source_permissions backend.tests.test_observation_verification backend.tests.test_feature_authorization backend.tests.test_wse_ingestion -v
```

The 17 Phase 2 tests cover permission/authorization boundaries, exact subset membership,
changed material/provenance, superseded verification, rejected/quarantined records,
repeated runs, numeric/missing/duplicate handling, all 12 districts end to end, floor
zero, nullable columns, exact USD evidence, privacy, deterministic output, read-only
SQL enforcement and a concurrent permission withdrawal across consistent snapshots.
The existing 82 tests remain unchanged and pass.

Geographic feature engineering remains deferred pending approval.
