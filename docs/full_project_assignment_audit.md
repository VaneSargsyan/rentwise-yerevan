# RentWise Yerevan — Assignment 18 full project audit

Audit date: **20 November 2026**, Asia/Yerevan. Submission deadline supplied by the
user: **28 December 2026**. Audit-only; roadmap: [assignment_completion_roadmap.md](assignment_completion_roadmap.md).

## Executive assessment

The repository is a substantial, well-tested **synthetic research demonstration**
and a partially integrated legacy application. It is **not yet a verified real-data
rental market estimator or a complete assignment submission**.

Strongest evidence: 715 passing backend tests, 148 passing frontend tests, successful
local production compilation, a verified 1,035-triple versioned ontology, deterministic
analytics and strict synthetic research API isolation. Acquisition defaults to DENY.

The largest assignment gaps are application integration, not another missing mock
authorization layer: ontology queries are CLI/module-only; review queues, retirement
and weekly orchestration have no operational end-to-end user workflow; approved
real observations and real-market validation are unavailable. Phase 4 analytics
explicitly reject real observations, so an approved Phase 2 dataset cannot simply
be passed through the demonstration pipeline.

Three kinds of evidence must stay separate:

- **Implemented and verified software:** structural RDF, deterministic test behavior,
  local compile/test results and current denial boundaries.
- **Synthetic demonstrations:** statistics, MAD/risk, grouped ML, invented geometry,
  authority/time/checkpoint models and weekly lifecycle simulation.
- **Real-data outcomes:** permission, current ingestion reliability, property identity,
  geographic accuracy, market representativeness and model accuracy are **NOT VERIFIED**.
  All 34 active geographic coordinates remain unverified.

No real acquisition, external request, permission grant, project-database access,
real-model training, model artifact load, scheduler activation or deployment occurred.
Only the two requested new Markdown files were created. Existing source/tests/data/
models/dependencies/documentation were left unchanged.

## 1. Audit method and verification

Inspected backend/app APIs, services, analytics, ingestion, governance, datasets,
knowledge graph and repositories; React entries/components/client/adapters/controllers/
translations/styles; tests, scripts, automation, ML source, data-file metadata,
reference/ontology artifacts, dependency/configuration files and prior documentation.
No private listing rows, correspondence, credentials, SQLite contents or pickle
contents were inspected. CSV/database/model presence and file size are metadata,
not proof of quality, permission or usable record count.

### Checks executed

| Check | Result and limitation |
|---|---|
| Complete backend inventory | **715 passed, 0 failures, 0 errors, 0 skips**, 33 modules, 91.845s |
| Complete frontend tests | **148 passed, 0 failed, 0 skipped/cancelled**; Node/controller/adapter/server-rendering tests, not browser interactions |
| Production frontend build | **Passed**, 83 modules; both entries; output only under `/tmp/rentwise-assignment-build.HXoebl` |
| Frontend lint | Exit 0, **10 existing warnings** in `ApartmentMap.jsx` and `PriceIndex.jsx`; no fix command used |
| Ontology artifact verifier | **Passed**, v0.1.0, 1,035 triples, deterministic artifact match |
| Reference integrity auditor | **Passed**; 10 metro + 23 university representatives + 1 center; 12 confirmed identities, 22 unconfirmed; **34 unverified coordinates** |
| `git diff --check` | Passed; baseline already contained unrelated modified/untracked work |
| Browser/viewport/screen-reader checks | **NOT VERIFIED in this audit**; no browser/server launched, no external tiles/fonts requested |
| Fresh dependency installation, CI, deployed app, real-world accuracy | **NOT VERIFIED**; no packages installed, external scans, deployment or new real training |

Exact commands executed from repository root:

```sh
backend/venv/bin/python -B /tmp/rentwise_operational_tests.py
npm --prefix frontend test
npm --prefix frontend run lint
audit_build_dir=$(mktemp -d /tmp/rentwise-assignment-build.XXXXXX)
npm --prefix frontend run build -- --outDir "$audit_build_dir"
backend/venv/bin/python -B scripts/verify_rental_ontology.py
backend/venv/bin/python -B scripts/audit_geographic_references.py
git diff --check
```

