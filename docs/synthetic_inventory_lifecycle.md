# Step 9 — persistent synthetic inventory lifecycle

## Scope and inspected contracts

The seventh `/research-demo/` panel is a read-only view of an isolated, persistent
synthetic inventory. Operational acquisition remains **DENY**. No WSE request,
network client, scheduled ingestion, real-data import/training, legacy application
integration or deployment is enabled by this work.

Inspected the full assignment audit, completion roadmap, Step 8 documentation,
synthetic risk fixtures, ingestion identity/validation/provenance code, Pandas
cleaning/statistical selection, physical-property preparation, weekly inventory
contracts/lifecycle, review journal/router, research application/client/controllers,
translations and test conventions. Documentation is historical evidence, not proof
of currently approved operational access.

The existing weekly `stage_inventory` is an in-memory simulation with
`missing_pending_retirement`/`inactive` states and caller-enforced coverage checks.
Calling it directly for this durable demo would lose required incomplete-run and
restoration distinctions. The new module reuses the existing strict `ListingKey`,
`RetirementPolicy`, canonical district vocabulary, UTC normalization, SHA-256 helper,
synthetic fixture and protected-path checks. It adds the explicitly requested
persistent four-state policy without changing that simulator or its callers.

The `require_complete_authorized_coverage` field of the reused retirement policy
is a synthetic contract requirement, **not an operational source grant**. No
synthetic namespace, schema marker or local path establishes real-data permission.

## Architecture and persistence schema

- `datasets.synthetic_inventory`: strict observation/batch contracts, deterministic
  fixture projection, stable keys and pure lifecycle/cleanup policy.
- `db.synthetic_inventory`: dedicated SQLite schema v1, immutable batch/operation
  journal and complete state snapshots in append-only events.
- `api.synthetic_inventory` plus DTOs: bounded read-only local endpoints.
- `manage_synthetic_inventory.py`: explicit offline operations using built-in
  fixtures only; no arbitrary input-file loading.
- Inventory adapter/controller/panel: strict same-origin GET responses, cancellation,
  selection, filtering and paginated history, independent of other panels.

Default database: `data/research/synthetic_inventory.sqlite3`. The existing
`data/research/` ignore rule excludes mutable files. Configure a different local
file with `RENTWISE_SYNTHETIC_INVENTORY_DB` or factory `inventory_db_path`; request
parameters cannot provide paths. Allowed names are `synthetic_inventory.sqlite3`
or `synthetic-inventory-*.sqlite3`. Review storage has a different name/schema.

Schema tables:

| Table | Immutable contents |
| --- | --- |
| inventory_schema | version 1 and exact DDL fingerprint |
| inventory_listings | stable key, fixed synthetic namespace and unique source ID |
| inventory_batches | unique batch ID/capture instant, normalized evidence payload and digest |
| inventory_operations | unique operation ID, semantic request digest and replay result |
| inventory_events | unique event/listing revision, previous/new status, reason, UTC operation time, evidence reference, operation ID and complete state JSON |

SQLite constraints enforce allowed statuses, nonnegative revisions, unique source
identities, unique batch times, event foreign keys and unique `(listing_id, revision)`.
UPDATE/DELETE triggers protect every table. Current state derives from the latest
event; there is no separate mutable status row. Every state snapshot contains
creation/update/last-seen times, last successful observation/batch IDs, current
material hash, original AMD amount, latest evidence metadata and absence dates.

Initialization is explicit and exclusive (new files mode 0600). It checks an
application marker, `user_version`, metadata checksum and exact table/trigger DDL.
Unknown files, unsupported versions or missing triggers fail closed. There is no
automatic migration/reset: future schema versions require an explicit reviewed
migration preserving the old journal. Initialization failure may leave an empty
unrecognized file; it is never silently replaced on retry.

