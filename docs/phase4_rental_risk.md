# Phase 4 Step 3: explainable synthetic listing review indicators

This module produces structured review indicators, not fraud accusations or
probabilities. It uses invented synthetic observations only and does not assess
advertisers, people, ownership, availability, authenticity or fair-market value.
No production, staging or replay databases, real WSE data, permissions or
authorizations are accessed or changed. No ML, scheduled ingestion, APIs,
frontend changes or exports are included.

## Contract and scope

`backend.app.analytics.rental_risk.evaluate_risk` accepts the existing Phase 4
synthetic DataFrame contract, with optional `floor`, `total_floors`, `latitude`
and `longitude`. Run ID, authorization label and timezone-aware evaluation time
are mandatory. The governance policy, Phase 2 cleaning/extraction and geographic
contracts, and Phase 4 statistics/outlier modules were inspected. District
normalization, the existing QualityPolicy, geographic coordinate validator,
opaque IDs/UTC handling, and the leave-one-out MAD detector are reused.

Synthetic source/marker and identity checks are fixture boundaries, **not real
permission enforcement**. Context labels do not confer an actual grant. No real-
data adapter is implemented. Future real-data processing must go through the
existing current source permission, technical verification and exact feature-
authorization membership checks; it must not relabel real inputs as synthetic or
infer approval from legacy strings. Unknown columns, including personal/contact
fields, descriptions and legacy permission strings, are refused. Nested values
are refused. Invalid arbitrary text is not copied into evidence.

Only selected run/authorization rows participate. Unsupported sources, invalid
identities and other contexts are counted and excluded without echoing input
values. Valid-identity rows with invalid/future timestamps remain diagnosable
as invalid input but cannot participate in price references. All duplicate
observation IDs and source listing IDs within this selected context are excluded
from references, even when one occurrence has an invalid timestamp or price.
Different source IDs do not establish distinct physical properties.

A duplicate identity pair produces one invalid result; repeated observations with
different IDs produce separate invalid results. Conflicting duplicate observation
times, currency and material values are null rather than arbitrarily selected.
Evidence reports occurrence counts. Candidate-input counts and result counts can
therefore differ. Duplicates are a data-quality problem, not evidence of fraud.

## Rules v1

`RiskRules` is an immutable, explicitly versioned configuration. Unsupported
versions and invalid parameter types/bounds are refused. There is no aggregate
score, no weighting system and no fraud probability. Each signal has a stable
code, category, effect and structured evidence. The supported categories are
`data_quality`, `statistical_price_anomaly` and `evidence_gap`. No separate
fraud-related signal is asserted: the available evidence cannot establish one.

| Rule | Evidence and result effect |
|---|---|
| Invalid/nonpositive area or AMD rent; outside existing quality bounds | Numeric value where valid, field or policy bounds; invalid input |
| Unknown district | Field name, no arbitrary district text; invalid input |
| Missing floor/total floors | Missing fields; insufficient evidence |
| Negative, noninteger, excessive floor, invalid total floors or floor above total | Numeric floor/total; invalid input |
| Missing apartment coordinates | Available numeric coordinates; insufficient evidence |
| Invalid coordinates or outside Yerevan envelope | Available numeric coordinates; review recommended |
| Invalid or future observation timestamp | Field or age; invalid input |
| Stale observation | Age in days and configured maximum; review recommended |
| Missing currency, original amount or USD FX evidence | Missing fields; insufficient evidence |
| Unsupported currency, invalid FX evidence, amount inconsistency | Field, currency and tolerance; invalid input |
| Stale dated FX evidence | Age in days and configured maximum; review recommended |
| Unusually low or high price | Existing district-scoped MAD score, scope, peer count and full comparison details; review recommended |
| Insufficient peers or zero MAD | Existing detector reason and peer count; insufficient evidence |

Floor zero is valid and distinct from missing floor. Existing QualityPolicy v1
bounds are inclusive: area 15–350 sqm, monthly AMD rent 30,000–3,000,000, monthly
AMD rent/sqm 500–30,000, total floors at most 40. These are existing review bounds,
not validated market thresholds. Invalid core/floor/currency/timestamp/district
records and duplicates are excluded from price references. Missing evidence,
staleness and geographic review signals do not themselves remove otherwise
valid numeric observations from this synthetic price-reference population.

The default staleness threshold is **more than 30 elapsed days** as of the explicit
evaluation time. Exactly 30 days is not stale. Timezone-equivalent timestamps
normalize to the same UTC value. Staleness is not proof of unavailability or abuse.

The geography rule only checks missing values, numeric/range validity and the
existing broad Yerevan envelope. It cannot establish district boundary membership,
address accuracy or a property's existence. No geocoding or reference-file read
occurs. All 34 geographic reference coordinates remain unverified; neither their
status nor geographic distance constitutes a new risk signal here.

