# Step 10 — manual synthetic weekly workflow with durable attempts

## Scope and inspected architecture

This is an explicitly invoked **offline synthetic simulation**, not operational
weekly ingestion. Acquisition remains **DENY**. No scheduler, worker, cron/launchd,
GitHub Actions schedule, network adapter, real-data loader, model training or deployment
was introduced. Import, application startup, frontend loading and ordinary test
discovery never execute the runner.

Inspected the assignment audit/roadmap, Step 8/9 documentation, weekly simulator and
schedule helpers, Step 9 fixtures/contracts/storage/CLI, review persistence, research
application/API/frontend, localization and test conventions. The earlier in-memory
`WeeklyEngine` combines synthetic authorization, preparation and analytics with a
different inventory state model. This step needs durable attempts around Step 9,
not another analytics/model run or authority simulation. It reuses that simulator's
unambiguous local-slot helper and the existing Step 9 mutation policies.

Modules:

- `weekly_runner_contracts`: logical periods, immutable-by-validation fixture recipes.
- `workflow_inventory`: explicit enrollment and one inventory transaction containing
  observations, cleanup, period reservation and final workflow receipt.
- `workflow_journal`: separate append-only attempt roots/events, operation manifests
  and an enrolled inventory binding.
- `weekly_runner`: explicit claims, execution, retries and evidence-based reconciliation.
- CLI, read-only API and eighth research panel: controlled manual invocation and
  independently readable attempt history.

## Logical weeks and clocks

Period ID is canonical **ISO week-year/week**, e.g. `2026-W45`. Metadata contains
ISO year/number, timezone `Asia/Yerevan`, inclusive Monday local midnight start and
exclusive next-Monday local midnight end, serialized in UTC. The existing slot helper
rejects ambiguous/nonexistent local boundaries rather than choosing a fold. ISO year
boundaries are tested, including `2020-W53` crossing into January 2021.

Three clocks remain distinct:

1. Logical weekly period: operator-selected, never inferred from invocation time.
2. Fixture observation/evaluation time: Thursday noon local within that period.
3. Attempt start/finish: actual UTC by default, or an explicitly injected clock for
   deterministic synthetic tests/demonstrations.

Attempt time must not precede fixture capture. New attempt clocks cannot roll back
committed journal time; retry/finish/reconciliation clocks must be consistent. The
inventory operation uses the fixed fixture evaluation time, so a late retry cannot
turn execution delay into additional archival evidence. `--at` is a synthetic clock
override; an injected future time is not a claim that acquisition actually occurred.

## Allowlisted fixture contract

Fixture/schema version **1.0.0**. Built-in names:

| Name | Evidence |
| --- | --- |
| positive | complete positive observations for the three existing synthetic listings |
| complete-absence | complete coverage, source ID 1 absent; other two observed |
| partial | incomplete coverage, ID 1 not seen; cannot count absence |
| failed | failed source outcome; no positive records or removal evidence |
| temporary-error | source error; no positive records or removal evidence |
| duplicates | complete positive records with one identical repeated observation |
| restore | complete positive observations supporting archived restoration |

All use the existing `synthetic-inventory-demo` namespace and initial safe fixture
projection. They are invented examples, not approved real observations. No coordinates,
URLs, modules, data files, models or source adapters can be supplied. Period determines
capture time and stable batch IDs; manifest includes provenance, coverage/completeness,
policy version/thresholds and observation payload. SHA-256 fingerprints bind the
complete manifest. The regenerated allowlisted manifest must match exactly before
attempt or inventory mutation. Changed version/provenance/payload is refused.

Initial inventory seeding remains a **separate explicit Step 9 operation**. The runner
refuses an unseeded/unenrolled inventory; it never initializes or resets its listings.
The shipped seed already contains all three fixture IDs, so the current demonstration's
created count is zero. Updated counts include existing records receiving evidence
revisions, including absence/failure evidence, not just changed property prices.

## Persistence and initialization