Reads use query-only SQLite connections and consistent transactions. Mutations use
`BEGIN IMMEDIATE`. A batch, its per-listing events and operation receipt commit
atomically; failure rolls back all of them. Cleanup events and receipt likewise
commit together. Expected revisions for the entire selected inventory detect
intervening writes; the CLI obtains them before writing. Concurrent writers cannot
silently overwrite newer evidence. No runtime database was created for implementation;
all persistence tests used temporary files.

## Identity, deduplication and provenance

Identity is `(source_identity="synthetic-inventory-demo", source_listing_id)`.
Its stable API key is `synthetic-inventory-` plus SHA-256 of the existing `ListingKey`
contract. Initial rows borrow only safe numeric/district values from the first three
invented risk fixtures; this inventory has its own explicit namespace. Source
listing IDs are canonical positive numeric strings, not WSE identifiers.

Price, area and district are **not** keys. Identical property characteristics with
different source IDs remain different records. This is listing deduplication, not
proof of unique physical apartments. Existing physical-property grouping code
requires separate identity evidence and is deliberately not inferred here.

Repeated positive observations append a revision to the same listing. Identical
rows within a batch collapse before persistence; conflicting duplicates, provenance,
coverage versions or presence/removal evidence reject the entire batch. Changed
property values in a later valid observation are retained as a new snapshot, not
an overwritten historical value. Unknown targets in removal evidence are refused;
new listings require a complete snapshot.

Batch observation order is canonicalized. Same operation ID plus same semantic
payload replays the original receipt without another batch/event. A changed payload
with that ID conflicts. A batch ID or capture instant cannot be reused for a new
operation. Revision expectations are concurrency preconditions, not semantic payload:
a retry may reread revisions and still replay its existing receipt. New operations
must supply the exact current revision map. Replaying an old receipt never reverses
newer state; its `changes` describe the original operation and `replayed=true`.

Only allowlisted synthetic fields are stored. No descriptions, contact data,
apartment coordinates, geographic references, URLs, external datasets or models
are used. All current fixtures are already AMD; original amount/currency are
preserved with no conversion. This is not a generic authorized real-data adapter.

## Observation model and clock semantics

A strict versioned batch includes fixed synthetic provenance and complete coverage
identity/version, operation/batch IDs, capture timestamp, evidence reference,
observations, removal evidence and expected revisions. Outcomes are separate from
listing lifecycle status:

| Evidence | Effect |
| --- | --- |
| Complete snapshot, listing positively observed available | active; resets absence sequence |
| Explicit listing-level temporary unavailability | temporarily_unavailable, except archived remains archived |
| Complete snapshot, known listing absent | records qualifying absence; does not itself archive |
| Partial snapshot, listing absent | preserves status; breaks absence sequence; reports uncertainty |
| Failed snapshot or temporary source error | preserves status/last seen; breaks absence sequence; reports uncertainty |
| Complete snapshot with explicit synthetic removal | records specific removal reference; may justify stale candidacy during cleanup, never immediate archival |

A partial snapshot can positively observe a known listing; this supports active
state for nonarchived records but is insufficient to restore an archived listing.
No observations/removals may accompany failed/source-error outcomes. Removals
require complete coverage and cannot conflict with presence in that batch.

Capture times are normalized to UTC. New batches must be strictly newer than the
last accepted capture instant and cannot be future-dated relative to the injected
operation clock. Operation clocks cannot precede already committed state updates.
An old snapshot cannot reverse a newer observation or cleanup decision. Last seen
advances only on positive listing evidence, not failure or absence. Last successful
observation metadata is preserved when absent. Multiple complete absences on the
same UTC date count only once.

The CLI's built-in replay scenarios use explicit invented November 2026 clocks;
`--at` is an injectable synthetic evaluation clock, not a claim of real acquisition.
Seed uses its fixed fixture timestamp for deterministic initialization. Cleanup
requires an explicit timezone-aware evaluation time.

## Lifecycle states and conservative cleanup

Policy version **1.0.0**:

