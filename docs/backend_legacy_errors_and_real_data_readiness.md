# Backend legacy errors and real-data readiness review

## Executive summary

The four errors were reproduced: four uncaught `ValueError`s, zero assertion
failures. A single contract collision caused all four. Their tests describe
listing-level distributions, whereas the current `calculate_price_index` reads
published aggregate indexes. This is a real loss of the earlier calculation
contract, not an environment or test-isolation failure. A small correction restores
that calculation under an explicit name without changing the published reader/API.

The repository contains substantial ingestion, governance, analytics and ontology
implementation. It does **not** establish current WSE permission, operational
revocation infrastructure, a production weekly collector, approved Yerevan
boundaries or real-world model accuracy. Research APIs remain synthetic-only.
Real-data activation is **BLOCKED**. No live collection, migration, project-database
access, real-data training, permission registration or deployment was performed.

Evidence here is inspected source, checked-in documentation, offline reference
audit and synthetic tests. Project databases and private correspondence were not
inspected; current database installation, grants and inventory counts are therefore
**not verified**. Historical counts and correspondence are not authorization.

## Four-error investigation

| Test in `backend/tests/test_price_index.py` | Intended assertion | Reproduced outcome | Cause |
|---|---|---|---|
| `test_valid_statistics` | Three rows; mean/median 300000 AMD; median 4000 AMD/sqm; sample SD 100000 | Error before assertions | Listing columns sent to aggregate reader |
| `test_single_listing` | Null sample SD; reliability false | Same ValueError | Same collision |
| `test_invalid_values` | Exclude zero area/negative rent; retain valid district | Same ValueError | Same collision |
| `test_empty_dataset` | Empty result | Same ValueError on header-only CSV | Same collision |

Each temporary CSV has `district,area_sqm,monthly_rent_amd`. The traceback reaches
`backend/app/services/price_index.py:42`, which requires `district,apartment_type,
rent_amd_month,source,reference_date,data_type`. Its returned
`published_rent_amd` dictionary cannot satisfy distribution assertions even if
columns were renamed. Published aggregates cannot reconstruct listing SD or
sample counts. The checked-in `price_index.py.bak` contains the earlier calculation
and matching schema; this is corroboration of contract drift, not authenticated
release history. Both modules use the same installed Pandas environment. No
external dataset, network, dependency change or database is needed to reproduce.

### Minimal correction

- Created `backend/app/services/listing_statistics.py` with
  `calculate_listing_statistics(data_path)` and the earlier descriptive behavior:
  positive area/rent filtering, grouped mean/median, median rent/sqm, sample SD
  (`ddof=1`), null SD for a singleton, two-decimal reporting, reliability false.
  Added finite-input and finite-ratio rejection. It requires an explicit path;
  there is no default real dataset, endpoint or automatic schema fallback.
- Updated only the import and function call in the four existing tests to name
  this restored contract. **All existing fixtures and assertions remain intact.**
  This pairs the intended behavior with its actual implementation rather than
  weakening tests or coercing published aggregates into listings.
- Added `backend/tests/test_price_index_contracts.py`: published result compatibility,
  refusal of listing-to-published fallback, refusal of published-to-listing input,
  nonfinite exclusion and explicit-path requirement.
- Left `services/price_index.py`, `/api/price-index`, research endpoints, synthetic
  results, authorization policies and dependencies unchanged.

The utility is legacy descriptive computation, not a permission gate. It does not
make any CSV eligible for research. It is deliberately not wired to ingestion,
Phase 2 extraction or any API. Operational analytics must use exact authorized
observations. Published metadata in the unchanged reader is hardcoded to WSE and
2026-11-01; its synthetic compatibility test preserves that behavior without
claiming that its invented rows are WSE evidence. A later provenance review should
assess this hardcoding separately before real publication.

## Verification

Commands executed from repository root:

