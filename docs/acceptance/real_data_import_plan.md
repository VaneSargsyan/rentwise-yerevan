# Step 14 — isolated real-data import readiness

This milestone implements a **contract dry run**, not an importer. Public license
evidence is in [the register](real_dataset_license_evidence.md); purpose selection is
in [the comparison](real_dataset_source_comparison.md). Operational acquisition
remains DENY, real training disabled, all 34 real reference coordinates unverified.

## Inspected architecture and compatibility

- `ingestion/wse_import_readiness.py`: immutable-shaped synthetic proposal, hard
  pre-reader denial; license metadata cannot become a permission grant.
- `governance/operational_authorization.py`: trusted positive authority unavailable.
- `datasets/rental_cleaning.py`: exact run/observation/verification membership,
  allowlisted privacy projection, existing AMD normalization and FX provenance.
- `analytics/rental_statistics.py`: one selected synthetic observation per listing,
  sample SD, no real aggregate ingestion. `analytics/rental_ml.py`: strictly synthetic
  training contract; do not change its source flags to admit real rows.
- `scripts/import_wse_index.py` and `scripts/import_yerevanestate_index.py`: legacy
  top-level local file readers/writers, no readiness gate. **Not executed or modified.**
  Their assumed columns are code assumptions, not independently verified CSV schemas.
  Never run them on the newly discovered links or on existing local real files.

## Implemented offline slice

`backend/app/ingestion/dataset_readiness.py`, version
`dataset-import-contract-1.0.0`, is a pure in-memory schema/conformance evaluator.
It cannot open paths/URLs, write stores, register grants or feed ML. The CLI accepts
only two constructed fixture kinds, not a dataset argument. This is preparation for
real integration; constructed rows are tests, not a replacement real-data milestone.

Strict metadata links source identity, dataset/mapping versions, publication date,
observation window, explicit evaluation date, license reference/scope, evidence
reference and attribution. A fabricated evidence string never makes a row eligible.
The contract intentionally cannot validate real-world legal authority. Future trusted
evidence resolution and pre-read access approval require a separate implementation.

Two disjoint record schemas:

| Schema | Canonical mapping / units | Exclusions |
| --- | --- | --- |
| Aggregate | Canonical district, optional room segment, statistic `median_asking_monthly_rent`, positive value, explicit AMD/USD, monthly period, nullable sample count | No listing ID, area, pseudo-observation or apartment-level trainer input. Unknown counts are null, not zero or invented. Sale metrics are rejected. |
| Listing | Source listing ID, observation date, canonical district, explicit long-term/monthly rent, original AMD/USD amount, area in m², nullable rooms/floor/total floors | Unknown currency/period, bad chronology/floors/nonpositive numbers and extra fields rejected. Floor zero remains distinct from missing. No contact/description/coordinates copied. No FX conversion performed or inferred AMD value. |

Version 1 numeric values use bounded finite Python numbers; exact archival decimal
text/rounding and authenticated CBA evidence must be specified before a real listing
adapter. No existing converted AMD amount is processed or converted twice here.
District aliases reuse the source normalizer; external English aliases require a
separately versioned inspected source mapping, not heuristic guesses.

Bounded canonical JSON and CSV support explicit mapping. Duplicate JSON keys,
nonfinite JSON, duplicate CSV headers, ragged CSV, unknown fields and malformed dates
fail closed. Duplicate listing IDs or aggregate district/room keys flag **every**
occurrence. Valid records remain quarantined (`operational_import_disabled`), invalid
records rejected. Missing evidence, license review and incorrect scope have explicit
codes. Invalid raw values are not echoed or hashed. Receipts retain row position and
material hash; report hash is deterministic for exact ordered input and metadata.
Raw acquisition byte SHA-256 and receipt storage belong to a future approved reader;
the preview does not claim to have acquired or hashed any real dataset.

## Proposed bounded import sequence — none executed

1. Owner reviews A's scoped CC BY finding and attribution, approves **one aggregate
   file only**, and authorizes a trusted pre-read adapter/receipt design. Do not
   register listing rights or change the existing deny-only provider generically.
2. Separately implement that source-specific gate. Pin the exact CSV URL from the
   evidence register; require source/period/type/purpose binding before access.
   Respect redirects/host restrictions, size/MIME limits and current evidence.
3. Only after approval, retrieve once into a fresh isolated non-operational area;
   record UTC acquisition time, byte hash, license evidence, actual publication-date
   evidence and source identity. Never invent a publication date from the month.
4. Inspect actual headers/encoding/delimiter/units/missing values and all district
   coverage. Map source rental medians only; reject sale sections. Retain USD/AMD
   as distinct published values with source methodology, no inferred CBA provenance.
5. Preview row receipts, duplicate checks, null suppression, exact mapping/version,
   exclusions, attribution and completeness limitations. Owner reviews concrete
   output before any persistence. No listing-level ML or synthetic fixture merging.
6. A separately approved writer uses a fresh explicit aggregate-only store with
   transactional rollback, idempotent source/version/content receipts and append-only
   correction history. No original staging/replay/production DB migrations.
7. Only after validated read/store boundaries, plan an attributed benchmark view;
   public serving and recurring collection require their own reviewed scopes.

Future tests: actual source headers against a reviewed fixture, redirect/size denial,
scope substitution, evidence freshness, no read before decision, rollback/crash/replay,
correction/version conflicts, attribution retention and aggregate-to-training refusal.
No model, coordinate feature, schedule, database or API changes are included now.

## Verification

Safe preview:

```sh
backend/venv/bin/python -B scripts/preview_dataset_readiness.py --kind all
```

Both examples report quarantine, no import, no conversion and no training eligibility.
Focused tests: 25. Full regression results are in the Step 14 evidence directory.
No requirement status is promoted: source evidence is narrower than real processing
authorization. Exactly one recommended next implementation step: **a separately
approved, source-specific WSE aggregate acquisition gate and bounded CSV dry-run
adapter**, with the current DENY preserved until its access policy is approved.
Do not begin Step 15 automatically.