Default attempt journal: `data/research/synthetic_workflow.sqlite3`, under the existing
Git ignore rule. Override via server-owned `RENTWISE_SYNTHETIC_WORKFLOW_DB` or factory
`workflow_db_path`. CLI requires explicit journal/inventory paths. No API accepts paths.
Allowed journal names: `synthetic_workflow.sqlite3` or `synthetic-workflow-*.sqlite3`.
Existing production/staging/replay aliases, unrelated schemas and the review DB are
refused. New files use exclusive creation and mode 0600. Unsupported versions require
an explicit reviewed migration; no automatic migration/reset is implemented.

Journal v1 tables:

| Table | Contents |
| --- | --- |
| workflow_schema | schema version/checksum and inventory instance ID |
| workflow_operations | stable operation ID, unique period, fixture name/digest, full safe manifest and intent |
| workflow_attempts | unique attempt ID, operation FK, retry-parent FK, start timestamp |
| workflow_events | unique attempt revision, started/terminal status, event time, sanitized error category, bounded summary and reconciliation flag |

Application marker, `user_version`, checksum and exact table/trigger DDL are checked
on every connection. All tables have UPDATE/DELETE rejection triggers. Latest status
is derived from events; previous decisions are not overwritten. Summary JSON is capped
at 2000 characters and contains only bounded numeric metrics, source outcome and a
receipt-reuse flag. No exceptions, paths, secrets, descriptions or contact text are stored.

`init-journal` explicitly enrolls an already-seeded inventory by adding one opaque
instance-identity metadata receipt to its existing operation journal, then creates the
separate workflow journal. It changes **no listing or review state** and performs no
inventory schema migration. Repeated enrollment/initialization preserves identity and
history. A failure during new journal creation can leave enrollment metadata or an
unrecognized empty journal file; neither triggers automatic replacement or data reset.

## Execution stages and atomicity

1. Validate explicit period, fixture, attempt ID, clocks and storage binding.
2. Claim a stable operation/period and durably append `started` in the attempt journal.
3. Acquire the journal writer transaction; confirm that the attempt is still started.
4. In one inventory `BEGIN IMMEDIATE`, invoke Step 9 `apply_batch` and `cleanup`, using
   the same connection, then append the period slot and workflow completion receipt.
5. Commit the inventory transaction.
6. Append the receipt-derived terminal attempt event and commit the journal transaction.

The only Step 9 storage extension is a private trusted connection hook. Standalone
inventory CLI/API transaction behavior remains unchanged. The coordinator reads exact
current revisions inside the inventory writer lock; existing duplicate, chronology,
coverage, absence, minimum-age and restoration rules remain authoritative. Observation,
cleanup and workflow receipt either commit together or all roll back.

**The two database files are not one atomic transaction.** A journal writer lock is
held while work/finalization executes. It serializes attempts in the same journal and
makes reconciliation wait for an active executor. If reconciliation wins in the small
claim-to-work window, the executor notices its changed status and refuses to run.
Different journals sharing one inventory rely on inventory transaction serialization,
stable completion receipts and inventory-side unique period slots. SQLite contention
or I/O failures refuse safely with controlled storage errors; no automatic force-write
or permission bypass exists.

Step 9 cleanup is unchanged: two qualifying distinct-date complete absences permit
stale candidacy; archival requires an already-stale listing, three qualifying absences,
minimum age seven days and new evidence after candidacy. Partial/failed/error snapshots
break absence streaks and cannot cause archival. Positive complete evidence can restore
archived listings. No age-only deletion, destructive cleanup or direct status override
was added. The review database is never opened or mutated by this runner.

## Status transitions and source failures

- `started → succeeded | failed | interrupted`
- Unresolved `interrupted → succeeded | failed` after proof becomes available; another
  interrupted event may record a changed reconciliation conclusion.
- `succeeded` and `failed` are terminal.
- An interrupted attempt conclusively reconciled with no commit remains that historical
  conclusion; a later successful retry does not retroactively rewrite it.

A fixture source failure differs from a technical transaction failure:

- `synthetic_source_failed`: the failed/error observation evidence and conservative
  no-retirement result were atomically recorded; summary is present, attempt is failed.