```sh
# Before the correction: 4 run, 0 passed, 0 assertion failures, 4 errors
backend/venv/bin/python -B -m unittest backend.tests.test_price_index
# After the correction: 9/9 passed
backend/venv/bin/python -B -m unittest backend.tests.test_price_index backend.tests.test_price_index_contracts
# Complete inventory, using the temporary runner described below
backend/venv/bin/python -B /tmp/rentwise_backend_review_tests.py
# Offline checked-in geographic evidence audit, no remote verification
backend/venv/bin/python -B scripts/audit_geographic_references.py
```

Complete backend results: **580/580 passed**, zero assertion failures, zero
errors, zero skips, across 29 modules (90.326 seconds). This preserves all previous
575 tests and adds five contract tests. The four original errors are resolved.
The complete inventory includes **61/61 relevant research API/coordinate tests**
(`test_synthetic_research_api`, `test_coordinate_valuation`) and all legacy/research
statistics tests. These are included in the full run, not an additional separately
executed subset. No backend test was skipped. `git diff --check` also passed. Frontend tests/build/lint are not rerun: no frontend
files changed, and their prior Step 6 results are historical evidence only.

The full runner enumerates every `backend/tests/test_*.py` module explicitly
(namespace-directory discovery is incompatible with this unittest setup). It uses
`initialize_database(explicit_temporary_path)` and patches both
`backend.tests.test_wse_ingestion.DB_PATH` and
`backend.app.db.ingestion_repository.DB_PATH` to that synthetic stand-in before
loading/executing tests. Thus the production-byte dry-run assertion and protection
assertion both run against the same temporary file; neither is skipped or weakened.
Existing regression reference-file reads use the previously approved exception.
Only synthetic fixture databases/CSVs are opened or created. Tests may train their
existing in-memory synthetic models; no real model is trained or loaded.

To reproduce the safe full inventory, create a temporary runner with these contents
(the command above used exactly this approach):

```python
import sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path.cwd()))
from backend.app.db.database import initialize_database
import backend.tests.test_wse_ingestion as tests
import backend.app.db.ingestion_repository as repository
with tempfile.TemporaryDirectory() as directory:
    standin = Path(directory) / 'synthetic_protected.sqlite'
    initialize_database(standin)
    with patch.object(tests, 'DB_PATH', standin), patch.object(repository, 'DB_PATH', standin):
        modules = sorted(Path('backend/tests').glob('test_*.py'))
        suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(
            'backend.tests.' + p.stem) for p in modules)
        result = unittest.TextTestRunner().run(suite)
        sys.exit(not result.wasSuccessful())
```

## WSE ingestion inventory and quality readiness

