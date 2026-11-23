# Phase 1: WSE ingestion and validation

> Current behavior: external WSE/CBA acquisition is now deny-only, including live dry-runs. Fixture parsing remains available. Historical live commands below no longer fetch. See [operational pre-fetch integration](operational_authorization_prefetch_integration.md).


Assignment 18 remains the specification. This phase acquires and validates active,
long-term Yerevan apartments only. It does not train models, compute market indexes,
change the frontend, schedule jobs, deactivate inventory, or implement the ontology.

## Review commands

Run from the repository root using the existing backend environment:

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_wse_ingestion -v
backend/venv/bin/python -B scripts/ingest_wse.py --fixture backend/tests/fixtures/wse/synthetic_properties.json
backend/venv/bin/python -B -m unittest discover -s backend/tests -v
git diff -- backend/app/db/listing_repository.py README.md
git status --short
```

The checked-in fixture contains **synthetic test cases**, not acquired listings.
No test scenario or mocked exchange rate is evidence about the real market.
Its repeatable dry-run result is: 11 total, 1 excluded, 10 selected, 1 accepted,
1 rejected, 8 quarantined; 1 extra repeated source ID and 2 possible duplicate
property records. Duplicate diagnostics overlap outcome counts. Reasons may overlap.
The fixture intentionally has no capture timestamp or real CBA rate: the CLI leaves
`observed_at` null and quarantines USD rather than inventing missing evidence.

Dry-run is the default and never opens SQLite, initializes schema, or saves source
responses. `--db` alone does not enable writes. A live dry-run uses:

```sh
backend/venv/bin/python -B scripts/ingest_wse.py
```

Live mode performs one WSE GET plus bounded retries on transient failures and one
CBA lookup if selected USD records require conversion. It does not save raw API
data. Connect/read timeouts are 10/45 seconds for WSE and 10/30 for CBA. Retries
are limited to two, with backoff and server Retry-After support. JSON/schema errors
and ordinary non-retryable HTTP errors fail with sanitized messages.

## Explicit staging writes only

No production migration or import is authorized. The write repository blocks both
the production database path and aliases resolving to the same file. Imports never
delete records or mark absent listings inactive. A future production workflow needs
separate review and authorization.

For a later staging review only, initialize an explicitly chosen disposable database
with `initialize_database(staging_path)`, then invoke `--commit --db STAGING_PATH`.
The database must already exist and contain the existing listings table. A fixture
commit additionally requires an **evidenced** `--observed-at` capture timestamp with
timezone; never use a made-up timestamp or filesystem mtime. Do not commit the
synthetic fixture as real source data.

Schema migration and all imported records share one transaction. On failure, all
changes roll back. Successful runs record the actual database import time separately
from the source observation timestamp. Failed runs do not leave partial history;
their failure is reported by the command. Scheduling/failure-history persistence is
future work.

## Source contract and provenance

Filtering is exact: `transaction_type=rent`, `property_type=apartment`,
`city=Ереван`, `status=active`. WSE uses a top-level array; other envelopes fail
closed instead of guessing pagination semantics. A read-only implementation check
returned 2,373 total and 1,073 selected records; counts are observations, not constants.
IDs were integers. For 113 USD records, `price_usd` equaled `price`; its broader
semantics remain undocumented, so it is ignored.

Source is `wse`; the existing repository stores IDs as `wse:<source integer ID>`.
Original source IDs are also explicitly recorded in provenance/review tables.
`source_url` is null because a public listing URL pattern has not been verified.
No URL is fabricated from `url_slug`. Actual live retrieval time is used for
`collected_at` and initial first/last seen; API `created_at` is not substituted.
Upserts preserve existing first-seen, verification status, and usage permission.
New listings remain `pending` / `unknown`. Positive educational-use correspondence
is not automatically treated as individual verification or training permission.
An older replay cannot overwrite a newer stored listing.

## Exchange rates

Authority: [Central Bank of Armenia retrieval documentation](https://www.cba.am/en/exchange-rates-retrieval).
The client sends the documented `ExchangeRatesByDateByISO` SOAP request to
`https://api.cba.am/exchangerates.asmx` for USD on the observation's UTC calendar date.
It reads `CurrentDate`, `ISO`, `Amount`, and `Rate`, including XML namespaces.

Formula: `AMD = original USD amount × CBA Rate / CBA Amount`, using Decimal and
rounding to two decimal places. `Rate` and `Amount` must be finite, positive and
no greater than 1e9 (defensive numeric bound). Future rates and rates more than
seven calendar days before observation are refused. The returned actual effective
date is retained, including non-working-day carry-forward; no future rate is used.
AMD prices need no FX rate and retain null FX metadata.

Each accepted observation retains original price/currency, rate/unit, effective
date, authority URL and run identity. Live CBA failures quarantine USD records while
allowing AMD validation to continue. Offline replay never fetches a rate: provide
an actual CBA XML response with `--rate-fixture CBA_XML` and its corresponding
evidenced observation time. Locally supplied XML is caller-provided evidence, not
cryptographically authenticated. Unit tests use clearly mocked rates only.

## District mapping

