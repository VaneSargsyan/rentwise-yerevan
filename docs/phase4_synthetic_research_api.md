# Phase 4 Step 5A: isolated synthetic research API

The API is explicitly opt-in through `backend.app.research.create_research_app`.
It is a separate application: the legacy `app.main` routes, prediction model
loader, published indexes and location/amenity services are unchanged and are
not imported by the research application. No frontend or authentication is added.
It has no database, CSV, network, model-artifact, reference-file or real-data
input. The only accepted apartment input is validated prediction-time features.
Coordinate-based valuation remains unsupported.

## Opt-in lifecycle

From the repository root, a developer can explicitly start the research app on
loopback, separately from the legacy server:

    backend/venv/bin/python -B -m uvicorn backend.app.research:create_research_app --factory --host 127.0.0.1 --port 8001 --no-access-log

This starts a local server; the safe verification command below needs no server.
The factory registers only the three research routes plus FastAPI's own schema/
documentation routes. It does not attach research routes to the default app or
import its data services. The factory's lifespan installs a new research-only
model provider and discards it at shutdown. Each process/worker/lifecycle has its
own cache, not a shared global model.

The first valid estimate request initializes the fixed synthetic research model
(seed 42, 12 groups per district, controlled edge cases). A lock ensures that
concurrent requests trigger exactly one initialization attempt. A failed attempt
is cached too: subsequent requests return a controlled 503 until a new lifecycle,
without repeated training. Invalid estimate requests are rejected before this
initialization. Statistics and risk routes never initialize or depend on the ML
model. No user-provided seed, dataset, model path or training configuration exists.
No serialized model is loaded or written.

## Routes and typed contracts

All paths are under `/api/research/synthetic`. Pydantic models use strict typing,
forbid extra fields and nonfinite numbers, and declare typed nested response
schemas and error responses in OpenAPI.

### POST /estimate

Request example:

    {"district":"Ավան","area_sqm":65,"rooms":2,"floor":0,"total_floors":9}

District and area are required. Rooms, floor and total floors may be omitted or
null. District must be canonical or an existing explicitly mapped alias; missing
or unknown districts are rejected without geocoding. Area is finite numeric
15–350 sqm; rooms are integers 1–10, floor integers 0–40, total floors integers
1–40. Floor cannot exceed a known total. Boolean values, numeric strings and
fractional integer fields are rejected; numeric JSON area may be integer or float.
Ground floor zero is preserved, and missing floor remains distinct for preprocessing
and the explicit `missing_features` response. Existing ML validation is reused.
Condition, coordinates, target prices, listing/authorization metadata, personal
fields and every other extra input are rejected. Query parameters are rejected.

The existing `predict_rent` implementation supplies the response. It includes:

- Positive finite `estimated_monthly_rent_amd`, `currency="AMD"` and
  `outcome="synthetic_research_estimate"`.
- Selected model, model version and feature schema version.
- `training_provenance` with `kind="synthetic_only"`, generator version, seed and
  dataset SHA-256; `input_kind="synthetic_only"` is also explicit.
- `missing_features`, `uncertainty_available=false`,
  `uncertainty_reason="not_estimated"`, `verified_fair_market_rent=false` and
  `coordinate_based_valuation_supported=false`.

No confidence interval or market-accuracy claim is added. Invalid, nonpositive or
nonfinite predictions fail closed with 503 rather than a substituted price.

### GET /district-statistics

Calls existing `summarize_rentals` on the fixed `basic` synthetic fixture with
its fixed run/authorization labels and evaluation timestamp. It returns all 12
districts, count, mean/median/minimum/maximum and sample standard deviation,
per-sqm summaries, relative median-per-sqm index, city baseline definition,
exclusions, insufficient-data reason codes, limitations and reproducibility
metadata. The fixture has six eligible observations; empty districts are explicit.
No published-index service is called. Standard deviation uses ddof=1, and index
reporting requires three records per district and city by default, as in Step 1.