| Concern | Inspected implementation/evidence | Readiness and gap |
|---|---|---|
| Acquisition | `scripts/ingest_wse.py`, `ingestion/wse_client.py`: manual invocation, live JSON GET or explicit local fixture; bounded retries/timeouts, top-level array validation | Implemented, not executed live here; current upstream reliability/pagination/completeness unverified |
| Parsing | `wse_pipeline.process_properties`, `validation.normalize_record`: rent/apartment/Ереван/active exact filters | Rental scope implemented; these four flags **do not prove long-term duration** or monthly pricing semantics |
| Allowlist | Source ID, canonical district, area, rooms, floor/total floors, lat/lon, AMD rent, collection time, currency evidence | Contact, title, description, address text and images excluded; URL deliberately null because public URL format is unverified; condition remains null |
| Identity | `wse:<integer ID>`, source ID in run provenance; upserts retain first seen, last seen and legacy permission/verification strings | Listing identity is not physical-apartment identity; source ID reuse and cross-source duplicates need evidence |
| Duplicates | All repeated source-ID occurrences quarantined; same structural fields/coordinates rounded to 4 decimals flagged across different IDs within a run | Conservative heuristic only. Phase 5 preparation models explicit property links, but only invented evidence; no operational physical-property registry |
| Numeric quality | Finite Decimal parsing; area 15–350, rooms 1–10, floors 0–total up to 40; rent 30000–3000000 and rent/sqm 500–30000 review bounds | Ground floor 0 preserved; Phase 1 requires all numeric fields including coordinates/floor. Later nullable contracts must not imply ingestion already accepts missing values. Thresholds are policy, not market truth |
| Currency | `exchange_rates.py`, provenance repository: original AMD/USD amount; CBA Rate/Amount, effective date/source, Decimal conversion rounded to 2 decimals; <=7-day backward evidence | USD without usable evidence quarantined. Later cleaning checks compatibility and consumes existing AMD without reconversion; metadata/XML hashes do not authenticate a rate source |
| District/location | Russian/Armenian normalization for all 12 districts; broad Yerevan envelope | Numeric plausibility does not independently verify position, address, district or CRS supplied by upstream |
| Malformed records | Rejected versus quarantined reason codes, sanitized review records, related IDs | Stored only on explicit commit; accepted means structurally accepted, not ownership/authenticity/availability proof |
| Run provenance | Transactional run, policy, sanitized fingerprint, per-listing currency/run provenance; replay older than last_seen rejected | Immutable governance observations require explicit separate capture and technical decision; historical reconstruction fails closed if current listing no longer matches |
| Staleness | last_seen; older replay rejection; synthetic freshness rules and weekly lifecycle | No operational obsolete-listing deletion/retirement. Phase 1 completeness always false, absence cannot establish removal |
| Weekly/review | `weekly_schedule`, `weekly_orchestration`, `inventory_lifecycle`, `review_lifecycle` | Offline synthetic slots, idempotence, two complete distinct-slot absence policy, soft retirement and append-only review transitions exist; no real scheduler, durable queue, authenticated completeness provider or worker |
| Downstream | `datasets/extraction.py`, `rental_cleaning.py`, immutable observations and exact feature memberships | Reusable read-only gates exist, but real authorized/verified cohort quality and representativeness are not established |

**Critical boundary:** the old Phase 1 CLI calls `fetch_properties()` before any
source-permission check; `commit_ingestion` protects production paths and records
transactions but does not evaluate source permission. The newer Phase 5 enforcement
accepts only synthetic sources and is not attached to these live functions. An
explicit `--commit` is not source authorization. Do not run the live CLI or treat
it as a governed operational collector. This gap is documented, not activated or
redesigned here. Legacy default CSV training/prediction are likewise outside the
research authorization perimeter.

## Authorization and operational restrictions

`permission_policy.py` separates `public_api_collection`,
`local_analytical_storage`, `statistical_analysis`, `ml_training`, and
`educational_presentation`. Current policy is noncommercial education only,
excludes personal data, requires attribution, and forbids raw-listing publication,
redistribution and commercial use. Allowed-purpose vocabulary is a policy contract,
**not evidence that WSE granted any of it**.

`permission_repository`, `observation_repository`, `feature_authorization_repository`
and `datasets/extraction.py` implement explicit previews/actions, append-only
records, current grant/event evaluation, completed run consistency, exact material
hashes, verification IDs and authorization membership. Missing, overlapping,
expired, withdrawn or superseded grants fail closed. Extraction reevaluates inside
a read-only snapshot; authorized SPARQL executes through the bridge with fresh
eligibility, not arbitrary cached graphs or legacy status strings.

