# Assignment 18 completion roadmap — December 1, 2026 hard target


## Current Step 12 scope and deadline

The user now specifies **December 1, 2026** as the hard project-completion target.
Earlier December 28 plans below are historical, not the current engineering deadline.
Current detailed plan: [acceptance/december_1_completion_plan.md](acceptance/december_1_completion_plan.md).

One bounded gap closed in synthetic scope: **R34 Calibrated prediction uncertainty**,
using disjoint proper-training/calibration/holdout groups, finite-sample conformal
rank, untouched evaluation, offline CLI, additive API and optional HY/EN/RU view.
Existing estimates remain uncertainty-unavailable; no real-market coverage claim.
R34 moves only to SYNTHETIC DEMO ONLY. Final verification: **870 backend**, **248
frontend**, **86 focused security**, **40 concurrency executions** passed; build
passed; lint retains ten existing warnings. No acquisition/permission/real-coordinate,
workflow scheduling or deployment change occurred. Browser remains unavailable.

Current 37-row counts: COMPLETE 4; PARTIAL 8; SYNTHETIC DEMO ONLY 15; MISSING 2;
BLOCKED 4; NOT VERIFIED 4. Remaining MISSING: R19 Autonomous scheduling and R36
Final release/submission package. Operational acquisition remains DENY.

Exactly one next implementation recommendation, requiring separate approval: a
reviewed source-only reproducible university demo/handoff/bootstrap package (R27/R36).
No second vertical slice was begun. See [the Step 12 report](acceptance/synthetic_prediction_intervals.md).

## Historical roadmap and earlier evidence (superseded dates)

Companion evidence: [full_project_assignment_audit.md](full_project_assignment_audit.md).
This is a **plan**, not permission to implement, acquire data, train real models or
deploy. Audit date/timezone: 20 November 2026, Asia/Yerevan. Deadline supplied by
the user: 28 December 2026, 38 calendar days after the audit date.

## Step 11 acceptance update

Observed local verification: **853 backend tests**, **239 frontend tests**, build
passed, 10 pre-existing lint warnings, and 40/40 repeated concurrency executions.
New cross-feature ASGI/CLI/storage acceptance covers all eight research features,
reopen/replay, conservative archival/restoration and receipt reconciliation. It does
not merge their distinct synthetic cohorts or validate the real rental market.

Evidence and the updated requirement assessment are under
[acceptance/assignment_traceability.md](acceptance/assignment_traceability.md) and
[acceptance/verification_results.md](acceptance/verification_results.md). The actual
browser connection was unavailable; mounted language switching, viewports, keyboard
and screen-reader checks remain explicitly NOT VERIFIED. No product behavior,
source permission, runtime database, scheduler or deployment was changed.

One next recommendation requiring separate approval: a reviewed source-only
reproducible university demo/handoff package, as scoped in
[acceptance/remaining_gaps_and_priorities.md](acceptance/remaining_gaps_and_priorities.md).
Operational acquisition remains DENY; the earlier plan and Step 10 update below are
historical stages, not evidence of real weekly ingestion completion.

## Implementation update — after Steps 7–10

Completed as **synthetic demonstrations**: read-only ontology explorer; persistent
outlier reviewer queue; persistent inventory lifecycle with conservative cleanup;
and the explicit offline weekly workflow runner with durable attempts, atomic
inventory receipts, retries/reconciliation and read-only HY/EN/RU history. Details:
[synthetic_weekly_workflow.md](synthetic_weekly_workflow.md),
[synthetic_inventory_lifecycle.md](synthetic_inventory_lifecycle.md),
[synthetic_outlier_review_queue.md](synthetic_outlier_review_queue.md).

Final Step 10 verification: **848 backend tests**, **235 frontend tests**, build
passed; lint retains 10 pre-existing warnings. Additional 40 concurrency executions
passed. Acquisition remains DENY; no real dataset/model/geographic approval was
established and all 34 real reference coordinates remain unverified.

