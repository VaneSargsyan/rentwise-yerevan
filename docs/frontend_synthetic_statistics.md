# Frontend Step 3 — synthetic district statistics

The existing opt-in `/research-demo/` now includes a separate statistics section.
The estimator, its request fields and result contract are preserved. No backend,
legacy frontend component, database, geographic dataset or proxy target was
changed. No dependencies were installed and no server or external requests were
started during verification.

## API and safe display adaptation

`createResearchClient().districtStatistics({signal})` issues only:

```
GET /api/research/synthetic/district-statistics
Accept: application/json
```

The GET has no body, credentials, query parameters or arbitrary endpoint argument.
It reuses the existing explicit loopback development proxy and request controls:
same origin, no store, no redirect following, cancellation and sanitized errors.
The client allowlist now consists of exactly the synthetic estimate and statistics
endpoints. There is no fallback to legacy or external APIs. Builds still disable
research transport; the development instructions in `frontend_synthetic_estimate.md`
remain unchanged.

`statisticsAdapter.js` validates the complete inspected backend response schema:
synthetic/report-only status, version 1, counts, all nullable numeric metrics,
canonical district identities, unique coverage, known reason codes, unit of
analysis, exact index formula/baseline, ddof=1, quality version, schema metadata and
false operational-access fields actually supplied by the response. Unknown or
malformed fields, real-data claims, unsupported semantics, nonfinite values,
negative/string metrics, duplicate districts and inconsistent counts fail closed.

A nonempty response must contain the twelve canonical district rows. An empty
response can contain twelve empty rows or an empty district list. Neither path
invents district observations. Null metrics remain null and are displayed as
unavailable; a real zero dispersion remains zero. Index values and all rent metrics
come directly from the backend: no new frontend calculation or citywide fallback
is used. Known reason codes receive localized explanations, never raw backend text.

The adapter returns only display counts, rows, city metrics, baseline/minimum-sample
semantics and evaluation time. Internal run IDs, authorization IDs, raw metadata,
backend strings and dataframe fingerprints are not rendered or passed to the
statistics view. Structural response validation is not proof of real permission,
physical-property identity or market representativeness.

## Display and selection

`SyntheticDistrictStatistics` owns its request lifecycle and district selection.
It loads once when mounted with configured research transport, cancels on unmount,
and offers an explicit reload. Generation checks prevent stale successes or errors
from replacing a newer reload, including transports that ignore cancellation.
Language changes and district selection do not request data or change the ML form.
React development StrictMode can start/cancel/restart the initial request normally.

The section includes a persistent translated synthetic warning, with an explicit
statement that the six-row statistics fixture and ML training dataset are separate.
Their dates, samples and calculated indexes must not be interpreted as a common
market snapshot or as verified Yerevan statistics.

Detail cards display counts; mean/median monthly rent (AMD); sample standard
deviation of monthly rent (AMD); mean/median rent per sqm (AMD/m²); sample standard
deviation per sqm; and the district price index. Missing metrics, insufficient
samples, empty responses, loading, transport failures and safe HTTP error categories
have dedicated presentation.

The index definition remains:

```
100 × district median monthly rent per sqm / citywide median per sqm
```

“Citywide” means all included observations in this selected **synthetic fixture**.
The minimum index reporting count is supplied by the response (currently 3); it is
not a market sufficiency threshold. Sample standard deviation uses ddof=1 and stays
unavailable below two observations. The selector does not modify apartment inputs.

An accessible HTML/CSS bar chart shows the server's district indexes and a marker
for baseline 100. Bar-width scaling is presentation only. Missing indexes have no
filled bar and an explicit unavailable label. A real index of zero is not invented
for missing data. Chart buttons and the mobile-friendly selector update only this
statistics view. Accessible descriptions, selected state, explanatory labels and
keyboard focus styles accompany the chart. No remote visualization library, font,
map, image or tile dependency was added.

## Actual invented fixture example

| Synthetic district | Count | Mean rent AMD | Median rent AMD | Sample std AMD | Median AMD/m² | Index |
|---|---:|---:|---:|---:|---:|---:|
| Arabkir | 3 | 200,000 | 200,000 | 100,000 | 3,000 | 75 |
| Kentron | 3 | 300,000 | 300,000 | 60,000 | 5,000 | 125 |

The fixture's citywide median is 4,000 AMD/m². The other ten districts have zero
observations and unavailable metrics/indexes. These numbers are invented test data.
The checked-in frontend fixture was generated from the existing synthetic backend
statistics function and response schema, not a real dataset or published index.

## Localization and verification

Armenian remains the default. HY/EN/RU translation parity covers the new section,
all district labels, metrics, units, index/baseline explanation, ddof convention,
loading/empty/error/insufficient-data messages, synthetic warnings and chart
accessibility. AMD values, counts and evaluation time are locale-formatted; the
snapshot time explicitly uses UTC. Existing estimation translations remain intact.

Verification results:

- **56/56 frontend tests passed**, preserving the prior 30 tests and adding 26.
- **40/40 relevant backend tests passed**: synthetic research API and rental
  statistics suites. No backend production changes were needed.
- Frontend build passed with separate legacy/research entry points.
- Lint passed with the same **10 pre-existing warnings** in untouched legacy map
  and index components; no new warnings.
- Compiled research bundle tests preserve isolation from legacy endpoints, real
  maps, external fonts and coordinate/risk APIs.

Tests cover strict adaptation, numeric/null handling, all districts, correct units,
indexes and baseline, zero/insufficient/empty data, safe errors, cancellation,
stale-result protection, privacy, localization and ML/statistics separation.
The shared test loader compiles nested React components in memory using existing
Vite tooling; no DOM/browser/server or additional test dependencies are required.
These are lifecycle and server-rendered markup tests, not a new manual browser or
visual acceptance pass. The previous manual estimator check does not independently
verify this new section. Responsive styling is provided at 800px/480px breakpoints;
manual browser, keyboard and mobile checks remain a follow-up local acceptance task.
The full backend regression suite was not rerun; relevant contract/calculation
tests were selected. No project databases or external APIs were accessed.

Safe offline verification from repository root:

```sh
npm --prefix frontend test
```

Other checks:

```sh
npm --prefix frontend run build
npm --prefix frontend run lint
backend/venv/bin/python -B -m unittest backend.tests.test_synthetic_research_api backend.tests.test_rental_statistics -q
```

No risk indicators, geographic valuation UI, real-data integration or production
deployment is included. Real-data authorization and verified geography remain
unavailable. Stop at Frontend Step 3.