- `inventory_execution_failed`: no workflow receipt exists after the technical error;
  inventory transaction did not commit, summary is absent.
- `inventory_evidence_unavailable`: cannot establish commit outcome; interrupted,
  unresolved, blocks new work in that journal until explicit reconciliation.
- `no_inventory_commit`: reconciliation found no completion receipt in the intact
  enrolled inventory; interrupted, safe to request an explicit retry.

No error exposes raw exception text. A failed source fixture stays failed on exact retry;
a retry cannot manufacture successful source evidence or bypass its completeness.

## Stable identity, duplicates, retries and conflicts

Operation identity hashes the enrolled inventory ID, canonical period, fixture digest,
evaluation time and schema version. Inventory stage IDs derive from that operation.
Each inventory period reservation binds its fixture digest, including across journals.
One period cannot silently switch fixtures/versions or be treated as a new operation.
Changing a claimed period's fixture requires operator review and an approved versioned
migration/replacement plan; no force override is provided.

Exact duplicate invocation returns its existing attempt. A successful operation with
a different requested attempt ID returns the confirmed original instead of starting a
new attempt. Repeated commands do not append duplicate lifecycle events. An explicit
retry after failure/interruption requires a **new attempt ID** and `--retry-of` naming
the latest parent. A started or unresolved attempt must first be reconciled. Ambiguous
retry parents, reused IDs with changed context and backward clocks are refused.

Receipts record the attempt that first committed inventory. Reusing one may complete
a new explicit retry or another journal's equivalent operation without another mutation.
Summary counts describe the **logical operation**, not cumulative changes across retries;
`inventory_commit_reused=true` and the frontend warning make that distinction visible.
Actual attempt roots/parents remain separately auditable. Rejected arguments/conflicting
claims are refused commands, not started execution attempts.

## Crash recovery and reconciliation

| Interruption point | Durable state | Explicit recovery |
| --- | --- | --- |
| Before durable start | no attempt or inventory change | invoke normally |
| After start / before inventory commit | started journal; inventory rollback | reconcile to interrupted/no commit, then explicit retry |
| After observations or cleanup before receipt commit | all inventory stages roll back | same as above |
| Inventory committed, terminal journal update lost | started journal; exact inventory receipt exists | reconcile to receipt's succeeded/failed outcome without replay |
| Inventory evidence inaccessible or wrong instance | no reliable commit conclusion | interrupted/unresolved; correct storage and reconcile again |

`reconcile` checks operation digest and enrolled inventory identity, never calls
observation processing or cleanup, and never guesses success from current listing
status alone. Repeated reconciliation with unchanged evidence appends nothing.
Regular exceptions after inventory commit are also checked against its receipt so
they cannot produce a false failure. Missing/failed final journal commit remains
recoverable through its durable start and inventory receipt.

These guarantees assume intact enrolled SQLite files and their ACID durability.
They do **not** cover filesystem-owner tampering, lost media or externally restoring
only one journal to an older snapshot. Keep paired, consistent backups; do not clone,
replace or roll back an enrolled file and interpret receipt absence as historical
proof. Such incidents require operator review. Binding IDs/checksums are not a
cryptographic audit or operational permission. UPDATE/DELETE guards do not make
SQLite tamper-proof against its owner.

## Manual CLI commands

From repository root, first prepare inventory explicitly if needed:

