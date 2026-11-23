# Frontend Step 5 — synthetic coordinate valuation

The isolated `/research-demo/` contains a fourth independent panel:
`SyntheticCoordinateValuation.jsx`. It has its own form, preset selection and
request lifecycle. No values are read from the existing estimator, statistics or
risk panels. Their datasets are not interchangeable, and their selections/results
are never cross-compared. Legacy application components and backend production
code are unchanged. No dependency, real map, external asset or production workflow
was added. No HTTP development server or real browser was started in this step.

## Inspected contracts and approved scope

Inspected sources:

- `backend/app/research.py`, the opt-in factory and validation handler.
- `backend/app/api/coordinate_contracts.py` and `coordinate_research.py`.
- `backend/app/analytics/coordinate_valuation.py`.
- `backend/app/datasets/coordinate_features.py` and
  `synthetic_coordinate_valuation.py`.
- `backend/tests/test_coordinate_valuation.py` and
  `scripts/preview_coordinate_valuation.py`.
- `docs/phase5_coordinate_valuation.md` and the existing frontend architecture.

There is **no authoritative public preset/polygon catalog endpoint**. The frontend
therefore provides a constrained, documented selection from existing explicitly
invented fixture/test/CLI examples. `coordinatePresets.js` cites those sources.
This is a curated demonstration list, not a new claim of geographic authority,
a copy of polygon geometry, or a substitute for backend provenance. No private
verification object or polygon ring is copied to the frontend. Arbitrary typed
coordinates, real Yerevan map clicks, geolocation and district-center substitution
are unsupported. The UI does not draw polygons, schematic maps or travel routes.

## Documented examples

The first seven pairs are exactly the `POINTS` entries in the existing synthetic
coordinate fixture. The last is the explicit negative example in the existing
offline CLI, deliberately absent from the server registry.

| Frontend preset | Latitude | Longitude | Expected default-fixture behavior |
|---|---:|---:|---|
| Interior | 10.5 | 20.5 | Invented alpha district, synthetic estimate |
| University reference point | 12.5 | 20.5 | Invented alpha district, synthetic estimate |
| Beta interior | 10.5 | 25 | Invented beta district, synthetic estimate |
| Disconnected component | 16.5 | 20.5 | Invented alpha district, synthetic estimate |
| Shared boundary | 10.5 | 24 | Ambiguous boundary; no district/estimate |
| Polygon hole | 11.5 | 21.5 | Outside coverage; no district/estimate |
| Outside | 15 | 25 | Outside coverage; no district/estimate |
| Missing provenance (negative example) | 10.7 | 20.7 | Insufficient evidence; no estimate |

No example is a real Yerevan location or an independently verified real point.
A documented preset does not guarantee eligibility: withdrawn/stale dependencies
can block any result. Overlap and small-sample variants are existing backend test
fixtures, not public request parameters; they are tested without adding a UI
switch that changes backend geometry. New presets require an explicit source and
contract review. A future public geometry catalog remains a separate backend
requirement before any interactive schematic/map could be considered.

## Actual request and frontend subset

Endpoint:

```
POST /api/research/synthetic/coordinate-valuation
Content-Type: application/json
```

The public backend schema requires latitude, longitude and area. Rooms, floor and
total floors are nullable optional integers. It additionally accepts optional
`asking_monthly_rent_amd`; that workflow is deliberately not exposed in this step.
The frontend sends only this six-field subset:

```json
{
  "latitude": 10.5,
  "longitude": 20.5,
  "area_sqm": 60,
  "rooms": 2,
  "floor": 0,
  "total_floors": 9
}
```

The backend coordinate contract is WGS84 / EPSG:4326, explicit latitude/longitude
order. Public requests do not contain CRS, axis-order declarations, district,
condition, provenance, evidence IDs, permission, operational flags or authorization
records. The server alone binds coordinates to its existing synthetic registry.
The client never generates or forges that evidence.

The request builder accepts a known preset ID and obtains the exact pair from its
curated example list; raw caller latitude/longitude cannot override that choice.
Unknown/missing presets fail before any request. It reuses existing apartment
bounds: finite area 15–350 sqm; optional rooms 1–10; floor 0–40; total floors 1–40;
integer counts and floor ≤ total floors when both are known. The reused numeric
validator's fixed district argument is only a structural validation seam, matching
the backend approach: it is never sent or used to infer a district. Empty optional
fields become null; ground floor 0 remains distinct.