This completes the manual synthetic workflow slice of the planned Dec 5–10 work.
It does **not** complete operational weekly ingestion, automatic scheduling, real
obsolete-listing cleanup, real-data training or deployment. No automatic trigger was
installed. The original starting-point counts and dated plan below remain historical;
they are not the latest verification counts.

One next recommendation, requiring separate approval: a synthetic end-to-end
acceptance and evidence pack for the eight panels and manual recovery workflows.

## 1. Starting point and decision rules

Verified locally: **715 backend tests**, **148 frontend tests**, production build
and RDF/reference structural checks pass; lint has 10 existing legacy warnings.
Ontology v0.1.0 is 1,035 triples; 34/34 active reference coordinates are unverified.
Thirty audit rows classify as COMPLETE 3, PARTIAL 9, DEMO ONLY 8, MISSING 6, BLOCKED 4.
These counts are equally counted software subrequirements, not a project completion
percentage. No real-data requirement is counted complete using synthetic evidence.

Highest-priority coding gaps are application integration: ontology, reviewer queue,
inventory lifecycle and scheduled workflow demonstration. They can be addressed
without another authority simulation or unapproved source access. Governance is a
necessary boundary, but additional mock trust infrastructure does not substitute
for these mandatory assignment features.

Use these rules throughout:

1. Keep operational acquisition DENY. This roadmap schedules **no live WSE/CBA/
   Overpass calls**, not even a trial scrape or periodic readiness poll.
2. Use server-owned explicitly synthetic fixtures for immediately actionable work.
3. Any real dataset use requires explicit, source/purpose-specific approval, adequate
   provenance and a correctly reviewed data contract. Never rename another source
   WSE or relabel real observations synthetic to satisfy existing guards.
4. Preserve the four existing research API contracts and legacy separation.
5. Treat geography, model accuracy and fairness claims as separate evidence gates.
   No district-center coordinate substitution or invented verified boundary.
6. Date ranges below are engineering targets/decision gates, not promised dates for
   external permission, instructor acceptance or geographic verification.
7. Only the one next implementation step in section 5 is recommended for immediate
   approval; subsequent phases need their own concrete scope approval.

## 2. Dependency-aware completion phases

| Target window | Implementation phase and deliverables | Dependencies / acceptance criteria | Assignment coverage |
|---|---|---|---|
| Nov 20–22, parallel planning gate | Confirm instructor interpretation of real acquisition vs approved offline snapshots vs clearly disclosed demonstration; identify permission-approved dataset route; decide bounded submission scope | User/instructor decision, not a message sent by this audit. Record unresolved real-data requirements honestly. Review which untracked code/fixtures belong in submission; do not publish private data | A/H/J external scope; source-rights decision |
| Nov 23–27 | **Read-only synthetic ontology explorer vertical slice**: in-memory graph, curated query DTO/API and accessible research view | Reuse RDF vocabulary/prepared queries; no real reference reads/DB/model/network; show 12 districts, invented property/amenity links, units and hypothesis tiers; preserve four old endpoints. Detailed scope in section 5 | D3 closes missing app integration; D1/D2 become demonstrable; I |
| Nov 28–Dec 4 | **Review and inventory vertical slice**: reuse existing MAD/risk review items and reviewer_action histories; explicit synthetic workspace persistence; API/UI for statuses/history; expose safe retirement/reappearance examples | Depends on clear fixture/source/run identities. Separate reviewer decisions from technical verification/permission. Append-only decisions, idempotent actions, invalidation and rollback tests; never infer fraud or delete based on fetch failure | G1–G3, F1/F2, C reviewability |
| Dec 5–10 | **Offline weekly workflow execution**: explicit fixture-backed run adapter, durable run/attempt journal, scheduled-slot conformance and safe replay | Reuse WeeklyEngine/next_weekly_run, queue/inventory persistence. Test failed/incomplete capture, retries, duplicate slot, changed coverage, crash/rollback and no retirement from failures. No real worker/source activation; disclose real API integration gap unless separately approved | E1/E2 demonstration, F/G integration; E3 remains blocked |
| Dec 11–17 | **Data quality and ML evaluation freeze**: cohort manifest, duplicates/property groups, currency/floor quality, baseline comparison, independent holdout and uncertainty limitations | Default synthetic track: report generator limitations and controlled edge cases. Approved-offline-data track only after explicit rights/cohort review and separately approved real-data adapter. No arbitrary CSV shortcut or test-set winner selection. Do not train a geographic model from unverified points | A/B/H; fair-price interpretation limits |
| Dec 18–22 | **Unified research demonstration and UI acceptance**: ontology/review/lifecycle visibility, HY/EN/RU, responsive/keyboard/screen-reader checks, request independence and controlled failures | Use browser only in approved local setup; no external maps/fonts in research entry. Check 320/375/768/1024/1440px, 200% zoom, null/floor 0, expired/denied states, cancelled/late requests. No claims that SSR alone proves interaction accessibility | I; functional end-to-end demonstration |
| Dec 23–26 | **Reproducible handoff and evidence pack**: reconcile README/current commands, approved tracked sources/fixtures, clean environment proof, updated test inventory, diagrams and recorded/manual offline demo instructions | Pin versions already supported, retain data/model exclusions, remove stale four-error claims, document research production-build transport limitation. Tests and two-app launch instructions must work without unapproved datasets or model artifacts | J2/J3 |
| Dec 27 | **Freeze and rehearsal**: run final safe checks, review evidence/claim consistency, simulate unavailable services and restore approved demo state | Record actual final counts/versions/commit, verify permitted files only, no personal data; reserve bug-fix buffer instead of new scope. A local recorded demonstration is not production deployment | All demonstrable requirements |
| Dec 28 | **Submission**: deliver reviewed repository/report/demo bundle matching the accepted rubric | Submit only after user approval. Explicitly identify real-data, real weekly API, verified geography and market-validation gaps. No deployment presumed | Final hand-in |