```sh
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db data/research/synthetic_inventory.sqlite3 init
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db data/research/synthetic_inventory.sqlite3 seed
backend/venv/bin/python -B scripts/manage_synthetic_workflow.py init-journal --journal data/research/synthetic_workflow.sqlite3 --inventory-db data/research/synthetic_inventory.sqlite3
backend/venv/bin/python -B scripts/manage_synthetic_workflow.py list-fixtures
backend/venv/bin/python -B scripts/manage_synthetic_workflow.py preview --journal data/research/synthetic_workflow.sqlite3 --inventory-db data/research/synthetic_inventory.sqlite3 --period 2026-W45 --fixture positive --at 2026-12-10T12:00:00Z
backend/venv/bin/python -B scripts/manage_synthetic_workflow.py run --journal data/research/synthetic_workflow.sqlite3 --inventory-db data/research/synthetic_inventory.sqlite3 --period 2026-W45 --fixture positive --attempt-id synthetic-attempt-demo-45 --at 2026-12-10T12:00:00Z
backend/venv/bin/python -B scripts/manage_synthetic_workflow.py list-attempts --journal data/research/synthetic_workflow.sqlite3 --status succeeded --limit 20 --offset 0
backend/venv/bin/python -B scripts/manage_synthetic_workflow.py show-attempt --journal data/research/synthetic_workflow.sqlite3 --attempt-id synthetic-attempt-demo-45
backend/venv/bin/python -B scripts/manage_synthetic_workflow.py reconcile --journal data/research/synthetic_workflow.sqlite3 --inventory-db data/research/synthetic_inventory.sqlite3 --attempt-id synthetic-attempt-demo-45 --at 2026-12-10T12:00:00Z
```

The explicit December clock above is an **injected demonstration clock**. Without
`--at`, default attempt time is current UTC and future fixture observations are refused.
Do not call the injected timestamps real collection evidence.

For the tested five-week lifecycle demonstration, run these period/fixture pairs in
order, each with its own attempt ID and the same injected clock:

| Period | Fixture | Expected target-ID-1 result |
| --- | --- | --- |
| 2026-W45 | positive | active, 3 unique observations |
| 2026-W46 | complete-absence | active, first absence |
| 2026-W47 | complete-absence | stale_candidate, 1 stale transition |
| 2026-W48 | complete-absence | archived, 1 archive transition |
| 2026-W49 | restore | active, 1 restored transition |

A technical failure retry uses the same period/fixture and a new ID, e.g.
`--attempt-id synthetic-attempt-retry-45 --retry-of synthetic-attempt-demo-45`.
Reconcile started/interrupted attempts first. Do not change period/fixture to disguise
a retry. No CLI accepts an arbitrary data path, URL or Python fixture provider.

`preview` opens only query-only disk connections and applies the exact inventory
operations to an ephemeral RAM SQLite copy (foreign-key constraints enabled). It
writes no disk batch, event, enrollment or attempt receipt; byte-identity is tested.
It predicts counts/outcome or refuses an invalid chronological plan. Preview is not
permission and is not a reservation against subsequent writers.

Exit codes: **0** successful command/confirmed success; **1** confirmed failed workflow;
**2** refused/invalid command or storage error; **3** started/interrupted outcome needing
operator attention. Argument errors and operational errors use sanitized JSON. Commands
are foreground-only and install no automatic trigger. Use opaque, non-sensitive IDs.

## Read-only research API

Under the existing opt-in research factory:

- GET `/api/research/synthetic/workflow/attempts`
- GET `/api/research/synthetic/workflow/attempts/{attempt_id}`
- GET `/api/research/synthetic/workflow/summary`

List supports status and bounded pagination (limit 1–50, offset 0–1000), ordered by
start timestamp then stable ID. Detail returns one safe attempt; summary counts latest
statuses, not total lifecycle changes or unique operations. Multiple retry attempts
may refer to the same logical operation, so do not sum their metrics as new inventory.

Strict typed responses carry schema v1.0.0, `input_kind=synthetic_only`,
`operational_authorization=false`, `real_data_eligible=false`,
`manual_execution_only=true`, `execution_via_api=false`. Errors are sanitized 422,
404, 403 or 503. Bodies/extra queries/duplicate filters/invalid IDs are refused.
No run/retry/reconcile/cleanup endpoint exists. Ordinary reads neither initialize
nor execute anything and access only the workflow history file.

The Step 8 numeric-loopback peer/Host/Origin safety model and protected storage guards
are reused. No proxy forwarding trust, public CORS access, authenticated-user claim,
public server or deployment is enabled. Bind the existing research application to
`127.0.0.1` only; use the existing explicit loopback Vite development proxy. Legacy
routes and prior seven research panels remain unchanged.

## Frontend and localization