| Right/evidence | Current finding | Required before operational use |
|---|---|---|
| Collection | No authenticated current grant established by this review | Reviewed private evidence, source/scope and collection limits, registered decision, pre-fetch gate |
| Storage/reuse | No current grant/retention entitlement established | Separate explicit storage coverage, location/security/retention/deletion requirements |
| Analysis and derived publication | Analysis/presentation gates exist; no current entitlement verified | Explicit permitted derived outputs, attribution, audience, disclosure/aggregation limits and observation dates |
| ML training | Supported purpose; synthetic training only verified | Explicit ML right for exact cohort plus source/observation decisions; collection permission is insufficient |
| Public prediction serving | Phase 5 synthetic manifest purpose only; absent from original operational USES | Separately approved operational policy/contract and evidence; educational presentation is not a serving grant |
| Public listing display | Original policy explicitly forbids raw-listing publication/redistribution | Do not display actual listings under current policy; any different use needs separate explicit review |
| Automation/frequency | Technical retry and weekly demo configuration exist | Written allowed frequency/API limits and operational approval; Tuesday demo is not consent |
| Retention/deletion | No verified source-specific obligations or operational purge workflow | Document duties across records, snapshots, exports, backups and models; reconcile necessary audit metadata with deletion obligations |

No private evidence was read. Historical correspondence, demo grant IDs, hashes,
reviewer tokens and synthetic approvals are insufficient. Schema migration code
exists; current project-database migration/permission status was not checked. Last
reported unmigrated/unauthorized staging status must not be silently upgraded.

Withdrawal/revocation: stop affected work before the next operation; recheck
current trusted authority on cache reuse and before publication. A revoked
observation blocks its dependent cohort/model, not merely a row at display time.
Preserve adverse events and append audit decisions; do not overwrite history or
reuse older manifests dropping revocations. The synthetic dependency engine tests
these semantics, but a live trusted provider, trusted clock, persistent invalidation
and downstream artifact/model withdrawal are missing. Retraining/unlearning,
deletion and public-result handling require an explicit operational policy;
hashes and point-in-time receipts cannot retract already delivered results.

## Geographic readiness

The offline reference auditor was executed against checked-in files: integrity
**passed**, 34 active points (10 metro, 23 university representatives, 1 center),
12 confirmed identities, 22 unconfirmed identities, **34 unverified coordinates,
0 independently verified coordinates**. Its evidence inspection date remains
2026-11-13; this run did not refresh external evidence. Reference SHA-256:
`0f025ef29827134b4ad82ca767a51ab5fd76e5ee72ddb7ea8b4e1b46cac0cff9`.

District names normalize, but there is no approved actual administrative-boundary
bundle in the inspected operational contracts. The Phase 5 rational polygon engine
and evidence/approval workflow use invented polygons and synthetic assertions.
They must never be substituted for Yerevan geometry or relabeled as real approval.
Apartment coordinates have source/run capture provenance, not independent positional
verification or usable official district-boundary proof. The source plausibility
box cannot authenticate axis order when both values are numerically plausible.

Reusable components: strict named EPSG:4326 contract, finite/range checks, point
hashes, holes/multipolygons, unassigned shared boundaries/overlaps, coverage reason
codes, deterministic nearest-reference ties, Haversine R=6371.0km with 3-decimal km
reporting, reference fingerprints and RDF bridge provenance. Haversine measures
straight-line spherical separation, never travel distance/time. Source/license
rights, independently supported exact representative semantics, approved boundary
versions/topology, coordinate accuracy and coverage must be established first.

The ontology includes 12 stable districts, amenity and proximity classes,
observation/run/authorization/currency provenance, and unverified reference status.
Parameterized SPARQL/authorized queries preserve observation-scoped distances.
Neither ontology membership nor technical verification upgrades coordinate truth.
Legacy `location_analyzer.py` constants/accessibility labels and file-backed amenity
services lack this operational evidence gate and are not validated price features.
Coordinate-demo geography remains context only, not model predictors.

## ML readiness