Currency consistency requires positive original amounts, AMD or USD, and, for
USD, positive finite rate/unit at most 1e9, a dated rate and a recognized source.
The provenance source allowlist for these fixtures is the existing CBA endpoint
or an opaque `synthetic-` token of 1–80 ASCII letters/digits/underscores/hyphens.
It does not verify that a rate was actually acquired from CBA. Unknown source
strings are suppressed rather than copied into output. CBA is not contacted.
FX dates later than observation date are invalid; more than **7 calendar days**
before observation is stale by default. AMD FX metadata is unexpected/invalid.

An algebraic consistency check compares original_amount × rate / unit with the
supplied normalized AMD amount (absolute tolerance **0.01 AMD**); AMD original
amounts are directly compared with the supplied AMD amount. This never replaces
the supplied normalized amount or calls conversion again. Statistical analysis
uses the supplied monthly AMD rent / area only. Valid available currency evidence
is retained verbatim, except canonical date formatting; invalid text is null.
Missing/unsupported currency cannot establish complete provenance and is reported
as such; usable partial numeric/date/source evidence is still retained. Conflicting duplicates have no selected provenance.

Price comparison defaults remain **5 other eligible district peers**, robust scale
`1.4826 * median(abs(peer_price - peer_median))` and absolute score threshold
**3.5**, all inherited from the outlier detector. The target is excluded from its
own reference. No citywide fallback exists. Zero MAD gives no price verdict,
including for a target differing from identical peers. Quality-policy truncation
and unresolved duplicates of physical properties can bias this comparison.

Configurable parameters are `minimum_peers` (at least 3), `score_threshold`
(positive finite), `stale_after_days` (at least 1) and `maximum_fx_age_days` (at
least 0). Integer parameters are capped at 100,000. Fixed rule meanings, currency
tolerance, policy bounds and categories require a rule-version change rather
than an undocumented runtime switch.

## Results and false positives

Result precedence is explicit:

1. `invalid_input` if any invalidating data-quality issue exists.
2. `review_recommended` if any review indicator exists.
3. `insufficient_evidence` if evidence or price comparisons are unavailable.
4. `no_detected_indicators` otherwise.

All triggered signals remain visible even when a higher-priority result wins.
Invalid records do not receive a price verdict. Low/high price review signals
remain statistical, not fraud-related evidence. Missing fields do not become
suspicions. A no-indicator result does not establish safety, verified ownership,
authenticity, availability or appropriate rent. Even a fully populated synthetic
record is not verified real-world evidence.

Legitimate differences in condition, size, micro-location, timing, incentives or
listing errors can trigger price anomalies. Old timestamps may be harmless;
missing coordinates may reflect incomplete collection. A geographic envelope is
not an administrative boundary. Duplicate observations can result from ingestion
errors. These rules prioritize manual data/context review and can yield both
false positives and false negatives. Advance-payment requests, photographs,
contacts, advertiser identity and other unavailable signals are not inferred.

## Reproducibility, privacy and operation

Source/listing/observation IDs, selected run/authorization context, unambiguous UTC
observation times and usable currency evidence are preserved. Input DataFrames
are not mutated. Result/indicator ordering is deterministic, and report SHA-256
covers canonical safe report content and parameters. The price-reference SHA-256
is inherited from the detector and covers only its comparison population. Raw
invalid text and excluded foreign-context rows are not part of reported evidence.
The outlier subreport retains rounded displayed statistics; its classifications
use full-precision calculations. No runtime clock is consulted.

The small-fixture implementation performs repeated peer comparisons; it is not a
reviewed production-scale execution plan. No new dependencies or unrelated
module changes are required.

Safe synthetic-only CLI from repository root:

    backend/venv/bin/python -B scripts/preview_rental_risk.py --fixture demonstration

The built-in example demonstrates all four result categories, with a valid ground
floor and explained high/low price reviews. `--fixture empty` is also supported.
The CLI has no database, external-data input or output-file option; it writes only
a report to stdout. CLI rule options are `--minimum-peers`, `--score-threshold`
and `--stale-after-days`; FX age is configurable through the Python API.

Focused tests:

    backend/venv/bin/python -B -m unittest backend.tests.test_rental_risk -v

Regression tests use temporary synthetic databases. The legacy ingestion test's
production byte-check target and protected path constant are both replaced at
runtime with a temporary synthetic SQLite stand-in. No existing tests are edited
or skipped, and no project database is opened.

Phase 4 Step 4 and real-data risk processing remain deferred pending approval.
Synthetic test success does not establish real-data readiness or risk accuracy.
