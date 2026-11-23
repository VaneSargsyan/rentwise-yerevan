# Governance Step 2: source permission evaluation

This step reuses the Step 1 schema without changing it. It does not register the
actual WSE authorization, migrate a real database, capture observations, verify
listings, authorize feature builds, or export data. Listing verification and usage
permission columns remain unchanged. Phase 1 ingestion is unchanged.

## Safe next read-only check

From the repository root, with the existing original staging path set:

```sh
backend/venv/bin/python -B scripts/manage_source_permission.py --db "$RENTWISE_STAGE_DB" status
```

This uses SQLite `mode=ro` and `query_only`. If governance is not installed it reports
`schema_available: false` and `migration_attempted: false`. It does not create or
migrate anything. An installed schema is checked against Step 1's version and
table/trigger definitions before returning evidence/grant/event counts. No evidence
references or private correspondence are printed by status.

## Evidence metadata and privacy

Keep the original request and reply in a private bundle outside Git and SQLite.
Calculate SHA-256 over its exact bytes using a local hashing tool. Registration
accepts only the digest, an opaque `private-evidence:TOKEN` reference, an opaque
record ID/reviewer ID, and an actual timezone-aware recording timestamp. It never
accepts correspondence contents, contact fields, URLs, filesystem paths, or free
text summaries. Scope summaries and decision/event reasons are generated constants.
Unknown metadata keys are rejected. Errors do not echo supplied metadata.

Opaque tokens are pseudonymous identifiers, not places to encode real names or
contact data. Syntax validation cannot determine whether a token secretly encodes
private information. A digest binds reviewed bytes; it does not prove their
authenticity or legal interpretation. The actual bundle is never read by this CLI.
Metadata files and private bundles must stay outside the repository. Tests contain
only explicitly synthetic evidence digests and metadata.

## Operations and review-before-write

`scripts/manage_source_permission.py --db PATH evidence|grant|event --metadata FILE`
validates and previews a proposed row using a read-only connection. It writes
nothing unless the operator subsequently invokes the same operation with `--commit`.
The commit revalidates inside a `BEGIN IMMEDIATE` transaction. Existing identities,
evidence digests, equivalent grants, and equivalent events are explicit errors;
there is no silent upsert, replacement, or audit history rewrite. Concurrent writes
through this API serialize before duplicate checking. Direct SQL writers remain
subject to schema constraints but can bypass application-level semantic checks.

No write command should be run against real project databases in this step.
Production and same-file aliases are blocked before opening a writable connection.
Known original staging/replay paths supplied through `RENTWISE_STAGE_DB` and
`RENTWISE_REPLAY_DB`, including aliases, are also blocked. Other arbitrary paths
cannot be identified as protected automatically: explicitly choose temporary test
databases and do not replace these environment variables to bypass protection.
There is no automatic migration or default database path.

Evidence metadata keys: `id`, `evidence_reference`, `evidence_sha256`, `recorded_at`,
`recorded_by`.

Grant metadata keys: `id`, `evidence_id`, `permitted_uses`, `coverage_start`,
`effective_at`, `decided_at`, `decided_by`, optional `coverage_end`, `expires_at`.
Actual evidence must be recorded on/before the decision. Retroactive observation
coverage is explicit; it is not inferred from the grant's effective date.

Event metadata keys: `id`, `grant_id`, `event_type`, `effective_at`, `recorded_at`,
`actor`, optional `replacement_grant_id`, `evidence_id`. Types are `withdrawn` or
`superseded`; supersession requires an existing different replacement grant.
Withdrawal does not erase the original grant. Corrections require new audit rows.

## Scope and deterministic evaluation

Allowed use vocabulary:

- `public_api_collection`
- `local_analytical_storage`
- `statistical_analysis`
- `ml_training`
- `educational_presentation`

Grants may allow a subset, always under `noncommercial_education`. Fixed restrictions
require exclusion of personal data and WSE attribution for educational presentation,
and exclude commercial use, raw-listing publication, and redistribution. Submitting
unsupported uses or custom weakened restrictions is not an approval mechanism.

Read-only evaluation:

```sh
backend/venv/bin/python -B scripts/manage_source_permission.py --db PATH evaluate \
  --source wse --purpose statistical_analysis \
  --observed-at ACTUAL_OBSERVATION_TIMESTAMP \
  --evaluated-at ACTUAL_EVALUATION_TIMESTAMP \
  --noncommercial --exclude-personal-data
```

Use `--attribution` additionally for `educational_presentation`; this explicitly
declares the caller's intended conditions, rather than certifying an actual UI.
Missing declarations deny use. All timestamps require a timezone and normalize
to UTC with fixed microsecond precision. Evaluation requires explicit observation
and evaluation timestamps and does not consult the clock, so decisions are repeatable
for identical inputs and records. Caller-supplied dates must represent actual events;
the parser cannot authenticate them.

Observation coverage endpoints are inclusive. The grant becomes usable at its
effective instant; expiry is exclusive, so evaluation at expiry is denied. Future
observations, not-yet-recorded decisions/evidence, unsupported source/purpose,
missing evidence, invalid scope, and overlapping eligible grants deny use. Null
expiry means no stated expiry, subject to restrictions and later withdrawal.

Every currently known event whose effective instant is on/before evaluation is
applied, even if it was recorded later. This conservative behavior is not an
as-known-then historical ledger reconstruction. A superseded grant is never
silently followed: the replacement must independently qualify. If two grants
qualify the result is ambiguous; an explicit supersession or narrower grant is
needed. Policy results include version, normalized request times, outcome, reason
codes and the selected grant ID only when allowed.

Permissions say nothing about ownership, property authenticity or individual listing
verification. No Step 2 operation changes `listings` or populates build/verification
tables. Phase 2 still needs observation-level technical verification before use.

## Tests

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_governance_migrations backend.tests.test_source_permissions -v
```

All writes use temporary test databases. Coverage includes preview immutability,
the five uses and excluded purposes, UTC/effective/expiry/coverage boundaries,
withdrawal/supersession, missing/malformed evidence, ambiguity, duplicate decisions,
privacy allowlists, protected aliases, append-only history, rollback, integrity and
foreign keys. The original 13 migration tests remain unchanged. The four existing
price-index test errors remain documented in `governance_schema.md`; they are not
modified by this change.
