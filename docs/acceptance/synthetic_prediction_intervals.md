# Step 12 — R34 calibrated prediction uncertainty (synthetic vertical slice)

Hard project-completion target: **December 1, 2026**, supplied in Step 12; current
planning date November 20. This supersedes the earlier December 28 engineering
horizon. One selected gap only: **R34 Calibrated prediction uncertainty**. The exact
other baseline MISSING rows are R19 Autonomous scheduling and R36 Final release/
submission package. R19 cannot be enabled under current instructions. R34 supplies
an objectively testable model-quality improvement before packaging; R36 is deferred,
not misclassified as externally impossible. No scheduler/configuration example,
release builder, real-data adapter or unrelated ontology/UI feature was added.

The [37-row gap matrix](gap_closure_matrix.md) records baseline status, actual code,
missing evidence, technical work, external dependencies, effort, priority and deadline
feasibility. The [December 1 plan](december_1_completion_plan.md) separates technical
work from human/external gates. R34 changes from MISSING to **SYNTHETIC DEMO ONLY**,
never operational COMPLETE. Real-market calibration/accuracy remains unverified.

## Initial implementation audit

Existing `backend/app/analytics/rental_ml.py` validates only synthetic data, preserves
AMD provenance/floor zero, separates property groups with GroupShuffleSplit, selects
median/linear/forest through training-only GroupKFold and computes MAE, square-root
MSE and R² with small-sample guards. Fold imputers/scalers fit only training rows.
Existing model outputs explicitly have uncertainty unavailable. Its district holdout
metrics suppress insufficient samples. Generator groups do not prove real property
identity; no market holdout or calibration existed.

The RDF/OWL schema/12 districts and nine prepared-query operations are structurally
implemented. Location tiers are hypotheses, straight-line distances are not travel
routes, and the existing reference-audit regression still requires all **34 real
coordinates unverified**. No approved real boundary exists; no source coordinate was
changed or geocoded. The coordinate prototype uses invented locations/category
mapping; distances are context, not learned predictors. Those gaps were not selected.

The manual weekly runner already has logical ISO periods, durable attempts, replay,
atomic inventory receipts and recovery. It is not an autonomous scheduler or live
source connection. Real authorization remains DENY. Review/inventory/permission
storage, actual real-data migrations, published CSVs and serialized models were not
opened for this work. Existing approved reference-file regression reads remain allowed.

## Algorithm, population and leakage boundaries

New `rental_intervals.py` reuses existing generator, `_prepare`, feature validation,
preprocessing/model pipelines and metric helper. Public training has no data/file/
model argument: built-in generator v1.0.0, seed 42, 24 assigned groups per district.
No second currency conversion occurs. Only original normalized AMD targets are used.

After existing quality/duplicate checks, choose the lexicographically first eligible
observation ID per assigned synthetic property group. This is target-value-blind,
deterministic and one representative per group, not a claim of physical identity or
a chronological latest-observation selection.

For the shipped seed: **288 representatives**, split into **172 proper-training**,
**58 calibration** and **58 untouched holdout** groups. Two deterministic grouped
shuffles create 60/20/20 approximate proportions. All observation/group sets are
disjoint. Three-fold GroupKFold on proper-training alone selects among the existing
median baseline, linear regression and random forest by mean fold MAE, then model
name. All final estimators, imputers and scalers fit proper-training only. Neither
calibration targets nor holdout metrics select a model or tune the nominal level.

For calibration scores `s_i = abs(y_i - prediction_i)`, fixed nominal coverage `c=0.9`:

```
k = ceil((n_calibration + 1) * c)
q = the k-th smallest calibration score
interval(x) = [max(0, prediction(x) - q), prediction(x) + q]
```

No interpolated percentile or capped rank is substituted. If `k > n`, scores are
invalid/nonfinite/negative/non-numeric, or splits are too small, fail closed. Zero
scores are mathematically valid, including zero-width raw intervals for a degenerate
synthetic population. API point predictions must still be finite and positive.
Returned lower/upper bounds round outward to AMD cents; the point estimate rounds
normally. Lower bound zero is valid. No refitting occurs after calibration.

