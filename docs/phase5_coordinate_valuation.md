# Phase 5 Step 8: isolated synthetic coordinate research (1.0.0)

This demonstration extends only `app.research.create_research_app()`. Production
routers, ingestion, published indexes, legacy geographic utilities, model artifacts
and frontend are unchanged. No server, real-data adapter or operational geographic
approval is created. All results retain `operational_authorization=false`,
`real_data_eligible=false`, `coordinate_valuation_enabled=false`, and
`verified_fair_market_rent=false`. `synthetic_coordinate_demo=true` identifies the
invented research feature separately.

## HTTP contract

`POST /api/research/synthetic/coordinate-valuation` accepts a strict JSON body:

```json
{"latitude":10.5,"longitude":20.5,"area_sqm":60,"rooms":2,"floor":0,"total_floors":9,"asking_monthly_rent_amd":240000}
```

Latitude/longitude are explicitly named EPSG:4326 axes. Range and finite-number
validation precedes processing. Area and optional room/floor/total-floor fields
reuse the existing model's structural policy; fractional room/floor counts,
booleans, numeric strings, inconsistent floors, extra fields and query parameters
are refused. Floor 0 is valid; null optional values retain missing-feature
indicators. Asking rent is optional, positive, finite AMD (no conversion).

The public request deliberately cannot supply a district, CRS, verification claim,
provenance, permission or authorization identifier. A server-owned registry binds
**only seven explicitly invented points** to the existing strict Coordinate
contract and matching coordinate hashes. An arbitrary valid pair is syntactically
valid but has insufficient provenance; real Yerevan coordinates are not supported.
Swapped axes that are both numerically valid cannot be detected by range checks
alone: registry mismatch refuses them without inventing provenance. Existing
coordinate hashes also detect changing axes on a registered point.

HTTP 200 represents an explicit research outcome: estimate, insufficient evidence,
insufficient district data, outside coverage, ambiguous boundary, overlap, invalid
coordinate or blocked dependency. Unresolved outcomes have no assigned district or
estimate. Unavailable geographic context is explicit. HTTP 422 errors sanitize
malformed JSON, unexpected fields and invalid values; HTTP 503 reports controlled
model/service unavailability, including failed initialization. Neither echoes
submitted values, internal exceptions, stack traces or unknown field names. The
new endpoint's errors also carry all four false safety flags. Existing endpoint
schemas and error responses remain unchanged.

## Geometry, evidence and geographic context

Existing exact rational point-in-polygon logic handles exterior rings, holes,
disconnected components, shared boundaries and overlapping districts. There is
no nearest-center fallback, snapping, geocoding or approximate district default.
All boundary points stay unassigned. The invented alpha/beta polygons near
(10N,20E) are **not** Yerevan administrative boundaries. Alpha is explicitly mapped
to the existing model category `Արաբկիր`, beta to `Կենտրոն`, only as a fictional
category adapter. These mappings do not establish any real geographic fact.

The existing geographic evidence fixture creates invented source/license,
independence and approval assertions. Its `example.invalid` URLs are never fetched
or presented as real evidence. Explicit synthetic approvals cover analysis,
training and research serving separately. Existing geographic dataset/readiness
integration checks purpose, licenses, current events, evidence versions, expiry,
chronology and exact bindings. All approvals are assertions inside a fixture,
never independent real-world verification.

Boundary components are composed only from the exact approved invented assets.
The response distinguishes two hash scopes: normalized composed polygon geometry
and the approval snapshot (assets, verification and review records). Reference
approval fingerprints bind the exact invented station, university and center.
Both scopes are preserved; one is not mislabeled as the other. Real reference
files and the 34 unverified real coordinates are never read or substituted.

Feature definitions reuse the existing geographic contracts and ontology v0.1.0:
Haversine straight-line kilometers, Earth radius **6371.0 km**, rounding **3 decimal
places**, deterministic ties by reference ID. Nearest names/IDs are explicitly
invented public reference labels. They are not travel distances, walking/driving
routes or transit times. The fixture spans a deliberately large invented area;
its distances do not represent realistic Yerevan amenity coverage.

Ontology value tiers are hypotheses with no numerical distance cutoffs. This
step therefore returns `UnassessedLocationTier` and invents no thresholds, rent
premium or calibrated tier. Geographic context is **never passed as a predictor**
to the existing district/area/rooms/floor/total-floor model.

## Cohort, model and grouped evaluation

The existing generator (version 1.0.0, seed 42) produces invented observations.
The fixture explicitly selects one stable observation per generator-assigned
physical group, excludes groups lacking required preparation room/total-floor
evidence, and takes eight deterministic representatives per model category.
This designed cohort contains **96 rows / 96 groups** across the 12 model district
categories. Selection uses stable observation IDs, not a claim about real temporal
recency. It is not an externally supplied dataset. Step 6 preparation then checks
quality, exact memberships, identity evidence and deduplication. Missing floor
is allowed; currency provenance remains AMD with no second conversion.

Analysis and training have separate synthetic authority roots and purpose-specific
feature authorizations, binding the same exact observation/verification/hash set.
Training uses the existing Scikit-Learn `_train` pipeline solely on this prepared,
built-in generated cohort; no arbitrary training-data parameter is exposed.
Pretraining cohort dataset hash is calculated using the existing ML normalization
and canonical serialization and checked against the actual completed training
report. The model record is appended to its authority only after successful fit,
with a new manifest revision and predecessor hash. No prior record is edited.