| Element | Reusable evidence | Missing for real data |
|---|---|---|
| Features/target | Research schema: district, area, nullable rooms/floor/total floors; target monthly AMD rent | Authorized real-cohort adapter, documented long-term/monthly target semantics and label quality; asking rent is not achieved rent/fair value |
| Cleaning | Existing quality/currency checks, exact membership and deterministic cohort identity | Verified physical-property groups, source-ID reuse handling, real missingness/extremes review, freshness and sample bias assessment |
| Splitting | GroupShuffleSplit holdout; training-only GroupKFold; pipelines fitted inside folds | Forward temporal and spatially blocked external validation; group identity is invented in fixtures; random groups alone do not stop spatial leakage |
| Models | Median baseline, linear regression, fixed-seed random forest | Real training permitted only after evidence gates; retain untouched external test set and predeclared acceptance criteria |
| Leakage | Feature allowlist excludes target-derived indexes/risk labels/identifiers; no second FX conversion | Audit real joins/near duplicates, building proximity, repeated source IDs across dates and future information |
| Size/reporting | >=6 synthetic groups to train; district metrics suppressed below 5 rows/3 groups; index minimum 3; MAD minimum 5 peers | These are software guards, not adequate real sample-size evidence. Assess coverage by district, price/area/room/time strata, drift and uncertainty |
| Provenance/artifacts | Model/schema/generator versions, canonical dataset hash, seed, split IDs, hyperparameters/library versions, in-memory research model | Governed real artifact registry, cohort/dependency lineage, access/integrity checks, revocation/expiry invalidation, rollback and retention |
| API | Isolated research factory, strict schemas/sanitized errors/cached synthetic model, uncertainty unavailable | Authenticated real-serving boundary, calibrated uncertainty or insufficient-data abstention; real rights and model acceptance required |
| Monitoring | Explicit synthetic caveats; no operational accuracy claim | Drift/missingness/sample thresholds, retraining approval, incident ownership and current authority checks |

Important legacy exception: `ml/training/train_model.py` reads a default CSV and
trains/writes a pickle at import time, includes condition, uses random row splitting
and chooses its winner by the same test MAE. It has no governance gate, grouped/
temporal evaluation, median baseline or independent selection holdout. Its >=8-row
check proves no representativeness. `ml/predict.py` loads that artifact at import;
legacy `/api/predict` uses cached joblib loading without cohort/source freshness
checks. Those files were inspected **as text only**, never imported or executed.
They must not be the operational real-data path. The research contract avoids
these paths; its strong synthetic scores establish no real-world accuracy.

## Assignment coverage matrix

“Partial” means reusable implementation exists but the real-data assignment
outcome remains unverified or blocked. Test passes establish behavior on fixtures.

| Requirement | Components and current evidence | Status | Missing dependency / next action |
|---|---|---|---|
| Real rental parsing | WSE client, parser, validation, provenance; synthetic ingestion regression tests; historical live observations only documented | Partial; live use blocked | Current rights, pre-fetch gate, refreshed source schema/completeness and long-term/monthly evidence |
| District price indexes | Published reader retained; Phase 4 statistics, medians/means/sample SD/index; synthetic API/frontend | Implemented synthetic; real blocked | Authorized deduplicated representative snapshot; audit published metadata/rights separately |
| Predatory-pricing review | District leave-one-out MAD and low-price explanations | Partial | Unusually low asking price is a review signal, not validated predation; external policy/validation required |
| Possible fraud traits | Versioned quality/statistical/missing/stale signals with evidence; no verdict or fraud probability | Implemented synthetic | Real quality and false-positive review; no invented owner/payment/photo evidence |
| Municipal RDF/OWL | Versioned ontology, synthetic examples, exact authorized in-memory bridge, prepared queries | Implemented framework | Approved real cohort and accurate geography; no ownership/availability inference |
| Metro/university/center | Haversine/reference audit/RDF relationships and invented coordinate demo | Partial; real accuracy blocked | 34 unverified coordinates, approved boundary and apartment position provenance |
| Weekly ingestion | Schedule contracts/offline WeeklyEngine tests | Synthetic only | Prospective collection authorization, durable scheduler/worker, authenticated current authority, API limits and completeness |
| Obsolete cleanup | Synthetic soft retirement/reappearance/absence policy | Synthetic only | Real completeness/removal evidence, approved retention, durable transitions; never delete on failed captures |
| Outlier review queue | MAD/risk reports, synthetic append-only reviewer lifecycle | Synthetic only | Persistent operational queue, reviewer access/ownership and adjudication policy |
| ML rental valuation | Grouped research pipeline and isolated four-route API | Synthetic only; real blocked | Rights, real grouping/cohort, independent spatial/temporal evaluation, uncertainty and model approvals |
| Frontend integration | Four isolated research panels; HY/EN/RU; prior 148 tests | Implemented synthetic | Step 6 actual viewport/keyboard/screen-reader review pending; no real map or approved real results |
| Deployment | Separate research factory; legacy app preserved | Not ready | No deployment performed; real authorization/data/model gates, security/monitoring/rollback and acceptance review required |