The nominal statement requires exchangeability assumptions not independently verified
here. The output explicitly reports `exchangeability_verified=false`, scope
`marginal_synthetic_group_representatives`, and real-market uncertainty unavailable.
No district-conditional coverage guarantee, mean-rent confidence interval, fairness,
property availability or true fair-market valuation is claimed. Inputs outside the
generator's common feature distribution have no established coverage interpretation.

## Actual offline evaluation

Actual output: `step12_evidence/calibration_report.json`. Fixed seed/configuration was
chosen before evaluating holdout coverage; no target level was tuned after seeing it.

| Quantity | Observed synthetic result |
| --- | ---: |
| Selected model | linear_regression |
| Calibration rank | 54 of 58 |
| Residual half-width q, AMD | 15483.659518587287 |
| Holdout covered | 54 / 58 |
| Empirical holdout coverage | 0.9310344827586207 |
| Mean raw interval width, AMD | 30967.319037174573 |
| Selected-model holdout MAE, AMD | 6748.924268 |
| Selected-model holdout RMSE, AMD | 8268.152612 |
| Median-baseline holdout MAE, AMD | 68728.336034 |
| Median-baseline holdout RMSE, AMD | 80011.511374 |

These figures describe the invented generator only. District rows expose sample
counts and suppress coverage/point metrics below five independent representatives;
that descriptive threshold is not proof of statistical power or calibrated district
coverage. The report retains exact split IDs, exclusions, hashes and all baseline
metrics. Same-input-order permutations reproduce the report; metamorphic tests show
holdout target changes cannot alter selection/q and calibration target changes cannot
alter proper-training preprocessing/selection. Quantiles may change with calibration
residuals, as intended.

## End-to-end interfaces

- Offline report: `backend/venv/bin/python -B scripts/preview_rental_intervals.py`.
  No arguments besides help; arbitrary dataset/path options are refused **before**
  fitting, without echoing values. Exit 0 report, 1 controlled calibration failure,
  2 invalid arguments. No model/report file is written unless the operator redirects stdout.
- Additive `POST /api/research/synthetic/estimate-interval` accepts the existing strict
  district/area/nullable rooms/floor/total_floors schema. Extras/coordinates/condition,
  invalid numbers/floors and query parameters are rejected with sanitized 422.
- A research-only lazy locked provider initializes once per application lifecycle,
  including cached failures. It never trains per request or loads a serialized model.
  Invalid/nonfinite/nonpositive output or unavailable calibration returns controlled 503.
- Response includes point/bounds, fixed nominal level/method/scope, model and schema
  versions, calibration count, generator/seed/data/report hashes, missing features,
  and explicit false operational/real-market/fair-rent flags. It is bounded by schema.
- Existing `/estimate` and `/coordinate-valuation` contracts are unchanged and still
  report their uncertainty unavailable. The new interval belongs to its **separately
  fitted model**, not an envelope around a different existing point estimate.
- An optional experiment within the existing estimate result card uses the current
  form values and strict client adapter. Eight main panels remain. It adds no form,
  persistent state or automatic request. Changing inputs discards/cancels the old
  experiment; HY/EN/RU warnings distinguish nominal synthetic calibration from real
  coverage and district SD. Validation reuses the existing focus helper. No map,
  scheduling, reviewer or geographic feature changes were added.

Example actual captured response for Avan/65m²/2 rooms/floor 0 of 9:
point **223906.03 AMD**, interval **[208422.37, 239389.70] AMD**, nominal **0.9**,
calibration count **58**, model **synthetic-conformal-1.0.0**. No verified market
interpretation follows. The original estimator's answer can differ because its
training population/model is different. API fixture is
`frontend/tests/fixtures/synthetic-interval.json`.

## Verification and compatibility

New tests: `backend/tests/test_rental_intervals.py` and
`frontend/tests/interval.test.mjs`. They exercise order statistics, insufficient/invalid
scores, split disjointness, target leakage, deterministic ordering, direct metric
recomputation, baseline comparison, district insufficiency, outward bounds, floor
zero/missing, invalid output, once-only concurrent provider initialization, strict
API/errors/privacy, forbidden I/O and localized presentation/cancellation.

