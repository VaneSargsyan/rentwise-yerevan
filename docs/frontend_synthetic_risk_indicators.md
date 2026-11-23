# Frontend Step 4 — explainable synthetic review indicators

The isolated `/research-demo/` now contains a third independent panel,
`SyntheticRiskIndicators.jsx`. The existing estimator, district statistics,
legacy application and production backend are unchanged. No coordinates, real
listings, private contact data, real databases, model artifacts or external APIs
are accessed by this integration. No servers or browser sessions were started.

## Actual API contract

```
GET /api/research/synthetic/risk-indicators
Accept: application/json
```

This is a collection endpoint. It accepts no apartment form body, listing ID,
query/filter parameters or caller-supplied authorization. The client uses a fixed
relative URL, no body/query, credentials omitted, no-store caching, same-origin
mode and redirects refused. The existing explicitly configured loopback Vite
proxy is reused. There is no legacy or external fallback. The research client
allowlist contains only estimate, district-statistics and risk-indicators.
Production-built research transport remains disabled.

The response contains:

- `rules`: version, minimum peers, robust-score threshold, observation freshness
  and maximum exchange-rate evidence age.
- `snapshot`, input/result/reference counts, exclusion counts and outcome counts.
- `results`: synthetic source/listing/observation identities, district, original
  currency evidence, outcome, structured signals, optional price comparison and
  reason codes.
- Versioned semantics/limitations and explicit false real-data, file, database,
  network and currency-conversion flags.

The existing endpoint serializes sparse signal evidence with
`response_model_exclude_unset=True`. The adapter supports the actual optional
schema rather than requiring fields that were not returned.

HTTP 422 rejects unsupported body/query input; HTTP 503 indicates unavailable
research reporting. These, network failures, malformed JSON, unexpected response
shapes and other HTTP failures become controlled translated UI categories. Raw
backend errors, submitted values or stack traces are not rendered.

## Adaptation, privacy and supported indicators

`riskAdapter.js` validates the synthetic-only envelope, version 1 rules, count
consistency, exact selected run/authorization membership, unique observations,
known signal codes/categories/effects, evidence shapes, numeric types, hashes,
comparison scope and false access/aggregate-score semantics. Unknown or future
signals require an explicit adapter/vocabulary review. There is no silent generic
presentation of arbitrary backend text. Classified prices require sufficient
peers and positive MAD/scale; classification reasons and duplicated signal/price
evidence must agree. Classification is not recalculated from rounded values.

The display DTO deliberately removes source/listing/observation/run/authorization
IDs, hashes, raw provenance, reference URLs and geographic coordinate values.
The API still returns those fields over its existing HTTP contract; frontend
privacy here means they are discarded before display, not that the server's
response contract was changed. Local ordinal labels such as “Synthetic example
8” identify rows only within the currently returned collection. They are not
property IDs, source listing numbers or durable identifiers.

Known version 1 signals receive translated labels and explanations:

- Statistical high/low price deviations, using the actual returned MAD evidence.
- Unavailable price comparison from insufficient district peers or zero MAD.
- Invalid numeric values and values outside existing quality-policy bounds.
- Repeated observation/listing identities, without claiming identical properties.
- Missing or conflicting floors, district or other structured metadata.
- Missing, inconsistent or stale currency evidence; no new conversion occurs.
- Missing/invalid geographic evidence; no coordinates, map or valuation is shown.
- Invalid, future or stale timestamps; no property-availability inference is made.

Categories stay separate: `statistical_price_anomaly`, `data_quality`,
`evidence_gap`. Backend effects (`review`, `invalid`, `missing`) and outcomes are
translated rather than converted into a new severity scale. Review cards use
restrained amber emphasis, missing evidence muted blue and invalid data neutral
styling. Text accompanies all color distinctions. There is no aggregate fraud
score, probability, confidence percentage, advertiser accusation or predatory
pricing label. “No detected indicators” explicitly does not prove safety.

The response does not contain a normalized monthly asking-rent field. The panel
therefore labels `currency_provenance.original_price` as the **recorded original
amount**, with its original AMD/USD currency when present. It does not rename it
as verified normalized rent, convert USD, or reconstruct monthly rent from other
fields. Missing currency evidence remains unavailable.

## Method and default synthetic example results

The existing server uses same-district leave-one-out MAD comparisons:

```
score = (target AMD per sqm − peer median) / (1.4826 × peer MAD)
```

The returned defaults are 5 minimum peers and absolute score threshold 3.5.
Scores are dimensionless deviations, not percentages, confidence, risk
probabilities or fraud scores. The panel displays the response's target price
per sqm, peer count, median, MAD, robust scale, score and lower/upper thresholds.
No frontend statistical algorithm, new cutoff or citywide substitution is added.
Zero MAD and inadequate samples remain unclassifiable. Nulls are never rendered
as zero; actual numeric zero evidence remains zero.

The current separate invented fixture returns ten rows:

| Outcome | Count |
|---|---:|
| No detected indicators | 6 |
| Review recommended | 2 |
| Insufficient evidence | 1 |
| Invalid input | 1 |