- At least **two** consecutive qualifying complete absences on distinct UTC dates
  make an active/unavailable record eligible for `stale_candidate` at cleanup.
- Explicit synthetic removal can justify stale candidacy earlier, preserving its
  evidence reference. It cannot bypass archival thresholds.
- Archival requires an already-stale record, at least **three** qualifying complete
  absences, at least **seven days since last seen**, and a new accepted evidence
  batch after the cleanup that marked it stale.
- Partial/failure/source-error outcomes break the absence sequence; elapsed age alone
  is insufficient. Existing stale/archived status is retained with explicit reasons.

| Previous state | Allowed next state | Evidence |
| --- | --- | --- |
| active | temporarily_unavailable | explicit listing observation |
| active / temporarily_unavailable | stale_candidate | qualifying cleanup policy |
| temporarily_unavailable / stale_candidate | active | positive available observation |
| stale_candidate | temporarily_unavailable | explicit listing observation |
| stale_candidate | archived | three absences, minimum age and newer evidence |
| archived | active | new complete positive available observation |

Same-state observation events are permitted to retain history/uncertainty. Archived
records are never removed; incomplete or unavailable observations do not restore
them. There is no arbitrary status-setting command/API and no direct active-to-archived
shortcut. A new seed is not a restoration command.

Cleanup is a deterministic evaluation over current synthetic evidence. Preview uses
a query-only transaction, writes no operation receipt and leaves DB bytes/history
unchanged. Execution produces the same proposed changes if revisions still match.
After a stale transition, the same evidence cannot archive it merely by running
cleanup again. Unchanged evidence produces no additional lifecycle events. Reusing
the same operation ID/clock returns the original receipt. A distinct no-op operation
may add its own operation receipt, never duplicate listing events.

Summaries include proposed/applied changes and per-record retention reason codes:
`already_archived`, `unchanged_evidence`, `minimum_age_not_met`, or
`insufficient_qualifying_absences`. The latest observation/history also distinguishes
partial, failed and temporary-error evidence. Insufficient evidence retains data
and uncertainty; it is not evidence of real removal or fraud.

## Audit history and review queue separation

Every event records stable event/listing ID, previous/new status, operation timestamp,
reason, evidence reference, operation ID and revision. Events sort by revision and
full immutable snapshots retain prior property values internally. API history exposes
only allowlisted lifecycle metadata. No API edits/deletes history or performs cleanup.

SQLite triggers and schema verification provide application-level append-only
semantics, **not cryptographic tamper resistance**. A filesystem owner can modify or
replace a file, drop/restore triggers or forge data. Private local storage, backups,
authenticated multiuser identity and tamper-evident external audit storage would need
separate work. No authenticated reviewer identity is claimed by this inventory.

The review and inventory journals remain **fully separated**. Their source namespaces
and identities differ; matching numeric strings do not constitute a validated link.
There is no cross-database join, shared transaction or mutation. Inventory archival
cannot close/delete a review or alter its history. A test byte-compares a populated
review database before/after inventory archival and verifies its decision remains.
Displaying inventory alongside a review is deferred until an explicit validated
identity mapping and consistency strategy are approved.

## Read-only API

Existing opt-in factory: `backend.app.research:create_research_app`. Legacy routes
and Step 8 review APIs remain unchanged.

| Method/path | Response |
| --- | --- |
| GET `/api/research/synthetic/inventory` | ordered listings, total, limit/offset; optional status filter |
| GET `/api/research/synthetic/inventory/{listing_id}` | current allowlisted listing snapshot |
| GET `/api/research/synthetic/inventory/{listing_id}/history` | ordered events and total, bounded limit/offset |

Limits: page size 1–50, offset 0–1000. Unknown/duplicate filters, invalid IDs, request
bodies on GETs and path parameters disguised as queries are rejected. Dynamic SQL
values are bound. POST/PATCH/DELETE do not exist. No cleanup-preview HTTP route is
needed: use the explicit CLI. Creation/migration/seed never occurs on reads/startup.