### GET /risk-indicators

Calls existing `evaluate_risk` on the fixed `demonstration` fixture. Returns typed
rule definitions, snapshot, counts, observation/source identities, provenance,
review outcomes, reason codes, categories and structured supporting evidence.
Its existing outlier comparison contains scope, peer sample size, median/MAD and
thresholds where available. The response preserves explicit nulls from analytics;
unused optional evidence fields are omitted rather than fabricated.

The example includes six `no_detected_indicators`, two `review_recommended`, one
`insufficient_evidence` and one `invalid_input`. It never emits a fraud verdict,
aggregate fraud score or fraud probability. `aggregate_score=false` and all
existing limitations are preserved. No-indicator output does not establish safety
or authenticity. Missing evidence and invalid data are not fraud evidence.

The risk fixture has **invented apartment coordinates only**, used by the existing
numeric/range validator. No real geographic reference dataset, nearest-amenity
lookup, district boundary inference or distance-based valuation is used. All 34
existing geographic reference coordinates remain unverified and untouched. The
response's `coordinate_based_valuation_supported` flag is false.

GET endpoints reject query parameters and request bodies, including paths,
authorizations, fixtures or other caller-selected data. Their fixed context
identifiers are synthetic fixture labels, not real permission grants. Full
reports are recomputed deterministically from small server-owned fixtures.

## Errors, privacy and provenance

422 example:

    {"detail":{"code":"invalid_request","fields":["area_sqm"]}}

Only known feature names may appear in `fields`; unknown field names, submitted
values, raw bodies, Pydantic messages/context and stack traces are never returned.
Malformed JSON, NaN/Infinity, unknown districts and invalid feature combinations
use the same sanitized validation handler. Cross-field failures may have an empty
field list. Response models are validated inside handlers so schema drift also
fails closed without leaking the invalid response or exception.

503 examples:

    {"detail":{"code":"research_model_unavailable","fields":[]}}
    {"detail":{"code":"research_report_unavailable","fields":[]}}

The validation handler is scoped to the research factory; it does not change
legacy API validation behavior. Mounting the bare router into another application
without this factory is not the supported integration path. No request-body or
exception logging is added. The example server command disables access logs to
avoid logging caller-supplied query values. Authentication, internet publication
and production deployment are not part of this step; loopback opt-in use is the
intended deployment scope.

The statistical/risk fingerprints are the existing analytics fingerprints, not
hashes of the entire HTTP envelope (which adds a coordinate-support flag). Model
provenance likewise identifies the synthetic training dataset. None proves source
permission, property identity, coordinate accuracy or market validity. Future
real-data API work needs a separately reviewed authorization adapter that renews
source permission, exact observation/verification membership and feature-build
eligibility at use time. No such adapter or override is exposed here.

## Safe verification and limitations

No-server, synthetic-only verification from repository root:

    backend/venv/bin/python -B -m unittest backend.tests.test_synthetic_research_api -v

Tests compare the API with existing analytics functions; cover strict validation,
null/zero floors, all three deterministic responses, synthetic provenance,
uncertainty limitations, sanitized errors, nonfinite/nonpositive output rejection,
cache failure/concurrency/lifecycle behavior, OpenAPI response schemas and I/O
isolation. Actual research initialization runs under guards against database,
network, CSV, reference-file and serialized-artifact access. Legacy route behavior
is exercised with mocked model/data/location dependencies, never real datasets.

Full regression verification retains every existing test. Its one legacy
production-file byte-check test runs against a temporary synthetic SQLite stand-in
with both relevant constants patched at runtime; no existing tests are skipped
or edited, and no project databases are opened. All other database fixtures are
temporary and synthetic.

Synthetic metrics, review indicators and estimates are research demonstrations,
not verified rental values. No new dependency is required. Phase 4 Step 5B,
authentication, frontend integration, real-data training, production use and
coordinate-based valuation remain outside scope pending approval.
