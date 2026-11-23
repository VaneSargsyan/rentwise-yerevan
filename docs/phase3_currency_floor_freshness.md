# Final Phase 3 hardening: currency, floor and permission freshness

Scope: inspect and verify ingestion → immutable observations → permission/build
eligibility → Pandas cleaning → geography → RDF → authorized SELECT queries. The
existing exchange-rate, ingestion/quality, observation, cleaning, authorization,
geographic enrichment, RDF bridge and query modules were reviewed. No Phase 4
statistics, ML, API, automation, ontology artifact change or real-data work is added.

## Defect found and fixed

Ingestion, snapshots, cleaning and RDF already retain currency evidence. The
**authorized apartment SELECT omitted those existing RDF properties**. Authorized
query version 2 adds six OPTIONAL projections:

| Query column | Existing observation property | Meaning |
|---|---|---|
| `originalCurrency` | `bridge:originalCurrency` | Original USD or AMD currency |
| `originalPrice` | `bridge:originalPrice` | Original amount, canonical decimal |
| `fxRate` | `bridge:fxRate` | CBA quote rate, canonical decimal |
| `fxUnit` | `bridge:fxUnit` | CBA quote unit; must not assume 1 |
| `fxDate` | `bridge:fxDate` | Recorded rate effective date |
| `fxSource` | `bridge:fxSource` | Fixed CBA evidence endpoint |

The existing `monthlyRentAMD` column remains the converted monthly asking rent.
No multiplication, rounding or conversion is added to SPARQL. The fields are
attached to the exact listing observation already selected by dataset, run,
authorization, verification and material-hash binding. They do not introduce an
apartment-wide currency join or reuse a different observation's rate.

OPTIONAL preserves records without FX fields. An AMD observation returns AMD
original/current amount and null rate/unit/date/source bindings. USD records lacking
necessary evidence are excluded upstream, not silently treated as AMD or filled
with guessed rates. Literal decimal precision/datatype and date datatype are
retained by the existing result serializer. New columns are additive; all existing
filters, operations, synthetic facade and RDF vocabulary remain unchanged. The
versioned ontology remains v0.1.0, 1,035 triples.

## Currency verification and conversion semantics

All rates and amounts in the new fixtures are explicitly synthetic. The USD fixture
uses original amount **500 USD**, rate **40012.3456789012345**, quote unit **100**,
and effective date **2026-11-01**, producing **200061.73 AMD**. These are test inputs,
not claims about a historical CBA rate. A separate 200000 AMD fixture exercises
absence of conversion evidence. Both have floor zero.

The original amount/currency and exact rate/unit strings survive Phase 1 provenance,
the immutable allowlisted snapshot, Pandas cleaning and geographic enrichment, RDF
mapping and the authorized apartment query. Decimal lexical formatting may be
canonicalized (for example 500.00 → 500); monetary value and source identity are
preserved. `fxDate` is the recorded **effective rate date**, not an invented rate
acquisition timestamp or the time cleaning/RDF processing occurred.

Actual AMD normalization occurs during ingestion. Later governance/cleaning checks
may calculate `original_price * rate / unit` again to validate the recorded AMD
amount and quality limits. These are validation recomputations; they do not apply
a rate to the already converted AMD rent or rewrite it. Geography, RDF mapping and
SELECT projection copy the recorded AMD value rather than treating it as USD.

The regression instruments `ExchangeRate.convert` during repeated extraction/query
calls and checks every USD input is the original **500**, never **200061.73**. It
also checks byte-identical database state after those calls. A deliberately
reconverted/mutated AMD value in a temporary listing is rejected as incompatible
material. Missing USD evidence and missing/future/stale rate scenarios refuse or
quarantine rather than using a fallback.

## Floor zero and missing values

No floor implementation change was needed. Zero survives the full path as zero:
Phase 1 numeric validation, SQLite, immutable snapshot, Pandas nullable `Int64`,
RDF `xsd:nonNegativeInteger`, and the authorized apartment query. The new tests
check both currencies and confirm zero is never interpreted as falsy/missing.

Missing, boolean and nonnumeric floors are rejected. A null floor in current listing
data invalidates extraction; it is not filled with zero. Optional FX values for AMD
remain absent/null instead of fabricated numbers or dates. No blanket missing-value
fill or change to established floor/basement conventions is introduced.

## Permission freshness

No eligibility policy change was required. Every authorized query continues to call
the existing permission-gated bridge afresh; it has no input for cached RDF or a
previous authorization report. Tests demonstrate:

- Allowed before and denied at a withdrawal's effective instant.
- Allowed immediately before expiry, denied exactly at the exclusive expiry and
  across all nine operations, including reference metadata queries.
- An overlapping grant cannot be chosen arbitrarily. Supersession does not make
  an old feature authorization point to a replacement grant automatically; a new
  explicitly identified synthetic build is required in the test fixture.
- A new technical decision does not silently replace the verification ID stored
  in the old authorization's membership. Renewed membership/build authorization is
  explicit. Legacy strings do not establish eligibility.

The API remains deterministic and uses an explicit timezone-aware evaluation time.
It does **not** authenticate an operator's clock. Fixtures deliberately use fixed
synthetic historical times; supplying a stale time is not a supported basis for
continuing real use. Old graphs/results are point-in-time snapshots, not permanent
rights. Reuse requires renewed eligibility evaluation at the actual intended time.

## Tests and safe verification

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_currency_floor_freshness -v
```

The 16 new tests cover USD/AMD provenance end to end, a non-unit FX quote and exact
rate precision, typed RDF, query projections, floor zero, missing floor rejection,
no repeated conversion of AMD, altered/missing evidence, permission withdrawal and
expiry, grant ambiguity/supersession, technical decision freshness, deterministic
read-only results and all nine operations after expiry. Every writable fixture is
in `TemporaryDirectory`; timestamps, evidence digests, grants and decisions are
synthetic. No actual WSE data or governance records are accessed or modified.

For the full existing suite, the legacy test that hashes production-file bytes is
run with its module's `DB_PATH` and the Phase 1 production guard's corresponding
path patched in memory to a temporary synthetic SQLite stand-in. No existing test
file is edited or skipped, and no production database bytes are read. Other fixtures
retain their original temporary-database behavior. The 214 prior tests are preserved.
No global dependency upgrades or warning suppression were added; the pinned
RDFLib/Pyparsing combination may emit existing deprecation warnings under unittest.

## Remaining limitations

Phase 1 monthly AMD rent is stored as SQLite REAL and exposed as Pandas Float64;
this work verifies the existing cent-rounded conversion within accepted rent ranges,
not arbitrary-precision storage of all monetary measurements. Original amount/rate/
unit evidence remains canonical decimal text and typed RDF decimal. CBA metadata
is validated for arithmetic, source and date consistency; that does not independently
authenticate an upstream response. No new rate is fetched during these tests.

All **34 geographic reference coordinates remain unverified**. Passing these
synthetic tests is implementation evidence only, not real-data readiness, valuation
accuracy, permission registration or approval to begin Phase 4. Real WSE data,
production/staging/replay databases, actual permission records, the ontology artifact
and geographic reference files remain untouched. Phase 4 requires separate approval.