Every response includes schema v1.0.0, `input_kind=synthetic_only`,
`operational_authorization=false`, `real_data_eligible=false`, `mutable_via_api=false`.
Strict DTOs and sanitized errors return 422 invalid input, 404 unknown ID, 403
loopback refusal or 503 unavailable store, without submitted values, paths or traces.

The existing loopback/Host/Origin guard is reused. BOTH direct peer and Host must
be numeric loopback; forwarding headers and cross-origin/cross-site requests are
refused. Never expose the application through a public interface, reverse proxy or
tunnel. This is local demonstration isolation, not user authentication. New files
and existing aliases are checked against production/staging/replay paths. Schema
checks reject the review DB or unrelated files. Keep the storage directory private;
filesystem-owner replacement races are outside the local trust boundary.

## Explicit CLI demonstration

From repository root (all scenario data is invented):

```sh
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db data/research/synthetic_inventory.sqlite3 init
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db data/research/synthetic_inventory.sqlite3 seed
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db data/research/synthetic_inventory.sqlite3 status
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db data/research/synthetic_inventory.sqlite3 replay --scenario absence-1
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db data/research/synthetic_inventory.sqlite3 replay --scenario absence-2
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db data/research/synthetic_inventory.sqlite3 cleanup-preview --at 2026-11-03T13:00:00Z
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db data/research/synthetic_inventory.sqlite3 cleanup --at 2026-11-03T13:00:00Z --operation-id synthetic-demo-stale
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db data/research/synthetic_inventory.sqlite3 replay --scenario absence-3
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db data/research/synthetic_inventory.sqlite3 cleanup-preview --at 2026-11-09T13:00:00Z
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db data/research/synthetic_inventory.sqlite3 cleanup --at 2026-11-09T13:00:00Z --operation-id synthetic-demo-archive
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db data/research/synthetic_inventory.sqlite3 replay --scenario restore
```

The scenario target is inventory source ID `1`; IDs `2` and `3` remain present in
complete absence scenarios. Other built-in chronological scenarios: `unavailable`
(Nov 11), `partial` (Nov 12), `failed` (Nov 13), `temporary-error` (Nov 14), `removal`
(Nov 15). Running older scenarios after newer ones is refused. A repeated seed or
same scenario operation is a replay, not a reset. Malformed combinations/timestamps,
missing required scenario/cleanup ID, invalid paths or schema versions fail safely.

To start the existing opt-in application locally, after explicit initialization:

```sh
backend/venv/bin/python -B -m uvicorn backend.app.research:create_research_app --factory --host 127.0.0.1 --port 8001 --no-access-log
```

From `frontend/`:

```sh
RENTWISE_RESEARCH_TARGET=http://127.0.0.1:8001 npm run dev -- --host 127.0.0.1
```

Visit the numeric loopback `/research-demo/`. No server was deployed for this step.
For a fresh demonstration: stop local services, archive the full old database,
initialize/seed a new allowed filename and configure that path explicitly. There
is no destructive reset/delete command. Preserve the archive if history matters.

## Frontend, localization and accessibility

The seventh panel explicitly loads actual inventory API results, filters four states,
selects a listing, displays rent/area/district/status, last seen, provenance, evidence,
observation metadata, localized cleanup reason and paginated lifecycle history.
CLI-only mutations and data limitations are visible. Existing six panels keep their
own requests/controllers; inventory selection cannot invoke estimation or review writes.

HY remains default; EN/RU translate statuses, warnings, reasons, history, controls and
errors. Stable source/listing/evidence/operation IDs and versions are not translated.
Native selects/buttons, visible shared focus styles, labels, status/alert messages,
text statuses and responsive shared grid styles are reused. No new animation, external
fonts, maps or assets are added. Source data is never hardcoded in the UI.