The schedule assumes one developer working on a bounded university demonstration.
If integration work slips, reduce optional polish/production ambitions; do not
sacrifice mandatory ontology/review/lifecycle evidence or disable authorization.

## 3. External-data and geography branches

### A. Work that can proceed immediately after approval

Synthetic ontology API/UI, queue/reviewer history, persistent synthetic lifecycle,
fixture-backed weekly runner and its timing/failure tests, UI accessibility,
reproducible setup, assessment documentation and test packaging. These tasks need
no actual WSE permission, verified Yerevan coordinates or real-market accuracy claim.

### B. Work needing geographic verification

Actual administrative polygons, apartment coordinate provenance, independently
supported metro/university/center point semantics, licenses and current coverage
must be reviewed before real coordinate-based valuation. Current reference audit
integrity does not verify coordinates. Source district text may be normalized but
cannot establish a point's actual district. Spatial joins, Haversine features and
ontology geospatial assertions must retain status/version/hash provenance.

If these inputs remain unavailable by the evaluation freeze, demonstrate invented
geometry and label all real reference points unverified. Explain that the existing
coordinate model uses district/property characteristics; distances are context only.
Do not substitute synthetic polygons or nearest district centers as actual locations.

### C. Work needing explicit real-data authorization

Possible alternatives to live acquisition, subject to separate approval:

- Permission-approved offline exports/snapshots that may lawfully be parsed and used
  for the intended storage/analysis/training/presentation purposes;
- An instructor-provided/approved offline dataset with explicit provenance and use
  conditions, rather than assuming educational intent grants source rights;
- An official/public API **only if** suitable terms and the exact intended uses are
  verified and an operational implementation is separately approved. No such API
  availability or license was verified in this offline audit;
- Clearly labeled synthetic demonstration with explicit instructor acceptance of
  which real-data rubric requirements remain unmet.

No source or license is recommended as currently authorized. Published aggregate
indexes do not substitute for apartment-level distributions or training labels.
An approved alternate source needs its own genuine source contract; existing WSE-
only extraction and synthetic-only analytics are not generic authorized loaders.