| WSE Russian | Canonical Armenian |
|---|---|
| Аван | Ավան |
| Арабкир | Արաբկիր |
| Ачапняк | Աջափնյակ |
| Давташен | Դավթաշեն |
| Канакер-Зейтун | Քանաքեռ-Զեյթուն |
| Кентрон | Կենտրոն |
| Малатия-Себастия | Մալաթիա-Սեբաստիա |
| Нор Норк | Նոր Նորք |
| Норк-Мараш | Նորք-Մարաշ |
| Нубарашен | Նուբարաշեն |
| Шенгавит | Շենգավիթ |
| Эребуни | Էրեբունի |

Whitespace is normalized; canonical Armenian input is also supported. Unknown names
are quarantined. Nubarashen remains supported even with no source inventory.
Existing published-index English names are untouched.

## Quality outcomes

Every selected occurrence has exactly one primary outcome:

- **Rejected:** missing/invalid IDs or required numbers, booleans as numbers,
  non-finite/overflow values, fractional integer fields, nonpositive price/area/
  rooms/total floors, or impossible global coordinates.
- **Quarantined:** structurally readable but suspicious fields, unknown district,
  unsupported currency, missing CBA evidence, or duplicates.
- **Accepted:** passes this phase's structural and review rules. This is neither
  human verification nor permission to train.

Version 1 default review thresholds: area 15–350 m², rooms at most 10, floors
0 through total floors with at most 40 total floors, rent 30,000–3,000,000 AMD/month,
and rent per m² 500–30,000 AMD. Outside these bounds means review, not fraud.
The broad latitude 40.00–40.35 / longitude 44.35–44.70 envelope is a plausibility
check, not a municipal boundary or district verification. Policy thresholds are
configurable through `QualityPolicy` in Python and included in run summaries.

Repeated IDs quarantine **every occurrence**, even identical ones, rather than
arbitrarily choosing a winner. Different source IDs with equal district, area,
rooms, floor, total floors, and coordinates rounded to four decimals are flagged
as possible duplicates. Related IDs are retained. This is a conservative within-run
heuristic, not a determination that two properties are identical. Cross-run fuzzy
duplicate matching and boundary polygons remain future work.

## Additive schema

The existing `listings` columns are unchanged. Four supporting tables are created
only by an explicit staging commit:

| Table | Purpose |
|---|---|
| `ingestion_schema_versions` | Versioned additive migration bookkeeping |
| `ingestion_runs` | Run ID, source, import/observation times, origin, sanitized fingerprint, counts/policy, completion status |
| `listing_provenance` | Accepted listing/run references, original source ID/price/currency, CBA conversion evidence |
| `listing_review_items` | Rejected/quarantined source IDs, allowlisted fields, reasons, related IDs, pending review status |

Rejected and quarantined items never enter `listings`. Review items need no valid
listing FK, allowing missing districts and invalid measurements to be retained
without weakening the existing listings validator. Provenance retains per-run
observations; no history is deleted. `completeness_verified` is always false in
Phase 1: a valid array alone does not prove full inventory or justify deactivation.
The fingerprint is over sanitized selected observations, not raw source bytes.

## Privacy

No raw source responses are saved. Only normalized ID, district, area, rooms, floors,
coordinates, rent, source, null URL, observed timestamp, and currency provenance
enter persistence. Contact names/numbers, WhatsApp, Telegram, agent objects, titles,
descriptions, street/address text, images, features, and arbitrary source strings
are excluded. Invalid raw strings are replaced by fixed reason codes, not copied
into reports. Reports contain counts and fixed policy metadata. Fixtures/reports
from real source observations should remain local and outside version control.

## Tests and known baseline failures

Tests require no network. They exercise the client, filters, all districts, mocked
CBA conversion and dates, missing/invalid numbers, suspicion rules, duplicates,
privacy, original repository compatibility, staging upserts/provenance/review,
rollback including migrations, older replay prevention, production write blocking,
and dry-run safety with SQLite/network access made to raise immediately.

Four **pre-existing** errors remain in `backend/tests/test_price_index.py`:
`test_empty_dataset`, `test_invalid_values`, `test_single_listing`, and
`test_valid_statistics`. They pass listing-level CSV columns to a service that now
expects published-index columns (`apartment_type`, `rent_amd_month`, `source`,
`reference_date`, `data_type`). Their expectations and the market-index service
are unchanged. System Python lacks Pandas; use `backend/venv/bin/python`.

## Assignment 18 continuation

Implementation verification: 21 Phase 1 tests pass. Full backend discovery runs
31 tests: 27 pass and the same four pre-existing price-index errors remain.
The local synthetic fixture dry-run matches the counts documented above.

Stable district/property IDs and coordinates support later RDF/OWL entities,
SPARQL, metro/center/university distances, and documented value tiers. Provenance
and review reasons support explainable outliers. Future indexes must use approved
listing observations and calculate mean/median/standard deviation with sample
counts; published aggregates are not a substitute for distributions. Future ML
must enforce verification and usage permission and avoid legacy-data leakage.
Weekly orchestration must verify snapshot completeness before safe deactivation,
persist failure history, and expose review resolution. Final valuation REST endpoints
still need coordinate-based estimates, neighborhood statistics, standard deviation,
and explainable assessments. None of these later phases is claimed complete here.