The eighth `/research-demo/` panel reads actual API history, supports status filtering,
attempt selection and pagination, and displays period, fixture/version/digest, start,
observation/finish times, processed/created/updated/stale/archived/restored counts,
retry parent, source failure/interruption reason, reconciliation and receipt reuse.
No run, retry, reconciliation, ingestion or cleanup button is present. Manual CLI-only
and synthetic provenance warnings are prominent. HY is default; EN/RU translate the
workflow vocabulary and explanations. Stable IDs/fixture codes are not translated.

Native labeled controls, visible existing focus styles, text statuses, live loading/
error messages and the shared responsive review grid are reused. Aborted/late reads
cannot replace newer selection/filter results. No hardcoded outcome data appears in
the UI; checked-in captures are tests only. Separate list/summary requests can reflect
different instants during CLI activity; reload for a fresh view, without assuming a
cross-request snapshot. Other panels retain independent clients/controllers.

## Verification

Focused backend coverage: ISO boundaries/timezones; exact fixture provenance/version;
seed/enrollment refusal; byte-identical preview; source/duplicate/partial/error evidence;
Step 9 cleanup/stale/archive/restore; append-only transitions/persistence; exact duplicate
operations; explicit retry parents; all injected crash windows; no false failure after
commit; unresolved/wrong inventory evidence; reconciliation/claim race; cross-journal
receipt/period protection; concurrent same/different operations; backward clocks;
review byte preservation; read-only API/filter/pagination/storage sanitization; no
network/model/reference/project-DB I/O; DENY; CLI exits and frontend fixture parity.

Frontend coverage: typed captures/flags/provenance/clocks, bounded fixed GET routes,
status filters/history/selection/summaries, empty/errors, cancellation/stale reads,
HY/EN/RU, native callbacks/labels, manual-only controls and prior-panel isolation.

Final verification:

| Check | Result |
| --- | --- |
| New focused backend workflow tests | 43/43 passed |
| Complete backend suite | 848/848 passed (805 existing + 43 new), zero skipped |
| Additional concurrency stress | 40/40 executions passed (two concurrency cases, 20 repetitions each) |
| New focused frontend tests | 19/19 passed |
| Complete frontend suite | 235/235 passed (216 existing + 19 new), zero skipped |
| Production build, `/tmp/rentwise-step10-build` | passed |
| Lint | passed; 10 pre-existing warnings, no new warnings |

Combined unique suite count: **1,083 passing tests**. The initial complete run exposed
an intermittent SQLite I/O exception during simultaneous journal claims. Journal
storage errors now produce controlled refusals; repeated concurrency checks and the
final complete run passed. An explicit injected SQLite failure test verifies sanitized
503 output. No claim of immunity to disk faults or guaranteed progress under contention
is made.

The five-week CLI sequence above was also exercised in temporary storage: 3, 2, 2, 2,
3 processed observations, one stale transition in W47, one archive in W48 and one
restoration in W49. No project runtime journal or inventory was created.