Suggested decision gates: request/confirm data route by **Nov 27**; if still blocked
by **Dec 4**, obtain explicit instructor guidance and lock the disclosed fallback
scope. Do not wait until Dec 27 hoping mock authorization becomes real permission.
The user must obtain any approval; this audit sent no external messages.

### D. Work needing independent real-world validation

Even with approved records, assess physical-property identity, temporal freshness,
long-term/monthly semantics, currencies/rate evidence and district/time/size coverage.
Freeze a dataset/version and external grouped temporal/spatial holdout; use a median
baseline and training-only preprocessing/model selection. Report error slices,
sample suppression and unsupported areas. Define uncertainty/abstention criteria
before public prediction. The existing software minima are reporting guards, not
sample-size adequacy evidence.

Predicting asking rent is not proving achieved rent, fairness, predatory conduct or
fraud. No production-level accuracy claim is justified by synthetic metrics or a
small, selectively acquired dataset. Public serving rights and model acceptance
remain separate from collection/training rights.

## 4. Delivery risks and scope cuts

| Risk | Current evidence | Mitigation before deadline |
|---|---|---|
| Many implemented files absent from committed snapshot | `git status` reports extensive untracked core research code/tests/docs | Review/version only permitted source and synthetic fixtures; verify an actual clean handoff. Do not add ignored real datasets/models merely to make a demo start |
| Legacy/research confusion | Distinct app factories/React entries; legacy uses default CSV/pickle and hardcoded URLs | Choose the research demo as the coherent educational walkthrough; explain legacy separately; no silent router/model replacement |
| Ontology not visible to evaluator | Versioned TTL and CLI only; no HTTP/UI | Complete the ontology vertical slice first |
| Reviewer queue/cleanup not user-visible | In-memory lifecycle and read-only risk panel | One integrated synthetic case/run/history view; make state transitions testable and reviewable |
| Weekly requirement described but not executed | Proposed schedule slots, no worker | Demonstrate an explicitly offline, injected-clock fixture workflow; clearly distinguish it from authorized real API automation |
| Real data/geography unavailable | DENY provider; 34 unverified coordinates | Agree a permitted offline dataset or instructor-approved disclosed fallback early; do not invent evidence |
| Portability undocumented | Local tests/build pass; research production transport intentionally disabled | Document explicit development proxy/factory commands; test clean environment; do not claim deployable static build solely because compilation succeeds |
| Browser acceptance missing | Tests are largely controllers/adapters/SSR | Reserve Dec 18–22 actual local manual/automated browser checks; retain fallback checklist if tooling unavailable |
| Time consumed by production hardening | Multiple mock authority layers already exist | Preserve current security invariants; prioritize application-facing assignment evidence, not another mock trust layer or PostgreSQL migration |

SQLite/local synthetic persistence is sufficient for the permitted project scope;
PostgreSQL, cloud deployment, new authentication services, external maps, advanced
models and additional trust infrastructure are not automatic next requirements.
Deployment remains separately gated and may be unnecessary for an agreed local
university demonstration.

## 5. Exactly one next implementation step

**Implement a read-only synthetic RDF/OWL ontology explorer vertical slice.**

### Why this step

It closes the concrete **MISSING D3** requirement and connects already tested D1/D2
capabilities to an evaluator-visible application. It has fewer external dependencies
than real ingestion/ML/geography and establishes a reusable read-only integration
pattern for later review/lifecycle views. It adds assignment value without weakening
any DENY guard or waiting for a real issuer service.

### Proposed bounded scope

- Add one curated research-only ontology summary endpoint, tentatively
  `GET /api/research/synthetic/ontology-summary`, after API/schema review.
- Use a deterministic server-owned **entirely invented in-memory graph**, sharing
  `RW` namespace, required classes, stable district IDs and ontology version.
- Reuse `OntologyQueries` prepared operations with safe binding. Expose fixed curated
  results: district coverage, synthetic apartment-to-district/amenity relationships,
  straight-line distance units/method, preliminary hypothesis tiers and explicit
  synthetic coordinate/provenance status.
