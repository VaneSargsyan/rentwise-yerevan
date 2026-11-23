# Step 8 — persistent synthetic outlier review queue

## Scope and architecture

The sixth `/research-demo/` panel uses the existing isolated research application,
not the legacy application. Operational acquisition remains **DENY**. This workflow
neither changes permissions nor approves observations for real-data processing.
All records are invented fixtures, never verified market measurements.

Inspected the assignment audit, completion roadmap, ontology explorer documentation,
research routers/client/panels, risk/MAD code, synthetic fixtures, weekly review
contracts/lifecycle, protected database paths, translation architecture and tests.
The existing weekly `ReviewItem`, `ReviewEvidence`, `ReviewEntry` and
`reviewer_action` contracts are reused. Their acknowledged/resolved actions map to
this demonstration's under-review/closed decisions. No weekly worker, scheduler,
new detector, acquisition provider or legacy ingestion integration was introduced.

`synthetic_review_queue.seed_candidates()` is pure fixture selection.
`db.synthetic_reviews` persists immutable source snapshots and review events.
The API and browser never submit source rows or seed data. Client controllers
handle bounded reads, cancellations, optimistic revision conflicts and retry IDs.

## Persistence and initialization

Default local file: `data/research/synthetic_review_queue.sqlite3` (gitignored).
Override only through the server-owned `RENTWISE_SYNTHETIC_REVIEW_DB` environment
variable or application factory argument `review_db_path`. No request accepts a
path. Application startup does not create, migrate, open or seed this database.
Tests use temporary SQLite files, never the default runtime file.

SQLite fits this single-machine demonstration without adding a service or dependency.
Schema v1 uses `PRAGMA application_id`, `user_version`, a schema checksum and exact
DDL validation. Unknown schemas, removed append-only triggers and unsupported
versions fail closed. Future versions require an explicit reviewed migration;
there is no automatic upgrade or destructive reset fallback.

Tables:

- `review_schema`: immutable version/checksum.
- `reviews`: stable SHA-256-derived review ID, unique synthetic listing ID, synthetic
  source constraint, canonical district and immutable JSON detection snapshot.
- `review_events`: unique event ID and request ID, review foreign key, unique
  `(review_id, revision)`, previous/new status constraints, server timestamp, fixed
  actor, plain note, event type, request digest and shared lifecycle decision.

Current state is derived from the latest event: there is no mutable current-status
row to become inconsistent with history. Reads use query-only connections and a
single SQLite snapshot, including detail plus history. Writes use `BEGIN IMMEDIATE`;
source creation or status change and its event commit together or roll back together.
All SQL parameters from clients are bound. List and history pagination are bounded
(limit 1–50, offset 0–1000); records sort by stable ID, events by revision.

Existing files are never replaced. Only `synthetic_review_queue.sqlite3` or
`synthetic-review-*.sqlite3` filenames are accepted. Existing protected production,
staging and replay paths/aliases are rejected using the existing path guard, then
the dedicated schema is checked. New files are created exclusively with mode 0600.
Path names, schema markers and environment variables are not authorization evidence.
The file owner must keep the directory private and must not race file replacements.

Run explicitly from the repository root:

```sh
backend/venv/bin/python -B scripts/manage_synthetic_reviews.py --db data/research/synthetic_review_queue.sqlite3 init
backend/venv/bin/python -B scripts/manage_synthetic_reviews.py --db data/research/synthetic_review_queue.sqlite3 seed
backend/venv/bin/python -B scripts/manage_synthetic_reviews.py --db data/research/synthetic_review_queue.sqlite3 status
backend/venv/bin/python -B -m uvicorn backend.app.research:create_research_app --factory --host 127.0.0.1 --port 8001 --no-access-log
```

For the existing development proxy, run from `frontend/`:

```sh
RENTWISE_RESEARCH_TARGET=http://127.0.0.1:8001 npm run dev -- --host 127.0.0.1
```

Use the numeric loopback `/research-demo/` URL. Do not bind either service to a public
interface. No server was deployed or runtime queue created as part of implementation.

Seed is explicit, atomic and idempotent. Identical candidates add nothing; previous
notes, statuses and events remain unchanged. New eligible fixture identities may be
added. Changed evidence for an existing identity raises a conflict rather than
silently rewriting its snapshot. A future fixture/evidence upgrade needs its own
versioned reconciliation design.