The research client allowlist now includes exactly four existing research
endpoints. It uses a fixed relative URL, explicit JSON POST, no query parameters,
no cookies/referrers, no-store caching, no redirects and no legacy fallback. The
same explicitly configured loopback development proxy is unchanged. Builds keep
research transport disabled. No CORS or production hosting changes were made.

## Actual response and safe display mapping

The backend response contains:

- Schema/input kind, typed outcome, synthetic district and model category.
- Optional `estimate`: positive AMD amount, model/schema versions, synthetic
  training provenance, missing features, unavailable uncertainty and grouped
  evaluation metadata.
- Optional `geographic_context`: three distance features, explicit availability,
  units/method/radius/rounding, coordinate/boundary/reference verification status,
  unassessed value tier and ontology/feature versions.
- Optional coordinate-cohort district statistics, optional asking-price
  comparison, dependency versions/hashes/evaluation time, reasons and limitations.
- `synthetic_coordinate_demo=true` and four explicit false safety flags.

The adapter validates expected fields and versioned semantics, all four false
flags, synthetic provenance, positive finite prices, missing-feature consistency,
known district/model mappings, ddof conventions and dependency hash shapes. It
checks that classified success has compatible context/statistics and the expected
successful reason set. Boundary/outside/hole/missing-provenance examples cannot be
silently promoted to a success. All non-estimate outcomes withhold prices; a
refusal containing a smuggled estimate/district is rejected. Overlap,
unsupported/invalid geometry, insufficient evidence, blocked dependencies and
insufficient data remain explicit outcomes, not transport success claims.

The display DTO removes hashes, internal identities, raw reference names/IDs,
model-category aliases, evaluation scores and raw reason strings. Known reason
codes map to translated explanations; other machine reason codes receive a generic
unavailable/incompatible dependency explanation while preserving the refusal
outcome. It does not reinterpret a denied result as eligible. The backend's public
response contract is unchanged; metadata still arrives over that existing API
and is discarded before display. Structural checks are not independent permission
or geographic verification.

The returned four flags are required and validated as false:

```
operational_authorization=false
real_data_eligible=false
coordinate_valuation_enabled=false
verified_fair_market_rent=false
```

These are actual backend fields for this endpoint, unlike the absent operational
flags on the original estimate endpoint. `synthetic_coordinate_demo=true` is not
operational activation. No such flags or claims are sent in a request.

## Three distinct result areas

1. **Validation outcome:** the actual supported/refused outcome, translated
   reasons and geographic-evidence availability. No district is guessed for a
   boundary, hole, outside point or missing provenance.
2. **Model-based price:** only the existing district-resolved model estimate,
   selected model/version, missing features and unavailable uncertainty.
3. **Geographic context:** synthetic fixture evidence status and returned distances,
   explicitly outside the trained feature schema. Haversine uses radius 6371 km,
   straight-line kilometers and three decimal places; it is not walking, driving
   or transit distance/time. Geographic statuses mean fixture-only checks, never
   independent real-world accuracy. The ontology tier remains unassessed; no
   price premiums or distance thresholds are invented.

When supported, district summary values shown beneath the result belong only to
this coordinate cohort: count, median AMD/m², sample standard deviation (ddof=1)
and index. They are not copied from the separate statistics panel. Nulls stay
unavailable, not zero. Index baseline 100 refers to this coordinate fixture's
citywide median, not another panel's snapshot. Synthetic validation scores and
real-world accuracy percentages are not displayed. Original asking-price
comparison is null for this UI's requests and an unsolicited nonnull comparison
is rejected. No new confidence intervals, fraud/risk scores or rent calculations
are added.

The default interior example returns **220,530.51 AMD**, linear regression,
`synthetic-research-1.0.0`, from the independent coordinate cohort. The returned
context distances are 0 km (invented metro), 222.39 km (invented university) and
38.978 km (invented center). Those deliberately invented extents are not realistic
Yerevan urban coverage or market evidence. The backend cohort has 96 prepared
synthetic observations; its grouped validation does not establish spatial or
real-world predictive accuracy.