Safe focused verification (temporary synthetic databases only):

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_weekly_runner
```

Existing regression tests retain their approved checked-in reference-file reads and
ephemeral synthetic ML tests. New runner/preview/tests do not read those references,
models or datasets. The complete backend runner redirects the protected ingestion
regression fixture to a temporary stand-in rather than opening the project database.

## Limitations and remaining gates

Single-process/private local demonstration, SQLite single-writer/file-owner assumptions,
application-level append-only semantics, finite shipped fixture universe and fixed
uncalibrated thresholds. Source failures remain synthetic failures, not evidence of
real unavailability. Only fixture/schema v1 is supported; no forced version replacement.
The review namespace remains separate with no cross-database review mutation. Pagination
limits online history viewing while the full journal remains retained. Live browser,
viewport and screen-reader testing is not claimed; current UI checks use React static
rendering, native callbacks and controllers.

No real source rights, real-data readiness, ML accuracy or geographic accuracy was
established. All 34 real reference coordinates remain unverified. Operational weekly
acquisition and autonomous scheduling remain **not implemented/not authorized**.

## Files in this change

Created:

- `backend/app/datasets/weekly_runner_contracts.py`
- `backend/app/datasets/weekly_runner.py`
- `backend/app/db/workflow_inventory.py`
- `backend/app/db/workflow_journal.py`
- `backend/app/api/workflow_schemas.py`
- `backend/app/api/synthetic_workflow.py`
- `backend/tests/test_weekly_runner.py`
- `scripts/manage_synthetic_workflow.py`
- `frontend/src/api/workflowAdapter.js`
- `frontend/src/research/workflowController.js`
- `frontend/src/components/SyntheticWorkflow.jsx`
- `frontend/tests/workflow.test.mjs`
- `frontend/tests/fixtures/synthetic-workflow.json`
- `docs/synthetic_weekly_workflow.md`

Modified:

- `backend/app/db/synthetic_inventory.py` (trusted shared-transaction hook)
- `backend/app/api/synthetic_inventory.py` (reuse bounded parser with workflow statuses)
- `backend/app/research.py` (read-only router/config)
- `frontend/src/api/researchClient.js`
- `frontend/src/components/SyntheticResearch.jsx`
- `frontend/src/research/translations.js`
- `frontend/tests/build-isolation.test.mjs`
- `docs/assignment_completion_roadmap.md`

No unrelated workspace edits were reverted. No scheduler, acquisition guard/provider,
legacy service, real database, ontology artifact or model artifact was changed.

## Exactly one recommended next step

A **synthetic end-to-end acceptance and evidence pack** covering the eight research
panels and manual lifecycle/recovery commands, under separate approval. Do not enable
real ingestion, automatic scheduling, deployment or real-data training. Stop after Step 10.

## Remediation Step 4 operator procedure

Use one canonical journal per enrolled synthetic inventory for execution and recovery.
Alternate journals can recognize an existing receipt or reject a conflicting period,
but their attempt histories are independent. Keep the matching journal and inventory
together. If either store is unavailable or points at the wrong inventory, restore
access to the original pair before drawing a conclusion from reconciliation.

Use the startup exports for the two synthetic paths. These commands inspect an
attempt and its append-only event history without modifying either store:

```sh
backend/venv/bin/python -B scripts/manage_synthetic_workflow.py show-attempt \
  --journal "$RENTWISE_SYNTHETIC_WORKFLOW_DB" --attempt-id synthetic-attempt-first
backend/venv/bin/python -B scripts/manage_synthetic_workflow.py show-events \
  --journal "$RENTWISE_SYNTHETIC_WORKFLOW_DB" --attempt-id synthetic-attempt-first --limit 20 --offset 0
```

`show-events` returns the current attempt, total revisions, pagination, and event
status, time, reconciliation flag, and sanitized error category. Its exit code
reflects whether inspection succeeded. Execution commands retain exit 0 for success,
1 for a recorded failure, 2 for a refused command, and 3 for a started or interrupted
outcome. Exit 2 provides an allowlisted reason where possible. Exception text,
filesystem paths, fixture payloads, and review notes are outside these diagnostics.

For an interrupted attempt, run `reconcile` with both original store paths and the
attempt ID after the executor stops. An intact receipt confirms the prior outcome.
A confirmed absence of a receipt permits a new attempt ID with `--retry-of` pointing
to the latest attempt. Unavailable evidence keeps the journal blocked. An ordinary
execution error after the durable claim also records an outcome through the same
receipt check. Exact successful replay returns the recorded attempt and creates no
additional event. A success replay cannot substitute an unrelated retry parent.

**Retention.** Active, stale, archived, and restored states retain their immutable
evidence and events for the lifetime of the synthetic demo stores. Archival changes
visibility and state. It does not erase the record or its review history. Failed and
partial snapshots cannot authorize cleanup. Retention, backups and any deletion
requirements for future authorized real data need a separate source-specific policy.

The manual CLI and pure weekly slot helper remain the supported demonstration. A
future scheduler would need separately authorized acquisition, a covered snapshot
contract, single-writer ownership, monitoring and a recovery procedure. The
synthetic fixture and journal interfaces carry no source authority.