The existing temporary runner enumerates all `backend/tests/test_*.py`, with both
`backend.tests.test_wse_ingestion.DB_PATH` and
`backend.app.db.ingestion_repository.DB_PATH` redirected to one initialized temporary
synthetic SQLite stand-in. No test is skipped, and the production-byte/protected-path
assertions run against that stand-in. Existing reference-file reads were previously
approved. Tests fit their existing ephemeral **synthetic** model fixtures; no new
real-data training or serialized artifact loading/writing was performed.

Reproducible runner body, to place only in a temporary file if needed:

```python
import sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path.cwd()))
from backend.app.db.database import initialize_database
import backend.tests.test_wse_ingestion as tests
import backend.app.db.ingestion_repository as repository
with tempfile.TemporaryDirectory() as directory:
    standin = Path(directory) / 'synthetic-protected.sqlite'
    initialize_database(standin)
    with patch.object(tests, 'DB_PATH', standin), patch.object(repository, 'DB_PATH', standin):
        modules = sorted(Path('backend/tests').glob('test_*.py'))
        suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(
            'backend.tests.' + p.stem) for p in modules)
        result = unittest.TextTestRunner().run(suite)
        sys.exit(not result.wasSuccessful())
```

Observed environment: backend Python **3.9.6**, Node **20.20.0**, Vite **8.3.6**.
Installed Vite declares Node `^20.19.0 || >=22.12.0`. Backend requirements are pinned;
frontend package-lock exists. These facts establish local compatibility, not clean
machine setup or vulnerability-free dependencies.

## 2. Architecture and actual reachability

### Legacy application

`backend/app/main.py` mounts the prediction, unfair-price, published-index, location
and amenities routers. `frontend/src/main.jsx` mounts `App.jsx` with `PriceIndex`
and `ApartmentMap`. The UI calls hardcoded `http://127.0.0.1:8000` endpoints and
loads OpenStreetMap tiles; `App.css` imports Google Fonts. This is distinct from
the isolated research environment and was not opened during the offline audit.

Legacy routes:

