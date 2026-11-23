# Phase 4 Step 1: synthetic neighborhood rental statistics

This implementation produces descriptive statistics from invented, in-memory
fixtures only. It performs no database or network access, currency conversion,
CSV export, or governance writes. It does not establish real-data readiness or
estimate fair-market rent. Pandas is already a project dependency; no dependency
or environment changes are required.

## Contract and snapshot

`backend.app.analytics.rental_statistics.summarize_rentals` is a reusable pure
Pandas transformation. Its explicit run ID, authorization label and UTC evaluation
time select a synthetic snapshot. These labels are not evidence of governance
approval. Only rows marked `is_synthetic=True` with source `synthetic` and matching
synthetic listing identities are admitted. The CLI only accepts built-in fixtures;
it has no database, file-input or output-path option.

The Phase 2 extraction, cleaning and geographic enrichment contracts and Phase 3
bridge were reviewed. This module reuses canonical district normalization and the
existing ingestion QualityPolicy. It does not provide a real-data adapter or
replace permission, verification or feature-authorization checks. Any future
real-data adapter requires separate review and must use the existing permission-
gated extraction and renewed eligibility checks. The older published-data index
service is unchanged. Geographic references are not used in these calculations;
all 34 reference coordinates remain unverified.

One eligible observation per source listing is required within the selected run
and authorization, observed no later than the evaluation time. Rows from other
contexts are excluded first. All duplicate observation IDs or listing IDs within
the selected context are excluded, including identical duplicate rows. There is
no implicit latest/first selection or fallback from an invalid duplicate. Callers
must explicitly select the intended snapshot upstream. Different source listing
IDs can describe the same physical apartment; this step cannot detect or merge
such properties. Counts refer to listing observations, not unique apartments.

## Statistics and exclusions

For each of the 12 canonical Armenian district names, the report includes count,
mean, median, minimum, maximum and sample standard deviation for monthly rent in
AMD and monthly AMD per square meter. Standard deviation uses Pandas `ddof=1`
(the n-1 denominator); a singleton has null standard deviation. Empty districts
have count zero and null metrics. District aliases normalize through the existing
ingestion mapping.

For each included observation i, p_i = normalized monthly AMD rent / area in sqm.
The city baseline B is the median of p_i across all included observations in the
selected snapshot. The district index is:

    100 * median(p_i in district) / B

The baseline is observation-weighted, not the mean of district medians, an
area-weighted rent ratio, or a representative estimate for all Yerevan rentals.
Calculations use unrounded values. An index of 125 means the selected district's
median per-sqm asking rent is 25% above this synthetic snapshot's baseline.

The default minimum count for an index is three in both the district and city;
callers may explicitly select an integer of at least two. This is a reporting
guard, not a claim of statistical sufficiency. Smaller groups retain descriptive
metrics and explicit insufficient-count reason codes. Empty input is supported.

Pandas normalizes numeric strings. Missing, nonfinite, boolean, complex,
nonpositive or invalid numeric values are excluded. Existing QualityPolicy v1
bounds are inclusive: area 15–350 sqm, rent 30,000–3,000,000 AMD/month, and per-sqm
rent 500–30,000 AMD/month/sqm. Extreme values outside these existing review bounds
are excluded with reason codes, without clipping or winsorization. These bounds
are not empirically validated market boundaries; exclusions may bias summaries.
Unknown districts, invalid identities/timestamps and future observations are also
excluded. Reason counts are disjoint, assigned at the first failing check, and
sum to the excluded count.

## Currency, privacy and reproducibility

Use the existing normalized AMD amount as supplied; never apply FX conversion
again. Optional original currency, original amount, exchange rate/unit/date/source
metadata is preserved in the selected in-memory rows and their canonical digest,
without influencing calculation. The input DataFrame is not mutated. This step
does not independently validate FX evidence. A future real-data path must retain
the existing Phase 2 currency provenance checks.

Only explicitly allowlisted analytical columns are accepted. Personal/contact
columns and raw descriptions are rejected; report output contains aggregate
statistics and reason counts, not listing rows or currency evidence. Fixture
context identifiers remain in reproducibility metadata.

Districts and observations use deterministic sorting. Calculation uses Pandas
float64, with displayed numbers rounded to six decimals; nulls serialize as JSON
null, not NaN. This is not arbitrary-precision accounting. Metadata includes the
fixed evaluation time, policy/statistics versions, Pandas version, sample-standard-
deviation convention and SHA-256 of canonical selected rows including currency
provenance. Changing excluded input can change exclusion counts without changing
the selected-row digest. Runtime timestamps are not introduced.

No adjustment is made for property mix, physical duplicates, inflation,
seasonality, sampling bias or repeated-property dependence. No confidence interval,
market accuracy, fair valuation, geographic premium or causal claim is made.

## Verification

From the repository root, a safe synthetic-only, report-only command is:

    backend/venv/bin/python -B scripts/preview_rental_statistics.py --fixture basic

Other built-in fixtures are `empty`, `single`, and `all-districts`. Focused tests:

    backend/venv/bin/python -B -m unittest backend.tests.test_rental_statistics -v

Regression verification substitutes a temporary synthetic SQLite stand-in for
one legacy ingestion test's production-file byte check (including its protected
path constant). No existing tests are skipped or edited, and no project database
is opened. All other database fixtures are temporary and synthetic.

Phase 4 Step 2, real-WSE statistics, ML and other downstream work remain deferred
pending approval.