The high example records 600,000 AMD and 12,000 AMD/m². Its seven district peers
have median 4,000 AMD/m², MAD 200 AMD/m² and robust scale 296.52 AMD/m². Returned
score: 26.97963; upper threshold: 5,037.82 AMD/m².

The low example records 50,000 AMD and 1,000 AMD/m², with score −10.454607 against
seven district peers. Another example lacks district peers; another has area 0
and is a data-quality issue with no supported price comparison. None of these
outcomes establishes fraud. The frontend test fixture was generated from the
existing synthetic backend function/schema and is not bundled as a runtime data
fallback.

## Component state and dataset independence

The panel has independent request, reload and example-selection state. Its
controller reuses the existing cancellation/generation lifecycle through a
risk-only method adapter; it does not call the statistics endpoint. An obsolete
success/error cannot overwrite a newer request, including transports that ignore
AbortSignal. Unmount cancels requests and blocks late updates. React development
StrictMode can cancel/restart the initial GET. Changing language or selecting an
example does not issue a new request or modify the apartment form.

A persistent HY/EN/RU notice explains that the risk fixture is independent of ML
training, district statistics and coordinate research. These results neither
analyze the entered apartment nor validate its estimate. No cross-dataset
comparison or automatic form submission is performed.

## Accessibility and localization

Armenian remains the default. Every indicator label, explanation, category,
effect, outcome, evidence label, missing-evidence message, methodology, disclaimer,
loading/error/empty state and selector label is translated into HY/EN/RU with key
parity. Versioned categorical codes are never rendered as user-facing messages.
Currency, amounts, peer counts and scores use locale-aware formatting; no percent
sign is added to a score. Technical currency codes and formula constants retain
their standard meaning.

The panel provides a labeled native selector, semantic summary/detail lists,
indicator articles, visible focus, live loading/error announcements and text
status labels. Styling is scoped to the existing system-font demo and adapts at
800px/480px. No charting dependency, external font, map, image or tile is added.

## Tests and results

- **92/92 frontend tests passed**: all 56 existing tests and 36 new risk tests.
- **66/66 relevant backend tests passed**: research API, rental risk and outliers.
- Frontend production build passed.
- Lint passed with the same **10 pre-existing legacy warnings**, no new warnings.
- Compiled research bundle checks continue to exclude legacy APIs/modules,
  external fonts/maps and coordinate valuation.

Tests cover actual endpoint/method, full fixture adaptation, code/category
explanations, numerical evidence and units, null/missing/empty outcomes, malformed
JSON/shapes, error mapping, privacy, exact run membership, no fraud accusations,
no cross-dataset coupling, cancellations, stale updates, localization and zero
MAD/inconsistent evidence rejection. Network calls are mocked and React views
are server-rendered in memory. Backend contract tests use synthetic fixtures and
FastAPI TestClient; project databases and real datasets are not accessed.

These checks are not a live-browser, keyboard or visual-layout acceptance pass
for this new section. The full backend regression suite was not rerun. Remaining
limitations include trusted synthetic assertions, unverified real geography,
missing real-data authorization and no real-world calibration. No new research
or operational authorization is created by the UI.

## Manual local verification

If not already running, start the isolated factory and frontend explicitly in
separate terminals from the repository root:

```sh
backend/venv/bin/python -B -m uvicorn backend.app.research:create_research_app --factory --host 127.0.0.1 --port 8001 --no-access-log
```

```sh
RENTWISE_RESEARCH_TARGET=http://127.0.0.1:8001 npm --prefix frontend run dev -- --port 5173 --strictPort
```

1. Open `http://127.0.0.1:5173/research-demo/`; confirm Armenian and the independent
   synthetic-data/disclaimer copy.
2. Inspect Network: the risk request is a bodyless GET without query parameters.
   No legacy, external map/font or coordinate API requests should appear.
3. Confirm outcome counts 6/2/1/1. The default selection shows high-price review
   evidence; in the current order examples 8/9 show high/low price, 10 insufficient
   peers, 2 invalid area, and 1 no detected indicators. These numbers are local
   row ordinals, not backend listing IDs.
4. Switch HY/EN/RU; check labels, amounts, score formatting, methodology and
   disclaimer. Scores must not have percent signs.
5. Change example selection; confirm apartment form and statistics selection stay
   unchanged. Review cards must not declare fraud.
6. Check mobile layout and keyboard focus. Temporarily stop the research server
   and reload the indicators; verify a translated error and successful recovery.

The manual commands above were documented, not executed during implementation.
Safe offline verification:

```sh
npm --prefix frontend test
```

Additional checks:

```sh
npm --prefix frontend run build
npm --prefix frontend run lint
backend/venv/bin/python -B -m unittest backend.tests.test_synthetic_research_api backend.tests.test_rental_risk backend.tests.test_rental_outliers -q
```

Stop at Frontend Step 4. No coordinate UI, map integration, real ingestion or
production deployment is included.
