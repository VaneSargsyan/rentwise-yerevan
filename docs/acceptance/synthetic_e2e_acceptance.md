# Synthetic end-to-end acceptance scenarios

Observed in Step 11 on 20 November 2026. Scope: actual FastAPI TestClient requests,
existing CLI/service contracts and temporary SQLite files, plus separate frontend
component/controller integration. **Not a real-browser end-to-end claim.**

Reproduce from repository root:

```sh
backend/venv/bin/python -B scripts/run_offline_tests.py --suite acceptance
node --test frontend/tests/acceptance.test.mjs
```

The second command resolves dependencies from the checked-in frontend package. The
full frontend command is `npm --prefix frontend test`. See
[verification](verification_results.md) for exact outputs and exit codes.

## Scenario A — startup, routes and fail-closed readiness

Test: `SyntheticAcceptance.test_actual_app_openapi_routes_and_uninitialized_readiness`
in `backend/tests/test_synthetic_acceptance.py`.

Actual observations: research lifespan starts; `/openapi.json` returns 200 with
**14 paths / 15 HTTP operations**, all under `/api/research/synthetic`. Models are
lazy providers. `/health` returns **404**: no dedicated research health/readiness
endpoint exists. Uninitialized queue/inventory/workflow reads return **503**, create
no files and do not seed/reset storage. Legacy predict/index/location routes are
absent. This is controlled resource unavailability, not a health endpoint claim.

## Scenario B — eight real research interfaces and persistent lifecycle

Test: `test_eight_features_and_persistent_lifecycle_end_to_end`.

The test explicitly calls the existing review/inventory initialization and seeding
CLIs and workflow journal enrollment with temporary paths. All requests use a numeric
loopback Host/peer in process; no server is exposed. HTTP responses and predictions
are actual application results, not mocked responses. The estimate and coordinate
providers fit only their server-owned ephemeral synthetic models; no serialized model
is loaded/written and no real data is trained. A fixed server clock is injected for
review decisions, and the weekly fixture/attempt clocks are explicit synthetic values.

| Stage | Expected | Actual test-supported observation |
| --- | --- | --- |
| POST estimate, floor 0 | positive AMD estimate, synthetic provenance, no invented uncertainty | 200; linear regression; 228546.91 AMD; model `synthetic-research-1.0.0`; uncertainty unavailable; verified fair rent false |
| Repeat estimate / missing floor | deterministic same request; zero distinct from missing | repeated response equal; nullable floor appears in missing-feature list |
| GET district statistics | all districts, explicit sample SD | 200; 12 districts; Arabkir fixture sample SD 100000 AMD |
| GET risk indicators | explainable review signs without fraud score | 200; two recommendations; aggregate fraud scoring false |
| POST invented coordinate valuation | synthetic interior only, operational flags false | 200; `synthetic_research_estimate`; operational coordinate valuation and real-data eligibility false |
| GET ontology explore | bounded synthetic entities | 200; 21 entities; operational authorization false |
| GET seeded review queue | only eligible synthetic outliers | 200; two records |
| PATCH under_review then reviewed | note-required legal transitions, immutable history | two successful writes; reviewed status; three events; fixed local demo actor |
| Repeat review seed | preserve decisions | review bytes/history unchanged |
| W45 positive | active | active |
| W46 complete absence | retain after one absence | active |
| W47 second complete absence | stale candidacy | stale_candidate; one stale transition |
| W48 third/new absence | conservative archive | archived; one archive transition |
| W49 restore | strong positive evidence restores | active; one restoration |
| Duplicate W49 invocation | no duplicate state/events | replay flag true; all three DB files byte-identical |
| Reopen application/storage | durable review/inventory/attempt state | reviewed + 3 events; active inventory + 8 events; 5 succeeded attempts |
| Read-only API inspection | no automatic writes | all three files remain byte-identical |