The existing exact OpenAPI acceptance assertion was extended for the intentionally
additive route: now **15 paths / 16 HTTP operations**. It still checks the entire
allowlist and uninitialized storage refusal; no old route/response assertion was
removed. Compiled-bundle isolation now also requires the new fixed endpoint. The
initial Step 11 evidence logs/manifest remain historical; their hashes describe that
checkpoint, not subsequently updated living audit/roadmap documents. Step 12 saves
fresh evidence and a new manifest rather than rewriting old logs.

Final verification (no skipped tests):

| Check / command from repository root unless noted | Result |
| --- | --- |
| `backend/venv/bin/python -B -m unittest backend.tests.test_rental_intervals` | 17/17 passed |
| `node --test frontend/tests/interval.test.mjs` | 9/9 passed |
| `backend/venv/bin/python -B scripts/run_offline_tests.py --suite all` | 870/870 passed, zero failures/errors/skips |
| `npm test` in `frontend/` | 248/248 passed, zero failed/skipped/cancelled |
| `backend/venv/bin/python -B -m unittest backend.tests.test_operational_authorization backend.tests.test_acquisition_authorization backend.tests.test_permission_enforcement` | 86/86 passed |
| `backend/venv/bin/python -B scripts/run_offline_tests.py --suite concurrency` | 40/40 existing stress executions passed |
| New interval provider concurrency test | eight parallel gets, one initialization |
| `npm run build -- --outDir /tmp/rentwise-step12-build` in `frontend/` | passed |
| `npm run lint` in `frontend/` | passed; same 10 pre-existing warnings, no new warnings |

Unique backend/frontend total **1,118** (853 + 17; 239 + 9). Focused/security/stress
counts overlap full suites and are not added as new tests. The first full run passed
869 backend tests; final CLI argument refusal/numeric validation was then tightened
and its additional regression added, prompting the final 870-test run. No test run
failed or assertion was weakened. Authoring-only shell writes with a wrong relative
working directory and one rejected Unicode heredoc were corrected before testing;
they did not change acceptance behavior or runtime state.

Evidence contains normalized actual outputs and a fresh calibration report. Source
permission/legacy/current estimate regression outputs remain unchanged; real market,
browser/accessibility and externally verified geography conclusions remain unproven.

Browser availability was rechecked through the existing supported connection:
**No browser is available**. No dependency/browser was installed. Existing manual
protocol remains; actual mounted interaction, viewport, focus and screen-reader
results remain NOT VERIFIED. New component tests are not browser evidence.

## Files and scope

Created: `backend/app/analytics/rental_intervals.py`,
`backend/app/api/interval_research.py`, `scripts/preview_rental_intervals.py`,
`backend/tests/test_rental_intervals.py`, `frontend/src/api/intervalAdapter.js`,
`frontend/src/components/SyntheticIntervalEstimate.jsx`, `frontend/tests/interval.test.mjs`,
`frontend/tests/fixtures/synthetic-interval.json`, this report, the 37-row gap matrix,
the December 1 plan and `step12_evidence/`.

Modified: research factory, strict frontend client, estimate page/localization,
exact-route acceptance assertion, compiled-bundle endpoint assertion, assignment
traceability, remaining-priorities document and completion roadmap. No legacy model,
permission evidence/guard, database schema/runtime file, real dataset, ontology artifact,
scheduler, dependency or deployment configuration was changed. Pre-existing unrelated
working-tree edits were preserved. No git stage/commit was performed.

## Single-slice completion and remaining gates

R34 now has a working generator-only calibration → untouched evaluation → CLI →
read-only API → localized UI path with objective tests. Its status is SYNTHETIC DEMO
ONLY. R19 Autonomous scheduling and R36 Final release/submission package remain
MISSING. The four BLOCKED rows remain purpose-specific source rights, real completeness/
removal evidence, real coordinate-based valuation, and verified real references/boundaries.
Real calibration, bias, property identity, market accuracy and the manual quality gates
remain unverified. Operational acquisition stays **DENY**.

Exactly one recommended next implementation step, requiring separate approval:
**a reviewed source-only reproducible university demo/handoff package** (R27/R36),
with safe temporary bootstrap and smoke test. No second vertical slice was begun.
