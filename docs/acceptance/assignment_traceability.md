# Assignment 18 traceability — Step 12

Step 18 current update: [submission documentation](../submission/README.md) and
[fresh verification](../submission/testing_report.md) now exist. R36 alone changes
MISSING → PARTIAL; no final archive/release, clean installation or full assignment
acceptance is claimed. All other statuses remain as before. The new 18-capability
matrix is separate from this finer-grained 37-row ledger.

Step 17 evidence addendum: an owner-supplied aggregate file path/hash and pasted WSE
metadata/header are documented in [wse_real_csv_validation.md](wse_real_csv_validation.md).
Filesystem metadata confirms a regular file exists; content/hash/actual headers
remain unread/unverified pending exact-file approval and publication-date evidence.
Source-format mapping tests and draft approval package do not establish real import
or real-market statistics. No status/count changes: R02 BLOCKED, R01/R06 PARTIAL.

Step 16 addendum: the [exact-file local-read resolver](wse_first_real_csv_read.md)
is implemented and fixture-tested. No actual exact-file owner instruction/evidence
was supplied; no real CSV/header inspection or import occurred. R02 remains BLOCKED,
R01/R06 remain PARTIAL, and all status counts remain unchanged. Implementation of
a conditional read mechanism is distinct from evidence of real-data execution.

Step 15 evidence addendum (2026-11-21): owner-provided affirmative general WSE
educational permission is reviewed in [wse_permission_evidence_review.md](wse_permission_evidence_review.md).
Method/rates/recurrence and authenticated operational scope remain unresolved.
[The aggregate CSV adapter](wse_aggregate_csv_adapter.md) has fixture-only local-file
validation; no real import or upstream CSV verification. R02 remains BLOCKED,
R01/R06 remain PARTIAL, and every status/count below is unchanged.

Audit date: 20 November 2026; hard project-completion target: **December 1, 2026**, superseding the earlier December 28 planning horizon. Step 11 logs remain a historical checkpoint; current evidence: [synthetic_prediction_intervals.md](synthetic_prediction_intervals.md).
This matrix supersedes the historical integration-state claims in
`docs/full_project_assignment_audit.md`, not its real-data cautions. Evidence:
[verification](verification_results.md), [scenarios](synthetic_e2e_acceptance.md),
[security](security_isolation_report.md), [browser limits](browser_accessibility_checklist.md).

Status meanings: COMPLETE is a bounded technical contract demonstrated locally;
PARTIAL has implementation with material gaps; SYNTHETIC DEMO ONLY cannot establish
operational fulfillment; MISSING has no implementation for the stated requirement;
BLOCKED requires evidence/authorization not established; NOT VERIFIED lacks adequate
quality/real-world evidence. Counts are equally counted rows, not a completion percentage.
All implementation paths are relative to the repository root. A passing test proves
its fixture behavior, never market accuracy, ownership, availability or authenticity.