Actual training fingerprint from the acceptance output:
`7a370fbd2edb68e429f3c05b6ab9f5a8c8071361f1993c1efe2114b946071d8a`.
This identifies invented generator data, not authorized rental market evidence.
The recorded numeric estimate is an environment-specific synthetic regression
observation, not a universal golden prediction or fair-price recommendation.

**Integration boundary:** statistics, risk, model, coordinate, ontology and inventory
have deliberately distinct fixture populations. Inventory/review identities are not
implicitly joined. This combined scenario tests interfaces/persistence together; it
does not establish a unified real listing → training cohort → valuation pipeline.
Neither inventory archival nor review approval grants permission or retrains a model.

## Scenario C — interruption, unresolved evidence and proof-based recovery

Test: `test_recovery_reconciliation_and_explicit_unresolved_evidence`.

An explicit crash hook interrupts after inventory receipt commit. API history first
shows `started`. Evidence-read failure injection makes reconciliation return
`interrupted / inventory_evidence_unavailable`; another CLI run is refused with exit
**2**, not silently executed. With evidence available again, reconciliation returns
`succeeded`, marks it reconciled, and leaves inventory bytes unchanged. No inventory
operation is replayed. Fault injection changes evidence availability only; it never
fakes a successful backend response.

Additional existing `test_weekly_runner.py` tests cover crashes before inventory
commit, transaction rollback, retry parents, clocks, cross-journal periods, wrong
inventory identity and no false failure after a committed receipt. These conclusions
assume intact enrolled local SQLite files; independently rolling back/replacing files
requires operator review and is outside the guarantee.

## Scenario D — conservative absence and revision conflicts

Test: `test_partial_failed_snapshots_and_review_revision_conflicts`.

A stale review revision returns **409** without changing its bytes. A complete absence
followed by a partial snapshot and a failed source fixture leaves target inventory
`active`, with zero qualifying absences; the failed source attempt is recorded as
failed. Failure is not disappearance or a reason for archival.

## Scenario E — negative HTTP boundaries

Test: `test_negative_http_boundaries_and_sanitized_errors`.

Unexpected storage-path queries, oversized pagination and invalid estimate inputs
return **422**. Cross-origin persistent-storage reads return **403**. Caller SPARQL,
remote graph/URL parameters and raw submitted sentinels are not accepted/exposed.
Inventory cleanup and workflow run/reconcile HTTP actions do not exist (404/405).
The review PATCH remains a local guarded demo mutation, not authenticated identity.

## Frontend integration evidence

`frontend/tests/acceptance.test.mjs` adds four tests: all eight panels render with
Armenian defaults/unique labeled IDs; eight controllers use one strict client across
nine initial requests (workflow list + summary); one malformed panel fails closed
without disturbing seven others; inventory/workflow requests remain GET-only.

Frontend responses are explicitly mocked captures/stubs for transport/controller
checks, unlike the real backend acceptance scenario. Existing per-panel tests cover
loading/empty/error states, HY/EN/RU rendering, notes, callbacks and cancellation.
These do not prove mounted language switching, focus visibility, keyboard navigation
or viewport layout; use the [manual browser checklist](browser_accessibility_checklist.md).

## Corrections and execution history

No product defect correction was required. The first new harness run failed 4/5 cases
because macOS resolved temporary paths under `/private` while its test-only SQLite
allowlist initially recognized only the unresolved path/URI. The allowlist was
corrected to accept both canonical spellings **within the same temporary directory**.
The next run failed 1/5 because a test incorrectly expected a Python exception from
a CLI that sanitizes refusals into exit code 2; it now checks that actual CLI contract.
Both failures and the final passing output are retained in the evidence directory.
No state-machine rule, API response or existing regression assertion was weakened.

Observed evidence is saved in `evidence/acceptance.log` and
`evidence/frontend_acceptance.log`; initial harness failures are separately labeled.
No project runtime databases were created/reset. Temporary files are automatically
removed after testing. The acceptance clock **2026-12-10** is invented/injected and
must not be confused with audit date or actual collection evidence.