Reset procedure: stop the local service, archive the complete old database outside
its active path, and initialize/seed a **new** allowed path (then explicitly configure
that path). Retain the archive if review history matters. There is no reset/delete
HTTP endpoint or command that erases decisions. Do not copy over an active file.

## Detector and eligibility

The queue calls the existing risk evaluator and same-district leave-one-out MAD
outlier detector; it does not recompute their formula. Score is
`(rent_per_sqm - peer_median) / (1.4826 * peer_MAD)`, with threshold `|score| > 3.5`,
at least five eligible peer observations and positive MAD. The candidate is excluded
from its peer baseline. Existing invalid-input, insufficient-data and zero-MAD
policies remain authoritative; no citywide fallback is substituted.

Only `review_recommended` results classified `unusually_high` or `unusually_low`
enter this queue. Currently exactly `synthetic:7` and `synthetic:8` qualify:

| Listing | AMD/m² monthly | Peer median | MAD | Peers | Score |
| --- | ---: | ---: | ---: | ---: | ---: |
| synthetic:7 | 12000 | 4000 | 200 | 7 | 26.979630 |
| synthetic:8 | 1000 | 4100 | 200 | 7 | -10.454607 |

Normal observations, the insufficient-data example and invalid-area example are
excluded. Stable observation/run IDs, original currency evidence, reason code,
thresholds, detector version and shared evidence/dependency hashes are retained.
AMD rent is already normalized; no second conversion occurs. No apartment
coordinates, contacts, descriptions or raw listing text are persisted.

These are **statistical price anomalies** prompting review. A low price may merit a
pricing concern; neither direction establishes a fraud-related indicator, fraudulent
conduct, a predatory price or fair market rent. The API explicitly reports that
fraud-related evidence was not assessed. No score purporting to be fraud probability
or automated punitive action exists.

## Status workflow and audit semantics

| Current | Allowed next states |
| --- | --- |
| pending | under_review, dismissed |
| under_review | reviewed, dismissed |
| reviewed | none |
| dismissed | none |

Reopening and note-only edits are not supported. Closing as reviewed or dismissed
requires a nonblank note. Notes are trimmed, limited to 500 characters and reject
HTML delimiters, control characters and common contact/link patterns. These checks
are not a complete personal-data detector: do not enter names or other personal data.
Notes remain plain text in their original language and React escapes them.

The fixed `synthetic-local-demo-reviewer` is explicitly **not an authenticated user**;
the seed actor is `synthetic-review-seed`. Creation time comes from the deterministic
fixture; decision time comes from the server's UTC clock. Backdated decisions are
rejected. Record creation time is immutable, updated time is the latest event time.

A PATCH requires `expected_revision` and a caller-generated `request_id`. Stale or
unsupported transitions conflict. An identical retry returns its original event
without inserting another event, alongside the current state/history. Reusing that
ID with a different payload conflicts. SQLite serialization and unique constraints
allow only one winner for concurrent edits. Client retries of unchanged submissions
reuse the same ID. Cancelling a client request does not undo a server commit.

UPDATE/DELETE triggers protect all journal tables; the API offers no history edit or
delete methods. This is application/SQLite-level append-only history, **not
cryptographic tamper resistance**. A filesystem owner can alter SQLite, remove and
restore triggers or replace the entire file. Secure multiuser audit storage and
identity authentication require separate work.

## API contract and security boundary

Under `/api/research/synthetic/outlier-reviews`:

| Method/path | Contract |
| --- | --- |
| GET base | status/district filters, limit/offset, deterministic records and total |
| GET `/{review_id}` | current review and ordered history in one read snapshot |
| GET `/{review_id}/history` | bounded event page and total |
| PATCH `/{review_id}` | strict status, revision, request ID and optional note; returns current detail, event and replay flag |

All responses carry schema `1.0.0`, `input_kind=synthetic_only`,
`operational_authorization=false`, `real_data_eligible=false` and
`authenticated_reviewer=false`. Strict DTOs reject extra request fields, nonfinite
numbers and arbitrary reviewer identities. Sanitized errors: 422 invalid request,
404 unknown ID, 409 conflict, 403 loopback required, 503 store unavailable. No raw
submitted values, notes, SQL errors, paths or stack traces appear in errors.

All queue routes check BOTH numeric loopback peer and numeric loopback Host, reject
forwarding headers and cross-origin/cross-site browser requests. PATCH additionally
requires JSON and `X-Rentwise-Synthetic-Review: local-demo`. This header is a CSRF
marker, not a password. No CORS access or trusted reverse proxy is enabled. The Vite
proxy preserves Host/Origin for same-origin development. Never expose this mutable
unauthenticated demonstration through a public host, proxy, tunnel or deployment.
The main application and legacy routes remain unchanged.