## State, localization and accessibility

`coordinateController.js` reuses the estimate lifecycle with a separate request
builder/client adapter. Each instance has its own generation and AbortController.
Editing a preset/input, submitting again or unmounting cancels obsolete work.
Generation checks defeat late successes/errors even if the transport ignores
AbortSignal. A new request, invalid input or failure clears old price results.
There is no automatic submit on mount and no cached-client result reuse. Backend
eligibility is rechecked by the existing service on each request and cache use.

Armenian remains the initial language. HY/EN/RU parity covers presets, input
labels, errors, all outcomes, evidence status, unavailable data, methodology and
synthetic-only restrictions. AMD and readonly coordinates use locale-aware number
formatting. Proper system identifiers such as EPSG:4326 and version strings stay
literal. Controls have native labels, keyboard focus, distinct IDs, required-area
semantics and live result/error announcements. Scoped CSS collapses the independent
two-column form/result layout below 900px and retains the existing mobile styles.
No external assets or dependencies were added.

## Verification

- **129/129 frontend tests passed:** existing 92 plus 37 new coordinate tests.
- **61/61 relevant backend tests passed:** coordinate valuation and original
  synthetic research API contracts.
- Production build passed.
- Lint passed with the same **10 pre-existing legacy warnings**, none new.
- Compiled research bundle tests preserve isolation from legacy modules/APIs,
  Leaflet, OpenStreetMap, external fonts and map-provider requests.

Test fixtures were generated from actual in-process API/service responses using
only existing synthetic data, including registered points, the CLI negative
example, missing floor, overlap, small sample and denied dependencies. No project
database, real observations, unverified geographic files, network or serialized
model was accessed. New tests cover exact POST/payload allowlists, all presets,
refusal cases, null metrics, strict response validation, false flags, missing
provenance, no stale price fallback, cancellation, multilingual formatting, privacy
and cross-dataset isolation. The shared client/estimator regressions remain covered.
The full backend suite was not rerun. No manual browser verification was performed.
Tests render React markup and exercise lifecycle logic in memory; they are not a
real DOM/keyboard/responsive visual acceptance pass.

## Manual local verification (not executed here)

If needed, explicitly start the isolated research backend and frontend in separate
terminals from repository root:

```sh
backend/venv/bin/python -B -m uvicorn backend.app.research:create_research_app --factory --host 127.0.0.1 --port 8001 --no-access-log
```

```sh
RENTWISE_RESEARCH_TARGET=http://127.0.0.1:8001 npm --prefix frontend run dev -- --port 5173 --strictPort
```

1. Open `http://127.0.0.1:5173/research-demo/`. Confirm Armenian and the independent
   coordinate demonstration warning. No coordinate request should fire on mount.
2. Submit the interior preset with default characteristics. Check separate status,
   estimate, context, unavailable uncertainty and false-flag safety copy.
3. Select boundary, hole, outside and missing provenance in turn; submit each and
   confirm the old price disappears with no replacement estimate.
4. Try beta/disconnected points and blank floor versus floor 0. Confirm no other
   panel's form, selections or results change.
5. Switch HY/EN/RU; check labels, coordinate/currency formatting and limitations.
   Test keyboard controls, mobile layout and a temporarily unavailable backend.
6. Inspect Network: only the four existing research endpoints are permitted; the
   coordinate POST has six flat fields and no provenance, district or flags.
   There must be no external map/font/tile or legacy API requests.

Safe offline verification:

```sh
npm --prefix frontend test
```

Other checks:

```sh
npm --prefix frontend run build
npm --prefix frontend run lint
backend/venv/bin/python -B -m unittest backend.tests.test_coordinate_valuation backend.tests.test_synthetic_research_api -q
```

Remaining blockers include a genuine public geometry/preset catalog for any later
schematic, real source permissions, approved Yerevan boundaries, independently
verified apartment/reference coordinates, representative training data, real-world
spatial/temporal validation and uncertainty calibration. None is inferred from
passing synthetic tests. Stop after Frontend Step 5: no real maps, ingestion,
production deployment or broader redesign.