| ID / Requirement | Current status | Implementation location | Evidence | Limitation | Required next action |
| --- | --- | --- | --- | --- | --- |
| R01 Real rental parsing and normalization | PARTIAL | `backend/app/ingestion/wse_pipeline.py`, `validation.py`, `exchange_rates.py` | `backend/tests/test_wse_ingestion.py`: offline schema, long-term scope, numeric/FX validation | Live upstream contracts/current source behavior not checked | Obtain rights, then separately approve an adapter/current contract test |
| R02 Purpose-specific collection/storage/train/serve rights | BLOCKED | `backend/app/governance/operational_authorization.py` | Deny-before-client tests; Step 15 owner-provided affirmative educational reply reviewed separately | General/contextual permission supports requested uses; sender/capacity/date and granular operational controls unverified; no allow authority established | Authenticate evidence and resolve method/rates/recurrence, purpose-specific scope and current decisions |
| R03 Physical-property deduplication | PARTIAL | `backend/app/datasets/preparation.py`, `preparation_contracts.py` | `test_dataset_preparation.py`: repeated, strong/possible duplicate groups | Listing identity and assigned synthetic groups do not prove distinct apartments | Review permitted property-identity evidence and grouping accuracy |
| R04 Fair-price estimation | SYNTHETIC DEMO ONLY | `backend/app/analytics/rental_ml.py`, `api/synthetic_research.py` | Acceptance `test_eight_features_and_persistent_lifecycle_end_to_end`: real in-process estimator response | Generator-derived estimate; verified fair-market flag false | Validate an authorized representative cohort before market claims |
| R05 Neighborhood/district price indexes | SYNTHETIC DEMO ONLY | `backend/app/analytics/rental_statistics.py` | Acceptance: 12 districts, Arabkir fixture sample SD 100000 AMD; statistics regressions | Separate invented cohort; not current neighborhood market prices | Permitted cohort, district sufficiency and temporal/bias analysis |
| R06 Existing published price indexes | PARTIAL | `backend/app/services/price_index.py`, `yerevanestate_index.py` | `test_price_index.py`, `test_price_index_contracts.py`; source inspection | CSV rights, freshness, actual live responses not audited | Review provenance and retain distinction from listing distributions |
| R07 Predatory-pricing validity | NOT VERIFIED | `backend/app/analytics/rental_outliers.py`, `rental_risk.py` | Same-district leave-one-out MAD and false-positive safeguards in tests | A low price is not a validated predatory-price classification | Establish definitions, labeled validation and false-positive analysis |
| R08 Possible rental-fraud warning traits | SYNTHETIC DEMO ONLY | `backend/app/analytics/rental_risk.py` | Acceptance: two review recommendations, no aggregate fraud score | Structured anomalies/quality warnings only; no identity/photo/payment evidence | Keep review-only language; validate any additional permitted signals |
| R09 Municipal RDF/OWL schema/artifact | COMPLETE | `backend/app/knowledge/rental_ontology.py` | `test_rental_ontology.py`: version, required classes, 12 districts, serialization | Complete for schema structure; not a validated market knowledge base | Preserve versioned contracts and explicit provenance |
| R10 Metro relationships | SYNTHETIC DEMO ONLY | `backend/app/knowledge/ontology_explorer.py`, `synthetic_ontology.py` | `test_ontology_explorer.py`: asserted proximity and distance metadata | Invented explorer points; real reference coordinates unverified | Independently verify coordinates and permitted use |
| R11 City-center relationships | SYNTHETIC DEMO ONLY | Same ontology explorer and `datasets/coordinate_features.py` | Existing explorer relationship tests distinguish proximity-observation path | Straight-line context is not travel time or rent causation | Validate reference choice/coordinates and feature interpretation |
| R12 University relationships | SYNTHETIC DEMO ONLY | Same ontology explorer and geographic contracts | Explorer/reference audit regressions | Representative points are not all entrances/campuses; no accuracy claim | Verify dataset coverage, coordinate provenance and update policy |
| R13 Preliminary baseline value tiers | PARTIAL | `backend/app/knowledge/rental_ontology.py` | Ontology/query tests: named hypotheses, no market thresholds | Uncalibrated hypotheses; no validated fair-price tiers | Define and validate market evidence before calibration |
| R14 Authorized observation-to-RDF bridge | PARTIAL | `backend/app/knowledge/authorized_ontology.py`, `authorized_queries.py` | Authorized bridge/query/freshness tests on temporary fixtures | Real population blocked; point-in-time authorization requires rechecks | Obtain approved observations and renewed exact-membership eligibility |
| R15 Persistent outlier review workflow | SYNTHETIC DEMO ONLY | `backend/app/db/synthetic_reviews.py`, `api/synthetic_reviews.py` | Acceptance: reviewed decision, three events, reopen/reseed preservation, 409 stale edit | Local fixed actor is not authenticated identity; no operational review service | Keep local boundary; separately approve identity/security design if needed |
| R16 Persistent inventory lifecycle | SYNTHETIC DEMO ONLY | `backend/app/db/synthetic_inventory.py` | Acceptance: durable eight-event lifecycle; existing concurrency/revision tests | Invented namespace, independent of review/model cohorts | Preserve separation until validated identity mapping is approved |
| R17 Safe obsolete-listing cleanup | SYNTHETIC DEMO ONLY | `backend/app/datasets/synthetic_inventory.py` | Acceptance: two absences stale, third/new evidence plus age archive, strong restoration | Demo thresholds; absence does not prove real removal | Establish real completeness/removal evidence before operational cleanup |
| R18 Weekly ingestion workflow | SYNTHETIC DEMO ONLY | `backend/app/datasets/weekly_runner.py`, `db/workflow_inventory.py` | Acceptance: five weekly CLI runs, replay prevention, interrupted reconciliation | Explicit offline invocation; no live acquisition or unified analytics refresh | Demonstrate manual recovery honestly; keep live workflow blocked |
| R19 Autonomous scheduling | MISSING | `backend/app/datasets/weekly_schedule.py` computes slots only | Source inspection; no runner invoked by app import/startup; no HTTP run route | No activated scheduler, cron or deployed worker | Remain disabled; require separate approval and operational prerequisites |
| R20 Real source completeness/removal evidence | BLOCKED | `backend/app/datasets/weekly_contracts.py`, ingestion reports | Weekly/inventory incomplete/failed snapshot negative tests | Complete coverage/removal claims exist only as fixtures | Independently establish coverage/pagination/removal semantics |
| R21 Provenance, exact membership and privacy contracts | COMPLETE | `backend/app/governance/`, `db/observation_repository.py`, `datasets/extraction.py` | Governance/extraction/material-hash/currency/floor/freshness regressions | Complete for tested contracts; actual runtime DB states deliberately uninspected | Preserve gates; verify real records separately only when authorized |
| R22 Real-world model accuracy and representativeness | NOT VERIFIED | `backend/app/analytics/rental_ml.py` | API explicitly reports unverified fair rent; no real holdout was used | No established real cohort, spatial/temporal holdout or bias validation | Authorized cohort plus independent, preregistered evaluation |
| R23 Python/Pandas/scikit-learn evaluation | SYNTHETIC DEMO ONLY | `backend/app/analytics/rental_ml.py`, `rental_statistics.py` | `test_rental_ml.py`: grouped splits, training-fold preprocessing, baseline comparison | Synthetic MAE/RMSE/R² do not estimate real-market performance | Retain leakage controls and validate on permitted real observations later |
| R24 Real coordinate-based REST valuation | BLOCKED | `backend/app/api/coordinate_research.py`, coordinate contracts | Response explicitly keeps operational coordinate valuation false | No approved boundaries, verified real geometry or real geographic model | Geographic evidence, source rights and real-world model validation |
| R25 Synthetic coordinate API | SYNTHETIC DEMO ONLY | `backend/app/analytics/coordinate_valuation.py` | Acceptance: invented interior returns synthetic estimate; coordinate negative tests | Distances are context, not model predictors; no real district inference | Present as contract/geometry demo only |
| R26 Verified real geographic references/boundaries | BLOCKED | `backend/app/datasets/reference_audit.py`, geographic evidence contracts | Existing `test_checked_in_reference_inventory_and_manifest`: 34 unverified coordinates, 12 confirmed identities | Structural integrity/identity confirmation is not coordinate accuracy; no approved real boundaries | Authoritative coordinates/boundaries, traceable verification and use rights |
| R27 Reproducible setup/clean handoff | PARTIAL | `scripts/run_offline_tests.py`, lockfiles, phase docs | New repository-relative runner; full local checks in verification report | Large pre-existing untracked tree; fresh checkout/install not verified | Review/version approved source and synthetic fixtures; rehearse clean setup |
| R28 Fail-closed security boundaries | COMPLETE | Operational guards, strict API DTOs, protected storage guards | Negative WSE/CBA/Overpass, provenance, path, origin, SQL/SPARQL and no-I/O tests | Complete for tested local denial behavior; not a security certification/authentication system | Keep DENY and local-only operation; audit any future expansion |
| R29 Eight-panel React demonstration | SYNTHETIC DEMO ONLY | `frontend/src/components/SyntheticResearch.jsx` and seven child panels | New `frontend/tests/acceptance.test.mjs`: eight panels/controllers; compiled isolation test | Component/controller proof, not mounted-browser or real-data demo | Perform controlled browser acceptance with temporary data |
| R30 Armenian default with EN/RU switching | PARTIAL | `frontend/src/research/translations.js`, research page | Armenian SSR defaults; per-panel locale tests, translation parity | Actual mounted language switching and focus retention not browser-verified | Run the manual multilingual interaction checklist |
| R31 Interactive map integration | PARTIAL | `frontend/src/components/ApartmentMap.jsx` in legacy entry | Source inspection; research compiled bundle excludes map/legacy routes | Legacy map uses external tiles; not opened; research entry has no map | Define a separately approved offline map/demo scope |
| R32 Responsive UI and keyboard behavior | NOT VERIFIED | `frontend/src/research/research.css`, native controls/labels | SSR associations/callback tests and responsive CSS exist | No connected browser; no actual 375/768/1440px or keyboard-only run | Complete browser checklist; record real screenshots/results |
| R33 Screen-reader accessibility | NOT VERIFIED | Existing semantic controls/live status structures | Source/component evidence only | No screen-reader session or accessibility certification | Test a named screen reader/browser combination |
| R34 Calibrated prediction uncertainty | SYNTHETIC DEMO ONLY | `backend/app/analytics/rental_intervals.py`, `api/interval_research.py`, optional estimate UI | `test_rental_intervals.py`: disjoint fit/calibration/holdout, finite-sample rank, leakage tests; 54/58 synthetic holdout coverage at nominal 90% | Exchangeability/real-market/district-conditional coverage not established; separate model; old estimates still uncertainty-unavailable | Preserve synthetic scope; independently validate permitted real data before any market coverage claim |
| R35 Standard deviations and insufficiency reporting | SYNTHETIC DEMO ONLY | `backend/app/analytics/rental_statistics.py`, coordinate response | Sample-SD/small-sample/empty-group tests and acceptance SD excerpt | Descriptive fixture spread, not prediction uncertainty or neighborhood accuracy | Keep conventions and label populations; later assess real sufficiency |
| R36 Final release/submission package | PARTIAL | `docs/submission/` and main README entry guidance | Step 18: eight submission documents, fresh test/build evidence and seven temporary-store CLI smoke operations | No reviewed archive/release, clean installation, mounted-browser acceptance or instructor scope decision | Prepare reviewed source-only handoff/bootstrap package and clean isolated rehearsal |
| R37 Synthetic acceptance and evidence pack | COMPLETE | `backend/tests/test_synthetic_acceptance.py`, `frontend/tests/acceptance.test.mjs`, `docs/acceptance/` | Real ASGI+CLI/storage scenario, full suites, saved outputs and limitations | Acceptance bounded to synthetic installed environment; not browser/production acceptance | Preserve evidence and close the explicitly unverified demonstration checks |

Calculated directly from the 37 current status rows above: **COMPLETE: 4**; **PARTIAL: 9**; **SYNTHETIC DEMO ONLY: 15**; **MISSING: 1**; **BLOCKED: 4**; **NOT VERIFIED: 4**. These are subrequirement counts, not a weighted score.
No counts imply that the complete real-market assignment has been fulfilled.

Step 12 status delta: R34 alone changed from MISSING to SYNTHETIC DEMO ONLY. No operational requirement was promoted. The original Step 11 manifest describes its historical snapshot; see the fresh Step 12 evidence/manifest for current documents.