- Add one read-only HY/EN/RU research view with entity relationships, textual distance
  facts, uncertainty and hypothesis disclaimers. No actual map, valuation change,
  caller graph upload or arbitrary SPARQL endpoint.
- Keep the current versioned TTL unchanged and all 34 real-reference statuses
  unverified. Do **not** call the default `build_ontology()` in the research request
  path: it reads real reference/audit files. Create an explicitly synthetic graph
  fixture/builder using the existing vocabulary instead.
- Preserve the existing four endpoint behaviors and opt-in research transport. Any
  additional API allowlist entry must be explicit and covered by new bundle tests.

### Likely files (proposal only; none changed by this audit)

- Existing `backend/app/knowledge/rental_ontology.py` and `rental_queries.py` for
  compatible vocabulary/query reuse; a narrowly scoped pure synthetic graph builder
  may be a new module under `knowledge/`.
- New research-only ontology DTO/router; `backend/app/research.py` additive mounting.
- New `frontend/src/components/SyntheticOntologyExplorer.jsx`, controlled client
  adapter, research entry composition, translations and scoped CSS.
- New backend/frontend ontology API/UI tests; update explicit compiled endpoint
  allowlist tests for the approved fifth endpoint; focused implementation guide.

Avoid broad RDF refactors. Any public schema helper needed for a pure synthetic
builder must preserve existing artifact serialization, IDs and queries.

### Acceptance criteria

1. All 12 district IDs and required classes remain compatible. One or more clearly
   invented apartments demonstrate district, metro, university and center links.
2. Every displayed fact comes from the RDF graph/query layer; no duplicate hardcoded
   UI statistics or fabricated fair-price tiers. Missing relationships remain explicit.
3. Validated deterministic JSON includes model-independent ontology/version/synthetic
   provenance, distance units/method and verification limitations. No PII/raw text.
4. Fixed operations only; invalid parameters and injection attempts are rejected
   safely, without raw input/tracebacks or arbitrary graph/SPARQL execution.
5. Endpoint/graph creation performs no network, SQLite, unverified reference-file,
   serialized-model or real-listing access and does not initialize/train ML.
6. UI supports HY default/EN/RU, loading/empty/error states, labels/focus/textual
   alternatives and independent state; language changes do not issue unintended queries.
7. All existing 715 backend and 148 frontend tests continue to pass, plus new tests,
   build/lint and compiled research isolation. Actual browser acceptance is separately
   demonstrated when available; never replaced by an SSR claim.
8. Existing operational provider, pre-fetch guards, permission records, authorized
   observation behavior and four public research contracts remain unchanged.

### Tests to add

Graph/query/DTO compatibility; required class/district coverage; exact RDF-to-response
mapping; deterministic ordering/hash/version; missing links; safe parameters; no
private metadata; no file/DB/network/model I/O; no ML initialization; legacy/four-route
compatibility; client strict validation; localized view/state/error handling; additive
bundle isolation and no external assets. Use synthetic fixtures only.

Completion of this step means **synthetic ontology application integration**, not
real rental knowledge-graph population, geographic verification, inference accuracy
or operational authorization. Stop for approval before implementing it.

## 6. Submission evidence checklist

Before claiming assignment completion, show:

- Reviewed source/data rights or explicitly accepted limitations for real-data tasks;
- Current end-to-end walkthrough for ontology, statistics, price warnings, review
  lifecycle, inventory retirement/reappearance and weekly fixture workflow;
- Versioned schema/dataset/model provenance, actual validation splits/metrics and
  honest uncertainty/fair-price limitations;
- Clear separation of legacy published indexes, synthetic cohorts and any separately
  permitted real dataset, with no silent mixing;
- Test/build results from the submitted source snapshot, clean setup instructions,
  local demonstration commands and actual browser acceptance evidence;
- No secrets, real listing/contact dumps, unapproved model/data artifacts or false
  geographic/authorization claims in the delivered bundle.

Only this audit and roadmap were created. No implementation, source authorization,
external contact, deployment or submission action was performed.
