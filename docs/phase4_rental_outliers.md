# Phase 4 Step 2: synthetic robust rental price comparisons

This step is a pure, synthetic-only descriptive anomaly detector. It is not fraud
or predatory-pricing detection, a fair-market valuation, a confidence test, or a
prediction model. No real WSE statistics are produced. No database, external file,
network, governance write or CSV export is supported. Pandas and NumPy are already
installed project dependencies; no environment or dependency changes were made.

## Method and interpretation

`backend.app.analytics.rental_outliers.detect_outliers` analyzes the existing
normalized monthly AMD rent divided by area in square meters. It never converts
currencies. It reuses the Step 1 allowlisted input contract, canonical districts,
identity checks and existing QualityPolicy bounds through its selection helper.
The authorized Phase 2 extraction contract was reviewed: actual datasets require
current permission, verification and exact feature-build membership. This step
has no real-data adapter; synthetic run/authorization labels are fixture context,
not proof of governance eligibility. Real-data support requires separate review.

For each valid target observation x, collect only other valid listing observations
in the same district and selected run/authorization snapshot (leave-one-out).
For these peers p:

    m = median(p)
    MAD = median(abs(p - m))
    s = 1.4826 * MAD
    score = (x - m) / s
    lower = m - threshold * s
    upper = m + threshold * s

The normal-consistency multiplier 1.4826 provides a conventional robust scale;
it does not assert a normal rental distribution. The default score threshold is
3.5, configurable to any positive finite number. Scores strictly above it are
`unusually_high`, strictly below its negative are `unusually_low`, and inclusive
boundary values are `normal`. This convention is heuristic, not calibrated to
market accuracy or a probability of wrongdoing.

At least five other eligible district peers are required by default; the minimum
is configurable but cannot be less than three. A district needs minimum_peers+1
valid observations to classify its targets. No citywide fallback is offered.
Insufficient peers produce `insufficient_data` with reason
`insufficient_district_peers`. Peer median/MAD are shown where available even when
sample size is insufficient, but no score or classification threshold is applied.

With enough peers but zero MAD, the result is `insufficient_data` and
`zero_mad_unclassifiable`, including when a target differs from identical peers.
No artificial epsilon, infinite score or arbitrary difference threshold is used.
Identical prices therefore do not imply normality or an anomaly. Leaving the target
out prevents its own price from inflating its reference threshold. Other outliers
can still affect a small reference sample; robust statistics do not eliminate
contamination, heterogeneous property mix or dependence.

## Population, exclusions and provenance

Run, authorization and UTC evaluation time explicitly select the snapshot. Future
observations, other runs/authorizations, non-synthetic rows and invalid identities
are excluded from both results and reference populations and counted by reason.
No input row from another context is echoed. One observation per source listing is
required. All collisions of observation IDs or listing IDs are excluded from peer
statistics, without latest/first selection or fallback to a valid duplicate.

Valid-identity selected-context rows with invalid material data receive
`invalid_input`, an explicit reason code and no price comparison. Duplicate
identical identity pairs yield one invalid result; repeated observations with
different observation IDs yield separate invalid results. Conflicting duplicate
values, observed times and currency provenance are not selected arbitrarily:
those fields are null. Input exclusion counts count input rows, whereas result
counts count distinct identity pairs; the two are intentionally different.

Missing, nonfinite, boolean/complex, nonpositive numeric values and unknown
districts are invalid. Existing inclusive quality bounds are area 15–350 sqm,
monthly rent 30,000–3,000,000 AMD, and monthly AMD per sqm 500–30,000. Values outside
these bounds are `invalid_input` under existing review policy, not statistical
outliers. No clipping, imputation or winsorization occurs. This truncation can
bias reference statistics and can exclude prices before statistical comparison.

Unique source listing IDs do not establish unique physical properties. Listings
of the same apartment under different IDs remain unresolved; this step performs
no property matching. Comparisons do not control for rooms, condition, floor,
location within districts, time trends or listing selection bias. All 12 districts
appear in reference counts, including zero-count districts.

Observation, source/listing identity, selected run and authorization, canonical
observation time, and optional original currency/amount/CBA rate/unit/date/source
are preserved for unambiguous valid identities. Invalid numeric rows retain their
currency evidence too. These optional evidence fields are not independently
verified here and never affect conversion or scores. Personal/contact fields and
raw descriptions are rejected by the allowlist. Unknown district text and invalid
identity strings are not echoed. The report includes only the explicit analytical
and provenance fields, never arbitrary original rows.

## Determinism and operation

The input DataFrame is not mutated. Full-precision float64 values control median,
MAD and threshold comparison. Display values are rounded to six decimals only;
classification uses unrounded scores, so a rounded score at a boundary may mask a
small difference. Invalid/unavailable outputs serialize as JSON null. Ordering is
by listing and observation identity, and districts use canonical sorted names.
The report records parameters, versions, snapshot time and a SHA-256 fingerprint
of full-precision validated reference rows including currency provenance. Excluded
rows are counted separately and do not alter that reference-population digest.
The algorithm recomputes per-target peer medians (quadratic work); this is suitable
for small synthetic fixtures, not a reviewed large-data execution plan.

Safe synthetic-only report command, from repository root:

    backend/venv/bin/python -B scripts/preview_rental_outliers.py --fixture demonstration

This built-in invented fixture demonstrates all five classifications. `--fixture
empty` demonstrates empty input. CLI parameters are `--minimum-peers` and
`--score-threshold`; there are no file/database input or export options.

Focused verification:

    backend/venv/bin/python -B -m unittest backend.tests.test_rental_outliers -v

The existing regression suite uses temporary synthetic databases. Its legacy
production-file byte-check test runs against a temporary synthetic stand-in with
both relevant path constants patched at runtime; existing tests are not edited
or skipped and project databases are never opened.

Phase 4 Step 3, fraud scoring, prediction, automation, APIs and frontend changes
remain outside scope and require separate approval. Synthetic passing tests do
not establish real-data readiness or validated statistical accuracy.
