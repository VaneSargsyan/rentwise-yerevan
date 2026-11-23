# Security and isolation acceptance

Scope: local synthetic research contracts, not a penetration test, security certificate
or authorization to operate on real listings. Evidence is source inspection plus
executed negative/integration tests; see [verification](verification_results.md).
No external source was contacted to prove denial. Project databases, real listing
rows and credential stores were not opened. Actual runtime grant/migration contents
are therefore **NOT VERIFIED**, not assumed empty or approved.

| Boundary | Evidence | Test-supported conclusion | Limit / assumption |
| --- | --- | --- | --- |
| Operational acquisition | `backend/tests/test_operational_authorization.py`, `evaluate_operational_authorization` | WSE/CBA/Overpass remain deny-only; environment/manifest flags cannot enable them | No trusted positive issuer was established; synthetic allow providers are not operational authority |
| WSE and CBA pre-fetch | `test_guarded_fetch_session_and_cba_never_construct_or_use_clients`, `test_supplied_session_never_touched` | Denial precedes session creation/use, DNS and connections under mocked tripwires | No real request was sent; does not validate an external provider's current schema |
| Overpass pre-fetch | `test_university_cli_denies_before_requests_or_output_write` | Denies before POST or output file creation | No geography fetched or verified |
| Exact provenance/membership | Governance, observation, authorization, extraction and freshness regression modules | Missing/withdrawn/expired/incompatible evidence fails closed on temporary fixtures | No project DB state was inferred from legacy strings or historical email |
| Synthetic application isolation | New acceptance checks exact OpenAPI route set; `frontend/tests/build-isolation.test.mjs` | 14 paths/15 operations; legacy prediction/index/location routes absent; compiled research excludes legacy map/fonts/endpoints | Main legacy application was not started; its file-backed responses remain outside this acceptance |
| Untrusted SPARQL/remote RDF | Acceptance negative HTTP test; `test_ontology_explorer.py`, query tests | Caller query/URL/graph arguments rejected with 422; server-owned prepared operations only | A curated explorer is not a general remote RDF service |
| Fixture allowlist | `test_weekly_runner.py` fixture/provenance/version tests | URLs, modules, unknown names and changed manifests cannot execute as fixtures | Server code and checked-in fixture generators are trusted; identifiers are not real permissions |
| HTTP database paths | Acceptance `?db=...` negative tests; review/inventory/workflow API tests | Unexpected paths/filters rejected; only server-owned storage configuration used | Operator CLI paths remain explicitly configurable, guarded by filename/schema/protected aliases |
| Persistent mutations | Review queue local peer+Host+Origin guard, JSON/demo marker, revision and retry IDs | Cross-origin/forwarded/remote access refused; failed edits do not append events | Fixed demo actor is not authentication; do not expose publicly or via a tunnel/proxy |
| Inventory/workflow HTTP | Actual route/method tests | Read-only; no run, retry, reconciliation, cleanup or seed action exists | These mutations are explicit local CLI operations only |
| Database isolation | New acceptance `sqlite3.connect` allowlist | All acceptance SQLite opens remain under its temporary directory or RAM | Broader regression runner redirects the protected ingestion test to a temporary stand-in; no skip/bypass of its assertions |
| Network/artifact isolation | Acceptance guards for sockets, requests, urllib and joblib load/dump | Actual ASGI+CLI acceptance succeeds without those external/artifact operations | This is call-level evidence, not an OS firewall; existing regression fixtures have their own guards/mocks |
| Scheduler isolation | Source inspection of factory/runner/CLI plus startup/uninitialized-resource tests | No automatic runner call, scheduled task or HTTP execution path added | No claim that slot calculations constitute live weekly ingestion |
| Audit/recovery | Review/inventory/workflow immutability, rollback and crash tests | Application-level append-only events, atomic inventory receipts, replay-safe reconciliation | SQLite/file owner can tamper or restore files; not cryptographic evidence; paired backup integrity assumed |
| Privacy/errors | Strict DTOs/adapters and negative acceptance sentinels | No raw descriptions/contact fields or submitted values/traces in public errors | Plain review notes have limited heuristics, not a complete PII detector; enter synthetic demo text only |

## Observed limitations and findings

- Research has no dedicated `/health` or `/ready`; actual `/health` is 404. Uninitialized
  storage routes return controlled 503 and create nothing. No health endpoint was added.
- Existing model initialization is lazy and trains only server-owned synthetic data.
  The acceptance test exercised those actual providers; it did not train from inventory
  or real data and did not persist a serialized model. Synthetic fitting remains part
  of existing regression tests, not operational model approval.
- Geographic structural checks are not accuracy verification. Existing approved
  regression `test_checked_in_reference_inventory_and_manifest` asserts 34 unverified
  coordinates and only 12 confirmed identities. No fresh coordinate verification,
  real boundary acquisition or apartment geocoding occurred.
- The development proxy is explicitly loopback-only. Production research transport is
  disabled by `frontend/researchProxy.js`; a successful build is not deployed API
  functionality. Do not broaden it merely to pass a demonstration.
- Review, inventory, model and ontology populations are separate fixtures. Matching
  numeric IDs are not a valid cross-system identity map. Decisions never authorize
  collection, ownership, authenticity, real availability, training or serving.
- Earlier technical permission/grant schemas and synthetic authority examples are
  not evidence of actual operational rights. Real source permissions, exact verified
  observations, current feature authorizations and downstream invalidation remain
  independent prerequisites.

## Git, secrets and resource review

Step 11 adds only acceptance tests, a repository-relative offline test harness and
this evidence pack (plus a roadmap documentation update). No product logic or existing
regression assertion was changed. Git began with seven tracked modified files and a
large pre-existing untracked implementation tree; no unrelated edits were reverted,
staged or committed. Source-only handoff remains a critical reproducibility gap.

`git ls-files '*.db' '*.sqlite' '*.sqlite3' '*-wal' '*-shm'` produced no tracked runtime
DB paths. No commit was created. `git diff --check` and an additional changed-file
whitespace/credential-pattern check are recorded in verification evidence. Reports
and copied logs use repository-relative/sanitized paths. The secret-pattern check
covers Step 11 additions only; it is not a scan of private credentials or all datasets.

Observed evidence is preserved, not fabricated: failed harness outputs are labeled,
final suite logs include counts/skips, browser discovery unavailability is recorded,
and no screenshots or external approval results were invented.