- `POST /api/predict`: `api/prediction.predict_price`, cached `joblib.load` of
  `ml/models/rent_price_model.pkl`; district/area/rooms/floors/**condition**.
- `POST /api/analyze-price`: `api/unfair_price.analyze_price`, model comparison using
  `services/unfair_price.analyze_rental_price`; default arbitrary +/-20% threshold,
  explicit experimental/non-reliable flags. It is not the Phase 4 MAD detector.
- `GET /api/price-index`, `/api/yerevanestate-price-index`: published local CSV readers,
  not observation-derived market distributions.
- `POST /api/location/analyze`: hardcoded metro/center, Haversine and heuristic score.
- `POST /api/amenities/{schools,kindergartens,pharmacies,universities}`: local JSON
  services. Route presence does not verify file rights, positions or current coverage.
- Root, `/health`, `/api/project`: project/status metadata.

Local model/CSV/amenity files exist, but none was loaded through these routes in
this audit. Their actual live local responses and model provenance are **NOT VERIFIED**.

### Synthetic research application

`backend/app/research.create_research_app` mounts **only four** research endpoints:

| Route | Backend | Frontend |
|---|---|---|
| POST `/api/research/synthetic/estimate` | `api/synthetic_research.estimate`, cached `ResearchModelProvider` | `SyntheticResearch.jsx`, estimateController |
| GET `/api/research/synthetic/district-statistics` | `district_statistics`, `summarize_rentals` | `SyntheticDistrictStatistics.jsx`, statisticsController |
| GET `/api/research/synthetic/risk-indicators` | `risk_indicators`, `evaluate_risk` | `SyntheticRiskIndicators.jsx`, riskController |
| POST `/api/research/synthetic/coordinate-valuation` | `coordinate_research.coordinate_valuation`, CoordinateResearchProvider | `SyntheticCoordinateValuation.jsx`, coordinateController |

`frontend/src/research-main.jsx` and `/research-demo/` are a separate Vite entry.
`api/researchClient.js` uses fixed relative routes, strict adapters, no credentials,
no-store and refused redirects. Controllers own cancellation/generation state.
Compiled-bundle tests verify isolation from legacy API/map/font code.

The statistics, risk and coordinate fixtures are different cohorts. The coordinate
model uses district/area/rooms/floors; geographic distances are **context only**.
The ontology and weekly review/lifecycle code are not exposed by these endpoints.

The proxy is opt-in HTTP loopback for development. `researchProxy.js` explicitly
disables transport for production builds. Therefore a successful production build
is **not** a functioning deployed research API integration.

## 3. Assignment compliance matrix

Counting method: exactly **30 equally counted audit subrequirements**, three per
assignment group A–J below. Each receives one status. COMPLETE means the explicitly
bounded software scope is implemented and tested; it never upgrades synthetic work
to real-market fulfillment. These counts are **not a weighted completion percentage**.

Paths below are relative to the repository; `test_X` denotes
`backend/tests/test_X.py` unless a frontend test path is specified.

| ID / Requirement | Status | Evidence and verified behavior | Missing work / recommended action | Priority |
|---|---|---|---|---|
| A1 Real listing parsing/normalization | PARTIAL | `ingestion/wse_pipeline.process_properties`, `validation.normalize_record`, `exchange_rates.parse_cba_xml`; `test_wse_ingestion`: local payload filtering, districts, FX, quality rules pass | Live WSE/CBA fetch intentionally removed/denied; current upstream contract and long-term/monthly evidence NOT VERIFIED. Use only separately approved source route | P0 |
| A2 Provenance, malformed/duplicate handling | PARTIAL | `db/ingestion_repository.commit_ingestion`, `observation_repository.material_hash`, `datasets/preparation`; ingestion/preparation/observation tests verify fixture transactions, quarantine, hashes and duplicates | No independently established physical-property grouping or operational raw-to-authorized-cohort chain; do not equate listing ID with apartment | P0 |
| A3 Source rights and governed external acquisition | BLOCKED | `operational_authorization.evaluate_operational_authorization`, `require_operational_acquisition`; operational/acquisition/evidence/authority tests confirm DENY before clients | Real issuer, collection/storage/training/display rights, trusted time/current revocation and approved operational adapter unavailable | P0 |
| B1 District comparative observation statistics | DEMO ONLY | `analytics/rental_statistics.summarize_rentals`; `test_rental_statistics`; research statistics API: 12 districts, means/medians/sample SD/index | No approved real-snapshot analytics adapter or real sample sufficiency; keep fixture labels, implement separately governed real support only after approval | P0 |
| B2 Published neighborhood baselines | PARTIAL | `services/price_index.calculate_price_index`, `yerevanestate_index.get_yerevanestate_index`; PriceIndex.jsx; price-index contract tests preserve aggregate format | Current datasets/rights/date fidelity NOT VERIFIED; aggregates lack listing distributions and cannot validate fair rent | P0 |
| B3 Explicit insufficient-data/empty/provenance responses | COMPLETE | Research schemas, statistics/risk adapters and controller tests; small/empty groups return reasons/nulls, not fabricated zero indexes | COMPLETE only for tested synthetic response behavior; maintain these semantics in future permitted datasets | P1 |
| C1 Robust price anomaly calculation | DEMO ONLY | `rental_outliers.detect_outliers`; `test_rental_outliers`: same-district leave-one-out MAD, zero MAD/small samples explicit | Not validated against real-market peers; no implicit citywide fallback or fraud inference | P0 |
| C2 Explainable warning indicators | DEMO ONLY | `rental_risk.evaluate_risk`, RiskRules; `test_rental_risk`; API/UI provide evidence and review outcomes | No actual owner/payment/photo signals; only available structured synthetic quality/price/staleness evidence | P0 |
| C3 Predatory/fraud-related interpretation validity | PARTIAL | `unfair_price.analyze_rental_price`, risk semantics and tests explicitly disclaim fraud probability/verdict and fair-price truth | No independently validated predation/fraud labeling or false-positive study. Present only possible warning signs and review limitations | P0 |
| D1 RDF/OWL schema, baseline tiers and versioned artifact | COMPLETE | `knowledge/rental_ontology.build_ontology`, `data/ontology/yerevan_rentals_v0_1_0.ttl`; ontology tests + verifier: 1,035 triples, 12 districts, classes/domains/ranges/hypothesis tiers | COMPLETE for schema/artifact structure; no market-calibrated tiers or full OWL reasoner proof claimed | P0 |
| D2 Safe queries and observation-to-RDF bridge | PARTIAL | `rental_queries.OntologyQueries`, `authorized_ontology.build_authorized_ontology`, `authorized_queries.query_authorized_ontology`; query/bridge/freshness tests | Nine operations and exact observation joins work in modules/CLI/temp fixtures; real population blocked, no persistent knowledge service or formal reasoning | P0 |
| D3 Ontology API/frontend integration | MISSING | Neither app mounts an ontology router; four research panels never call SPARQL/RDF functions | Add a read-only synthetic ontology explorer vertical slice using fixed queries and an in-memory synthetic graph; preserve isolation | P0 |
| E1 Weekly scheduling policy/idempotent orchestration | DEMO ONLY | `weekly_schedule.next_weekly_run`, `WeeklyEngine.run`; `test_weekly_orchestration`: timezone slots, retries/replay, run/dependency metadata | Calculation/simulation only; no real scheduled job activated. Demonstrate authorized offline fixture scheduling honestly | P0 |
| E2 Actual scheduled worker/durable job runner | MISSING | No cron/CI scheduler/worker definition found; schedule module states no worker | Add separately approved offline fixture runner/adapter tests; do not equate proposed Tuesday slot with live automation | P0 |
| E3 Authorized weekly source/API connection | BLOCKED | WSE/CBA/Overpass entry points deny; authority/time/checkpoint models are mock-only | Cannot activate real polling without permission, rate/completeness policy and trusted operational dependencies | P0 |
| F1 Safe obsolete-inventory policy | DEMO ONLY | `inventory_lifecycle.stage_inventory`, WeeklyEngine; weekly tests distinguish incomplete runs, repeated slots, removal, reappearance | Two-complete-slot soft retirement is a demonstration policy, not actual availability proof | P0 |
| F2 Durable retirement/archival integration | MISSING | Phase 1 `commit_ingestion` does not retire missing listings; inventory transitions are in-memory | Connect lifecycle state to an explicitly approved persistent synthetic workspace first, with rollback and audit tests | P0 |
| F3 Trustworthy inventory completeness/removal evidence | BLOCKED | Ingestion reports completeness false; synthetic SourceSnapshot carries invented coverage/removal evidence | Real source completeness, pagination/removal semantics and retention duties NOT VERIFIED; never delete on fetch failure | P0 |
| G1 Review item/status/audit lifecycle | DEMO ONLY | `review_lifecycle.make_item`, `merge_reviews`, `reviewer_action`, invalidation; weekly tests verify immutable histories | No operational reviewer service. Legacy CSV review scripts are a separate local workflow | P0 |
| G2 Persistent queue and reviewer API | MISSING | No queue routes in either FastAPI app; simulation data remains process-local | Add synthetic-only persistence/reviewer boundaries and append-only decisions; reviews must never grant permission | P0 |
| G3 Frontend review workflow | MISSING | Risk panel is read-only fixture selection; no acknowledge/resolve/reopen controls | Build accessible queue/status/history interface after reviewer API, not fraud verdict buttons | P1 |
| H1 Preprocessing, model comparison and metrics | DEMO ONLY | `rental_ml.train_research`, `_splits`, `_train`, `predict_rent`; `test_rental_ml`: grouped holdout/CV, fold preprocessing, median/linear/RF, MAE/RMSE/R² | Scores reflect an invented generator, not market performance. Legacy trainer is a different, weaker path | P0 |
| H2 Approved representative real cohort and independent validation | BLOCKED | `datasets/extraction` gates exist, but analytics/ML accept only synthetic source contracts; no approved cohort/artifact chain established | Rights, property grouping, bias/freshness audit, spatial/temporal evaluation and acceptance criteria required before real training | P0 |
| H3 Coordinate valuation, uncertainty and model provenance | PARTIAL | Coordinate demo resolves invented points to district categories; schema/model/seed/hashes and uncertainty-unavailable flags tested | Distances are not predictors; real boundaries/coordinates, calibrated uncertainty, validated geographic model and governed artifact registry absent | P0 |
| I1 Functional multilingual forms/legacy app | PARTIAL | App.jsx and SyntheticResearch.jsx provide HY default/EN/RU forms; source and frontend tests verified | Legacy local-data/model availability and whole-browser end-to-end behavior NOT VERIFIED; entries are separate | P1 |
| I2 Four research panels/API integration | DEMO ONLY | Research factory, strict clients/adapters/controllers and 61 backend API/coordinate tests + frontend tests | Cohorts remain synthetic; no ontology/queue panels and no real data integration. No cross-cohort market claims | P1 |
| I3 Responsive/accessibility and live UI acceptance | PARTIAL | Scoped CSS, labels/skip link/error associations/focus logic, translation parity and source/SSR checks | Actual 320/375/768/1024/1440px, keyboard/screen-reader and mounted language-switch checks NOT VERIFIED here | P1 |
| J1 Local automated checks and artifact validation | COMPLETE | 715 backend + 148 frontend tests, lint/build, RDF/reference verifiers passed in installed environment | COMPLETE for executed local checks only; not security certification, browser QA or production readiness | P1 |
| J2 Reproducible setup and repository handoff | PARTIAL | Pinned backend requirements, frontend lockfile, detailed phase docs; local Python/Node versions observed | Much implementation is untracked, README has stale claims, no CI found, clean checkout/install NOT VERIFIED; review/version allowed source/fixtures | P0 |
| J3 Submission/release package and deployment acceptance | MISSING | No reviewed release/hand-in bundle or deployment workflow found; production research transport disabled | Prepare accurate README, offline demo, coverage matrix/results, clean environment proof and final hand-in; no deployment without approval | P1 |

**Totals: COMPLETE 3; PARTIAL 9; DEMO ONLY 8; MISSING 6; BLOCKED 4 = 30.**
No real collection, real statistical market index, real fraud detection or validated
real-market prediction requirement is counted COMPLETE.

## 4. Critical backend and integration findings

### P0 — Real-data contracts do not form an end-to-end analytics path

`datasets/extraction.extract_dataset` yields exact authorized WSE observations;
`rental_statistics._select` requires `source == 'synthetic'`,
`is_synthetic is True`, and `listing_id == 'synthetic:' + source_id`.
`preparation_contracts.Candidate` and public `train_research` are synthetic-only.
Thus Phase 2 authorization is **not** a ready-made adapter into Phase 4 real analytics.
Never relabel real records synthetic or weaken these checks to obtain output.
A separately approved real-data adapter/contract and tests would be needed.

### P0 — Ontology, queue, inventory and automation are not application features yet

The ontology is integrated with authorized extraction at module/CLI level, not with
app APIs or frontend panels. WeeklyEngine composes preparation/statistics/outlier/
risk/review/retirement in memory, but has no durable user-facing workflow or job
worker. `automation/review_listings.py` reads/prints a legacy CSV; it is not the
new review queue or an authorization-backed reviewer endpoint.

### P0 — Legacy training/cleaning bypasses newer contracts

`services/data_cleaner.clean_data` uses a default CSV, drops duplicates by source/id
keeping one, requires condition/source_url and filters **floor >= 1**. It loses valid
ground-floor observations and is incompatible with newer nullable condition/URL
contracts. `datasets/rental_cleaning.clean_records` correctly preserves floor 0,
uses numeric/FX/material checks and rejects identity collisions.

`ml/training/train_model.py` runs at import, creates a model directory, reads a
fixed CSV, fits models and writes joblib. It uses random **row** splitting and
selects the winner using that same test MAE; this is not independent evaluation.
There is no exact membership, property-group split, current permission check or
artifact provenance registry. `ml/predict.py` loads the artifact at import.
These files were inspected only as text, never executed/imported.

Legacy `/api/predict` also lacks the research schema's strict extra-field/district/
nonfinite controls and explicit source/model provenance. It calls the legacy model,
not the validated synthetic research provider. Do not promote it to real inference
because the experimental flag is present or a local pickle exists.

### P0/P1 — Legacy published indexes are not listing distributions

The WSE reader requires source/reference columns but emits hardcoded WSE attribution
and 2026-11-01 metadata. The route hardcodes the same date, and missing files return
an empty list before the route's missing-file exception can fire. These are source
inspection findings, not current real-data response verification. CSV duplicates
for a district/type overwrite within iteration rather than express uncertainty.
Published rents lack area/observation counts, so they cannot reconstruct listing SD,
median per-sqm distributions or physical-property uniqueness.

The four earlier legacy errors are resolved: `services/listing_statistics.py` restores
separate listing distributions; existing assertions and new published/listing
contract tests pass. README still mentions those errors as current; documentation
and test evidence have drifted. No fix is applied in this audit.

### P0 — Delivery risks differ from implementation quality

`git status` shows much of analytics, governance, RDF, research API/frontend, tests,
scripts and docs as **untracked**. Existence in this working tree does not establish
availability in a submitted commit. Requirements/lockfile exist, but a fresh private
repository clone was not made and may not contain this implementation.

`.gitignore` deliberately excludes real CSVs, SQLite, models and location datasets
pending rights review. That is not a bug to bypass; a reproducible demonstration
must ship approved synthetic fixtures and avoid requiring these local files.
`ApartmentMap` uses an optional glob/fallback for amenity translations, so the audit
does **not** claim a missing translation file necessarily breaks compilation.
No CI/deployment workflow definition was found. Local compile success does not
prove reproducibility or operational deployment readiness.

## 5. RDF/OWL audit in detail

- Artifact: `data/ontology/yerevan_rentals_v0_1_0.ttl`; namespace
  `urn:rentwise:yerevan:ontology:`, resource namespace
  `urn:rentwise:yerevan:resource:`, ontology version **0.1.0**.
- Vocabulary uses RDF/RDFS/OWL/XSD. Classes include RentalListing, Apartment,
  AdministrativeDistrict, MetroStation, University, CityCenter, GeographicLocation,
  ValueTier, ProximityObservation and provenance/evidence/snapshot classes.
- Properties include describesApartment, locatedInDistrict, hasLocation,
  nearestMetro/nearestUniversity/nearbyAmenity, calculated proximity, straight-line
  kilometers, coordinate/identity status and reference/evidence provenance.
- All 12 districts use stable IDs. Value tiers are explicit uncalibrated hypotheses;
  UnassessedLocationTier is not a price band. No market-derived thresholds invented.
- Schema plus public reference individuals plus synthetic rental examples is **not**
  a populated real rental knowledge graph.
- Nine prepared/bound query operations: districts, apartments, metro, universities,
  distances, tiers, tier-definitions, coordinates, evidence. No arbitrary SPARQL
  string API; authorized facade scopes exact observation/run/verification/hash and
  rebuilds eligibility at execution. It does not accept arbitrary caller graphs.
- `authorized_ontology.build_authorized_ontology` maps Phase 2 features and currency/
  run/authorization provenance in memory. Distances are observation-scoped; tests
  cover cross-run isolation, changed permissions, privacy, missing coordinates and
  floor/currency evidence. The versioned Turtle remains synthetic-example-only.
- Structural/domain/range/serialization/query tests pass. **Full OWL logical
  consistency/reasoner validation is NOT VERIFIED**; no reasoner or SHACL validation
  layer was found. Do not conflate serialization with all semantic constraints.
- Neither API factory mounts RDF/SPARQL routes. No React component exposes ontology
  entities/results. Coordinate demo constants reuse ontology semantics, but its
  estimator does not perform RDF querying/reasoning as part of prediction.

Verified artifact SHA-256:
`7075226ed6cff4824ee821665dbea14abcfdcacfd6066322bcee3691cd3452ad`.

## 6. Geographic, dataset and ML readiness

Geographic audit: 34 active points, **0 independently verified coordinates** and
12 confirmed identities. Reference fingerprint:
`0f025ef29827134b4ad82ca767a51ab5fd76e5ee72ddb7ea8b4e1b46cac0cff9`.
The broad Yerevan envelope is plausibility, not administrative-boundary membership.
No approved actual district-boundary dataset is established. Invented polygons
and approved-in-fixture assertions cannot substitute for Yerevan geography.
Haversine R=6371.0km / 3-decimal kilometers is straight-line separation, not travel.
Legacy accessibility scores are heuristic, not trained valuation effects.

Data metadata: raw/processed rental CSVs, published-index CSVs, amenity JSONs,
`data/rentwise.db` and a local `ml/models/rent_price_model.pkl` exist. Contents,
current listing counts, schema installation, permissions, ownership/availability,
quality and artifact provenance are **NOT VERIFIED**. File presence/size and old
staging counts do not establish an eligible training dataset. No authorized real
cohort size or district representativeness can be reported from this audit.

Synthetic sizes are established by passing tests: default ML fixture has **293 input
rows / 287 eligible**, with generator-assigned property groups; coordinate research
prepares **96 rows/groups**, with **72 train / 24 holdout**. These are different
cohorts. Synthetic group identity is not evidence of physical-property matching.

The research pipeline uses training-fold imputation/scaling/encoding, group holdout
and training-only GroupKFold selection, median baseline/linear regression/random
forest, MAE/RMSE and guarded R². It records versions/seed/fingerprints and keeps
uncertainty explicitly unavailable. No achieved-rent labels, temporal/spatial
holdout, calibrated intervals or independently validated market accuracy exist.
Asking prices and synthetic formula recovery are not fair-market ground truth.
Geographic context is excluded from current predictors; real geographic model
engineering would require verified inputs and a separately versioned experiment.

## 7. Frontend/security review

Research scope has clear synthetic labels, separate cohorts, HY default/EN/RU,
strict adapters, field hints/errors, skip navigation, validation focus, text chart
alternatives and scoped responsive CSS. Existing integration tests cover controller
concurrency/cancellation/stale responses, malformed recovery and translated views.
They render via ReactDOMServer and mock HTTP; no mounted full-browser user journey
or screen-reader/viewport acceptance is established by them. Legacy UI coverage is
much weaker than research coverage; lint warnings remain in legacy components.

Real network acquisition is currently fail-closed at CLI and helper levels;
WSE/CBA/Overpass calls, arbitrary provider selection and synthetic-to-real escalation
are tested. Evidence onboarding and authority/time/checkpoint mocks are not real
trust infrastructure. The latest mock explicitly demonstrates that simultaneous
rollback of image and anchor is undetectable. Real-time revocation after a final
check is an unresolved operational TOCTOU constraint, not solved by pre-fetch alone.

SQLite temporary fixtures support schema, append-only history and rollback tests;
PostgreSQL was not found and is not required merely because the stack permits it.
No existing deployment, authentication, multi-user queue or persistent distributed
worker should be inferred from those tests. Raw listing publication is excluded
by current source-policy design; actual grants and DB migration state remain
NOT VERIFIED because project databases/private evidence were not accessed.

## 8. Recommended action

Do **not** add another operational authorization mock as the next feature. The
highest-value safe next implementation is exactly one **read-only synthetic RDF
ontology explorer vertical slice**: curated backend query DTO + accessible
research-only frontend view using a server-owned entirely invented in-memory graph.
This closes D3 and makes existing D1/D2 work demonstrable without real acquisition.
The companion roadmap defines likely files, acceptance tests and dependency gates.
No implementation is authorized or performed by this audit.