Cancelled reads cannot publish late results. If detail/history reads observe different
revisions because a CLI write occurs between them, the panel reports a reload conflict
rather than presenting inconsistent history. Individual API calls are transactional;
separate HTTP calls are not a global database snapshot. The list may need a manual
reload after offline changes.

## Tests, security and limitations

Focused tests cover deterministic seeding, duplicate/conflicting identities, repeated
observations, complete/partial/failed/error evidence, absence/age thresholds, temporary
unavailability, archival/restoration, stale/future timestamps, dry-run byte identity,
operation replay/conflicts, event immutability, persistence, injected batch/cleanup
rollback, concurrent writers, revision checks, review preservation, API pagination/
validation/local guards, protected/schema paths, no forbidden I/O, DENY and frontend
fixture parity. Frontend tests cover transport/contracts, filtering/loading/selection,
history pagination, race conflicts, cancellation, empty/error states, native callbacks,
HY/EN/RU and independent services. Full regression runs include existing governance,
research panels and acquisition guards.

Final exact verification results:

| Check | Result |
| --- | --- |
| New backend inventory tests | 42/42 passed |
| Complete backend regression suite | 805/805 passed (763 existing + 42 new), zero skipped |
| New frontend inventory tests | 18/18 passed |
| Complete frontend regression suite | 216/216 passed (198 existing + 18 new), zero skipped |
| Production build (`/tmp/rentwise-step9-build`) | passed |
| Lint | passed; 10 pre-existing warnings, no new warnings |

Combined unique test count: **1,021 passed**. The documented seed/absence/preview/
cleanup/archive/restore CLI sequence was also exercised against a temporary SQLite
file: target revisions 3 (stale), 5 (archived), 6 (restored), retaining all seven
lifecycle events. No project runtime inventory database was created.

Safe temporary-database verification:

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_synthetic_inventory
```

Existing regression tests may read approved checked-in geographic files and train
existing ephemeral synthetic models. The new inventory implementation/CLI/tests do
neither. The complete backend runner redirects the protected ingestion regression
fixture to a temporary stand-in, preserving assertions without opening project DBs.
No operational grant, real model accuracy, apartment availability or geography is
validated by these tests. All 34 real reference coordinates remain unverified.

Known limitations: invented single-source complete coverage; fixed thresholds are
uncalibrated demonstration policy; no physical-property identity proof; separate review
namespace; no scheduler or multiuser authentication; page offsets cap browser history
access at 1000 while the full journal remains retained; SQLite single-writer/private
filesystem assumptions; no crypto tamper resistance. Live browser/screen-reader and
viewport verification is not claimed: current tests use React static rendering,
native element callbacks and controllers.

## Files in this change

Created:

- `backend/app/datasets/synthetic_inventory.py`
- `backend/app/db/synthetic_inventory.py`
- `backend/app/api/inventory_schemas.py`
- `backend/app/api/synthetic_inventory.py`
- `backend/tests/test_synthetic_inventory.py`
- `scripts/manage_synthetic_inventory.py`
- `frontend/src/api/inventoryAdapter.js`
- `frontend/src/research/inventoryController.js`
- `frontend/src/components/SyntheticInventory.jsx`
- `frontend/tests/inventory.test.mjs`
- `frontend/tests/fixtures/synthetic-inventory.json`
- `docs/synthetic_inventory_lifecycle.md`

Modified:

- `backend/app/research.py`
- `frontend/src/api/researchClient.js`
- `frontend/src/components/SyntheticResearch.jsx`
- `frontend/src/research/translations.js`
- `frontend/tests/build-isolation.test.mjs`

No unrelated existing workspace edits were reverted. The Step 8 schema, review
persistence/APIs, legacy services and authorization providers/guards were not modified.

## Exactly one recommended next implementation step

An **explicit offline synthetic weekly-workflow runner with a durable attempt journal**,
under separate approval. This does not authorize a background scheduler, real-data
ingestion/training or deployment. Stop after Step 9.