The path/schema guards do not establish real-data eligibility. No WSE data, project
listing DB, published CSV, reference file, serialized model or network is used by
the queue's seed/read/write path. Other existing synthetic research panels retain
their own isolated fixture/model dependencies. Acquisition providers/guards were
not changed; a review decision cannot authorize collection or model use.

## Frontend and localization

The existing page retains its five panels and adds a sixth independent queue panel.
The user explicitly loads it, filters status/district, selects a review, reads the
explanation/median/MAD/score/threshold/peer count and audit events, then saves an
allowlisted transition. Closing needs a note. Filtered rows that no longer match
are removed after save; the saved detail remains visible. Conflicts request a detail
reload rather than silently overwriting another decision. Reads are cancelled and
late responses ignored; controls prevent edits racing a mutation. Failure never
fabricates local success or review records.

HY remains default; EN/RU translate warnings, controls, explanations, statuses,
feedback and history labels. Stable IDs, source/version codes and user notes are
not translated. Native selects/buttons/textarea have labels, focus indicators,
validation associations, live status/error messages, bounded text and responsive
single-column layout. Status is always text, not color alone.

## Verification

Tests use temporary synthetic databases and captured synthetic API fixtures.
Focused backend coverage includes persistence/restart, exact seed eligibility,
idempotency, transitions/notes, rollback injection, concurrent writes, replay
conflicts, immutable history, pagination/filter validation, SQL literal safety,
protected aliases, unknown schemas, local/origin/CSRF guards, sanitized failures,
no external I/O, designated SQLite connections, frontend fixture parity and DENY.
Frontend coverage includes strict response contracts, safe request transport,
loading/filter/detail/save behavior, required notes, conflict/network retries,
stale responses, empty/error cases, escaping, HY/EN/RU, semantic controls and
independence. Compiled bundle isolation also checks the sixth endpoint.

Final verification:

| Check | Result |
| --- | --- |
| New backend queue tests | 29/29 passed |
| Complete backend suite | 763/763 passed (734 existing + 29 new), zero skipped |
| New frontend queue tests | 24/24 passed |
| Complete frontend suite | 198/198 passed (174 existing + 24 new), zero skipped |
| Production build, output in `/tmp/rentwise-step8-build` | passed |
| Lint | passed with 10 pre-existing warnings, no new warnings |

The complete backend run used the existing temporary-stand-in regression harness;
no production/staging/replay database was opened. All queue persistence, concurrency
and restart tests used temporary databases. Final combined unique test count is
961 passing tests across backend and frontend; no real-world readiness is implied.

Safe focused verification (uses only temporary synthetic databases):

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_synthetic_reviews
```

No real-data readiness or market-accuracy conclusion follows from these tests.
Live browser/screen-reader/viewport testing remains unverified; current UI tests
exercise server-rendered React markup, actual element callbacks and controllers,
not a browser accessibility engine. Existing regression tests may read approved
checked-in reference files and train ephemeral synthetic models; queue-focused
tests do neither. The existing protected ingestion regression path is redirected
to a temporary stand-in, preserving its assertions without opening the project DB.

## Exactly one recommended next implementation step

Persistent **synthetic inventory lifecycle integration**, under separate approval.
Do not activate weekly scheduling, real ingestion/training or deployment.

## Files in this change

Created:

- `backend/app/datasets/synthetic_review_queue.py`
- `backend/app/db/synthetic_reviews.py`
- `backend/app/api/review_schemas.py`
- `backend/app/api/synthetic_reviews.py`
- `backend/tests/test_synthetic_reviews.py`
- `scripts/manage_synthetic_reviews.py`
- `frontend/src/api/reviewAdapter.js`
- `frontend/src/research/reviewController.js`
- `frontend/src/components/SyntheticReviewQueue.jsx`
- `frontend/tests/reviews.test.mjs`
- `frontend/tests/fixtures/synthetic-reviews.json`
- `docs/synthetic_outlier_review_queue.md`

Modified:

- `.gitignore`
- `backend/app/research.py`
- `frontend/src/api/researchClient.js`
- `frontend/src/components/SyntheticResearch.jsx`
- `frontend/src/research/translations.js`
- `frontend/src/research/research.css`
- `frontend/tests/build-isolation.test.mjs`

No unrelated pre-existing workspace changes were reverted or included as Step 8 work.