The existing grouped selection is preserved: GroupShuffleSplit (25% holdout),
training-only GroupKFold selection among median baseline, linear regression and
random forest. Imputation/scaling are fitted inside training folds, then on the
final training subset only. Default cohort: **72 training groups/rows and 24 held-out
groups/rows**. No property group crosses train/test or validation folds. The model
is initialized lazily once per research application lifecycle through a dedicated
locked provider, including cached initialization failure. Requests never retrain.

Deterministic default synthetic results (current installed numerical libraries):

| Model | Holdout MAE AMD | RMSE AMD | R² | Holdout groups |
|---|---:|---:|---:|---:|
| Median baseline | 84602.064167 | 91650.858095 | -0.027379 | 24 |
| Selected linear regression | 5865.126569 | 7053.937405 | 0.993914 | 24 |

These scores reflect invented generator structure; they establish **no real-world
accuracy**. Group separation is not spatial validation. There are no trained
geographic predictors, spatially blocked evaluation, real uncertainty intervals or
fair-market valuations. Dataset fingerprints bind the whole evaluation cohort;
training/test counts describe the subsets actually used. Public metrics omit
observation IDs and authorization records. Numerical library changes may alter
floating-point outputs; the internal existing ML report records library versions.

A future geo-feature experiment would require a separately versioned feature
schema/model, grouped and spatially separated evaluation, training-only
preprocessing and comparison with this baseline. No such experiment is added.

## District statistics and asking-price comparison

Statistics reuse the existing Phase 4 functions and exact prepared snapshot:
median rent per sqm, sample standard deviation of monthly rent and rent per sqm
(`ddof=1`), sample size and district price index. The index retains its existing
explicit citywide median-per-sqm baseline. Empty/small district statistics stay
unavailable; district peers are never substituted with citywide peers. Prediction
is withheld with `insufficient_data` when district count is below 3. The focused
small-cohort fixture demonstrates a district with one observation, null sample
standard deviation and an insufficient-data asking comparison.

The optional asking rent is an ephemeral target, not a new authorized training
observation. Existing MAD detection is invoked against selected-district peers
plus a reserved synthetic target ID. Its existing leave-one-out rule excludes
that target from its own threshold. The target is never inserted into the cohort,
training frame or district summary. Defaults remain five peers, scale 1.4826 and
threshold 3.5. Zero MAD, invalid quality ranges and insufficient samples retain
existing reason codes. No citywide fallback, fraud verdict, aggregate score or
risk probability is introduced. Asking comparisons do not change the estimate.

## Freshness, invalidation and privacy

The supplied evaluation time is fixed **2026-11-10T00:00:00Z synthetic simulation
time**, not today's operational permission claim or a user-controlled input.
Before every execution and cache hit, current in-memory geographic evidence,
analysis and serving receipts, preparation lease, exact memberships, dataset,
model training metadata and dependency fingerprints are reevaluated. Newly
computed results receive another final dependency check before return/cache.
Changed or withdrawn evidence, missing/expired permissions, revoked observations,
stale verification, substituted members/runs, changed model provenance or cohort
hash invalidate results. Invalidation clears the private cache and remains sticky;
restoring an old snapshot cannot reactivate the service. Reinitialization must
rebuild and pass all checks. Later valid evaluation time is reported explicitly
on cache reuse.

The authority objects are trusted, server-owned synthetic state, not authenticated
real revocation services or a Python sandbox. A future real integration requires a
trusted clock, authenticated up-to-date authority and transaction consistency.
Past returned JSON cannot be retracted. Source permission for one purpose never
supplies another; the training callback runs only inside the existing enforcement
boundary. Geographic and cohort authorization precede any usable result.

Public outputs include versions and hashes, not grant IDs, observation/verification
IDs, internal cohorts, raw descriptions, contact data, source URLs, emails, or
personal information. Exact authorized cohort binding is represented by its
membership fingerprint. New code reads no datasets, database, geographic files,
network services or serialized model artifacts. Model serialization is not used;
Pandas CSV serialization for the existing training hash stays in memory only.

## Verification

```
backend/venv/bin/python -B scripts/preview_coordinate_valuation.py
```

`--json` prints deterministic full synthetic reports. No HTTP server starts.
Verification passed: **41/41 focused tests and 565/565 combined regression tests**,
preserving the existing 524-test baseline.

Focused tests use FastAPI TestClient and synthetic fixtures, prohibit unauthorized
I/O, check grouped partitions, invalidation, privacy, geometry outcomes, numerical
validation, floor zero/null and legacy endpoint preservation. Existing regression
tests alone retain the approved checked-in reference-read exception. The legacy
production-path byte test is rebound to a temporary SQLite stand-in for the full
regression run; actual project databases remain untouched.

Operational valuation remains blocked by explicit real permissions, independently
verified apartment and geographic provenance, approved Yerevan boundaries, current
reference coverage, trustworthy real-property deduplication, representative and
spatiotemporally evaluated training data, calibrated uncertainty and separately
approved operational API/security/retention design. No frontend integration,
scheduler, real-data authorization or next Phase 5 step is included.
