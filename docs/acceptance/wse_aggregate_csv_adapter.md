# Step 15 — offline WSE aggregate CSV adapter

Step 16 addendum: [the exact-file resolver](wse_first_real_csv_read.md) now provides
a separate owner-approved real-input inspection entry point. This Step 15 fixture
API/CLI remains fixture-only. No actual file approval was supplied and no real CSV
was read. The historical future-resolver prerequisite below is implemented only at
the local trusted-operator contract level; real evidence/mapping remain unresolved.

Version: **wse-aggregate-csv-1.0.0**. Source identity:
`wse_published_rental_aggregate`, November 2026 index. No network, downloader,
database writer, listing reader, ML integration or automatic API mounting exists.

## What is implemented and what is blocked

`backend/app/ingestion/wse_aggregate_csv.py` validates an explicit local file in a
proposed canonical layout. Tests construct all bytes in temporary directories.
It reuses the existing strict record base, canonical district vocabulary and
deterministic fingerprint utility. It does not alter Step 14's fixture contracts,
legacy CSV import scripts, existing published price indexes or operational provider.

The public file API requires validated metadata and explicit **fixture-read consent**
before filesystem access. `input_kind=real_aggregate` is denied even with that consent.
The CLI is explicitly for constructed fixture files. This is intentional: neither
an evidence string nor the new general permission authenticates a file-specific
real-read approval. A future bounded real-file approval resolver is still needed.
Fixture labeling is a trusted developer/operator assertion, not a content detector
or permission proof; do not relabel a real file to enter this test interface.

No real CSV was read, downloaded or imported. No claim is made that this layout
matches WSE's current downloadable file. The old `import_wse_index.py` assumes a
different mixed Russian rental/sale layout; it was inspected but not executed.
Unsupported headers fail closed instead of guessing sections or skipping rows.

## Proposed canonical layout (not verified upstream schema)

UTF-8, optional BOM, semicolon separator, exact ordered header, no extra columns:

```text
district;segment;currency;median_monthly_rent;rent_period;statistic;sample_count
Avan;all;AMD;123456.00;monthly;median_asking_rent;7
```

The value above is **invented test data**, not a WSE statistic.

- Districts: existing Armenian/Russian aliases plus explicit versioned English
  names for all 12 districts; `Achapnyak`/`Ajapnyak` map to the same canonical district.
  No nearest-center inference; no citywide row misrepresented as a district.
- Segment: `all`, `1`, `2`, `3`, `4_plus`. Currency: exact `AMD` or `USD`.
  Statistic/period are fixed monthly asking-rent medians, never sale price per m².
- Amounts: finite positive plain decimal text, bounded to 12 integer/6 decimal
  digits, retained without binary floating-point conversion or rounding. Published
  currencies remain separate records. No currency conversion, exchange rate or
  implied authenticated CBA provenance is introduced.
- Sample count: positive integer or blank/null. Suppressed prices (`-`, `—`, blank)
  are quarantined, never zero-filled. Unknown counts are not invented.
- Identity: `(district, segment, currency)` within the selected dataset version.
  All duplicates are quarantined, including collisions with a bad-price row.
  Source listing IDs and apartment features cannot enter this schema or trainer.

Metadata requires the version, exact source/license URLs, dataset version, observation
date, publication date **and evidence reference**, explicit evaluation date, CC BY 4.0
scope restricted to published aggregates, fixed attribution/change statement and
expected raw-byte SHA-256. Date ordering is validated. Observation date November 1
does not prove publication date. Fixture publication evidence is invented and labeled;
the real source's separate publication-date evidence remains unresolved.

## Validation, provenance and safety

Consent and metadata failures occur before opening the input. URLs, non-CSV paths,
project `data/` paths, final symlinks, nonregular files, oversized files and content
hash mismatches are refused. Reads are bounded to 1 MB and 1,000 records, opened
read-only with no-follow/nonblocking flags; no output files are written by the adapter.
CLI failures are sanitized and do not echo paths, submitted data or stack traces.

Each line gets an explicit `valid_for_preview` or `quarantined` receipt with sorted
reason codes, safe canonical record and material hash when representable. Malformed
encoding/CSV and unsupported headers fail the file; bad data rows are quarantined.
Reason codes include invalid district/segment/currency/period/statistic/price/count,
suppression, column count and duplicate identity. Unknown raw fields are never copied.
Reports include exact byte hash/size, metadata, row positions, reason counts and a
deterministic report hash. Reordering file bytes changes its provenance hash by design.
`valid_for_preview` is not permission, import eligibility, verification or ML eligibility.

All reports retain `operational_acquisition=DENY`, `import_executed=false`,
`real_training_eligible=false`, `upstream_csv_schema_verified=false` and
`currency_conversion_performed=false`. Aggregate medians cannot establish sample SD,
individual rent distributions, unique apartment identities or real model performance.

## Safe verification

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_wse_aggregate_csv
```

This creates only invented temporary CSVs, exercises the local-file CLI, and deletes
the temporary fixtures. CLI parameters are `--input`, `--approve-fixture-read`,
`--publication-date`, `--publication-date-evidence`, `--evaluated-on`,
`--dataset-version`, `--expected-sha256`. No path defaults or download options exist.
Do not supply project real CSVs or invent real publication/approval metadata.

Verified results: **24/24 focused adapter tests**, **942/942 backend tests**,
**248/248 frontend tests**, **86/86 focused security regressions**, zero skips or
failures. Production build passed. Lint exited successfully with the same ten existing
warnings in `ApartmentMap.jsx` and `PriceIndex.jsx`. Full backend tests used the safe
offline runner's temporary synthetic stand-in for protected ingestion checks;
previously approved existing regression tests may read checked-in geographic
references. The new adapter, CLI and tests do not read them. Evidence logs and hashes
are stored in `step15_evidence/`.

## First authorized real import — prerequisites

1. Owner/reviewer approves separately the published aggregate download and local
   preview purposes using the existing CC BY evidence; authenticates the actual
   listing correspondence separately. Keep listing automation DENY.
2. Implement a trusted, bounded real-file read approval tied to exact source/version,
   acquired-file hash and receipt, purpose, evidence, validity and withdrawal state.
   A CLI flag, hash or synthetic approval alone must not grant that permission.
3. Separately authorize obtaining the one file. Inspect actual header/encoding/sections,
   publication-date evidence, district coverage and suppression; version a reviewed
   source mapping. If the proposed layout differs, fail until that mapping is reviewed.
4. Run an approved no-write preview and review concrete canonical records/exclusions,
   attribution, byte hash and receipt. Do not merge with synthetic data or listing ML.
5. Only after a separate persistence approval, implement a fresh isolated aggregate
   store with transactions, rollback/crash tests, idempotent content receipts and
   append-only corrections. No staging/replay/production databases or migrations.

Exactly one recommended next step: **implement the reviewed, file-specific real
aggregate read-approval resolver**, keeping acquisition and writes disabled. No
actual import, training, weekly collection, deployment or Step 16 began here.