## Prioritized dependency-aware roadmap

1. **Immediately, synthetic-only:** implement a prospective acquisition authorization
   contract/test harness. Bind source, operation, scope, planned run, evaluation
   time and current authority before any collector callback; no completed-run
   fiction for a future capture. Test missing/ambiguous/expired/withdrawn scope,
   stale authority, frequency limits, retries, zero collector calls on denial and
   separation of collection/storage/training/serving. Do not wire it to WSE yet.
   Completion: deterministic fail-closed preview, zero network/database I/O,
   explicit synthetic-only flags and reviewed compatibility with later run evidence.
2. **Authorization/evidence prerequisite:** privately review source-granted collection,
   retention, analysis, ML, publication and serving rights plus rate/automation
   limits. Register only after explicit approval, without exposing correspondence.
   Completion: authenticated evidence interpretation, purpose/observation coverage,
   withdrawal ownership and approved retention policy; no rights inferred across uses.
3. **Geographic verification, parallel track:** acquire authorized authoritative
   boundaries and independently supported reference/coordinate evidence with version,
   CRS/axis order, semantics, licensing, coverage, dates and reviewer separation.
   Test topology, ambiguity, reference hashes, withdrawal and point provenance.
   Completion: approved exact datasets; otherwise coordinate valuation stays blocked.
4. **Governed operational adapters, after 1–2:** design trusted source/current-event
   provider and controlled acquisition into a separately approved isolated environment.
   Add audited long-term/monthly evidence, run completeness, technical decisions and
   purpose-specific exact membership; use no legacy raw CSV training shortcuts.
   Test rollback, permission changes during execution, privacy and current-state
   invalidation before persistence/publication. Completion: separately reviewed
   end-to-end evidence chain; no production activation implied by this review.
5. **Quality/cohort readiness:** independently review physical-property linkage,
   repeated observations, freshness, FX evidence and district/time coverage. Publish
   only allowed aggregate readiness reports. Test ambiguous identity withholding,
   source ID reuse and cross-run isolation. Completion: immutable approved cohort,
   documented exclusions/bias and defensible sample plan rather than arbitrary counts.
6. **Real model research, after explicit ML authorization:** predeclare grouped
   temporal/spatial holdouts, baseline comparison and district-level acceptance
   criteria; train only through governed cohort ingress. Add uncertainty/abstention,
   error slices and external checks. Completion: independent real-world evaluation
   and model/dependency approval; synthetic metrics cannot satisfy this criterion.
7. **Integration/deployment, last:** implement separately approved serving entitlement,
   current revocation/model checks, safe response contracts, monitored artifact
   registry, controlled UI/map and accessibility verification, then staged acceptance
   and rollback. Coordinate endpoints additionally depend on Step 3 geography.
   Completion: rights, real data, geography, model, security and operations approvals.

**Single safest next implementation step:** Step 1's offline synthetic prospective
acquisition authorization contract and denial-before-callback tests. It closes a
clear design gap without touching live ingestion, granting permission, migrating
any database or claiming real-data readiness. Stop for approval before that work.
