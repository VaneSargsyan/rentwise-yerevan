# Phase 5 Step 6: governed synthetic preparation and property deduplication

This implementation prepares invented observations only. It never reads actual
listings, project databases, CSV files, geographic references or model artifacts,
contacts services, trains/serializes models, or writes exports. No existing API,
production ingestion, frontend, authorization policy or ML estimator is changed.
Every report retains operational_authorization=false, real_data_eligible=false
and coordinate_valuation_enabled=false. Internal consistency is not operational
approval, authentic permission evidence or verified physical-property identity.

## Existing contracts and trust boundary

The ingestion/observation, exact membership, Step 5 enforcement, readiness,
cleaning, currency, district/geometry and Phase 4 statistics/ML contracts were
inspected before coding. Preparation uses the existing EnforcementBoundary,
immutable Member references and readiness manifests. It reuses normalize_district,
QualityPolicy and the existing pure `_currency` validator from rental_risk; it
never calls ExchangeRate.convert. Coordinate validation reuses Phase 5 contracts
and hash/verification helpers. Importing existing utility code does not load any
geographic dataset or open a database. No new dependency is required.

The new input contract is schema 1.0.0 and synthetic-only. Candidate identities,
source bindings, explicit scope evidence and registry claims are invented fixture
assertions, not externally authenticated documents. No real-data adapter exists.
Real objects must not be relabeled synthetic to pass this interface.

Candidate content uses the explicit hash scope
`synthetic_preparation_content-1.0.0`: the full allowlisted candidate projection
except its material hash and the batch-local authorization-context selector.
It binds observation/run/verification identities, scope, structural/currency values
and property/coordinate evidence. The value must equal the exact Member hash
registered in the supplied synthetic authority manifest. It is **not a replacement
for WSE snapshot/material_hash v1**. A future adapter must preserve that actual
canonical snapshot hash and separately bind any additional scope/identity evidence.

Fixtures register deliberately adversarial synthetic payloads as metadata-pass
observations so preparation can demonstrate independent quality rejection. This
does not claim the operational technical checklist would accept such records.
The fixture registry is an invented in-memory structure, never database writes.

## Input and immutable output

PreparationRequest contains dataset ID/version, preparation timestamp, explicit
observation window, intended storage/analysis/training operation and matching
purpose, versioned rules, authorization contexts and at most 100 candidates.
Contexts include the existing operation request, readiness manifest, source binding
and optional predecessor. All fields are strict and extra fields are refused.
No file/database/model path, owner name, contact, private address, description,
source URL or undefined condition is accepted.

Prepared output is deeply immutable through frozen records and tuple containers:

- exact included Member/run/source/listing identities and content hashes;
- normalized district, structural values, existing AMD rent and currency evidence;
- authorization decision fingerprints and dependency revision/input/source bindings;
- per-candidate inclusion/exclusion/withholding decisions and occurrence counts;
- explicit property groups, evidence categories and selected representatives;
- unresolved-identity review queue;
- included counts by source and all 12 canonical districts, plus reason counts;
- input/rules/dependency/membership/report SHA-256 and timestamps.

Coordinate values themselves are not returned; only a verification state and,
where usable, a coordinate fingerprint are retained. Original currency evidence
is retained for included observations. Missing floor is null; floor zero remains
zero. Reasons can overlap, so reason counts do not sum to unique excluded records.
Identical input copies collapse to one decision with an occurrence count; the
input/excluded occurrence counts still account for every copy.

`verify_prepared_report` checks structural/hash consistency only. It does not
reauthorize a dataset or turn a copied report into a reusable capability.

## Authorization before preparation

Each complete run/context scope is passed to the existing Step 5 enforcement
wrapper before its candidates are quality-assessed or compared. Its member set
must exactly match the unique candidate members assigned to that context and the
registered source cohort. The callback is the existing metadata-only style: it
counts the scoped IDs, never receives candidate property data or performs work.
Each candidate must then match the authorized source/run, observation timestamp,
listing/source ID, exact Member and freshly computed content hash. Shared scope
decisions are referenced explicitly by every covered candidate; no candidate is
implicitly authorized merely because another one passed.

The operation/purpose is explicit; collection permission cannot authorize an
analysis or training batch. No new grant, scope evaluator or permission fallback
is introduced. Unknown/malformed context inputs fail closed.

Explicit denials such as withdrawal, expiry, wrong binding or revocation are
separated from unavailable/incomplete authorization (missing context/grant/evidence
or evaluator failure). Quality rejection is a third category: for example an
authorized short-term apartment is excluded for scope, not treated as unauthorized
or fraudulent.

Any denied candidate or declared context makes the batch blocked_authorization;
missing/incomplete authorization makes it authorization_unavailable. Either outcome
emits **zero cohort rows**. Otherwise-includable records become withheld_batch;
the framework never quietly drops authorization failures and presents a remaining
subset as fully approved. No reusable lease is issued for a blocked/empty batch.
Excluded quality cases remain auditable without exposing arbitrary input text.

## Eligibility rules v1.0.0

Candidates must explicitly state Yerevan, apartment, long_term, monthly rent and
active status, with a long-term evidence token. Unknown duration and a bare active/
rent flag are insufficient. No duration in months, address or district is invented.
Districts normalize through existing aliases; a matching synthetic district
assertion is required. This is not polygon-derived or independently verified
Yerevan district membership. Missing source district is not filled from evidence.

Observed times must fall within the explicit snapshot window, no later than the
actual supplied evaluation time, and within the configured age limit (default
30 elapsed days). Window end <= preparation time. Initial preparation time must
equal the explicit evaluation time; it cannot be backdated. Later lease reuse
keeps the original preparation time and revalidates at a new evaluation time. Evaluation
must match each supplied authorization request's explicit timestamp; it is not
silently rewritten or inferred from file dates.

Existing QualityPolicy v1 inclusive bounds apply: area 15–350 sqm, monthly rent
30,000–3,000,000 AMD, rent/sqm 500–30,000, rooms 1–10 and total floors 1–40. Floor
must be 0–40 and not exceed known total floors. Missing floor is allowed by the
explicit default rule and retained, or excluded when allow_missing_floor=false;
room count and total floors remain required. Strict schema rejects malformed,
boolean and nonfinite numeric inputs. Invalid/extreme values are excluded without
clipping, imputation or winsorization. These review bounds are not market truths.

Existing currency logic checks original amount/currency, USD rate/unit/date/source,
seven-day evidence age and algebraic compatibility with supplied AMD rent. Missing,
stale or incompatible evidence excludes the row. The normalized AMD rent is never
replaced or converted again. CBA source metadata is retained, not authenticated
and never fetched.

Optional coordinates are checked against their provenance hash and existing
synthetic verification metadata. The existing broad Yerevan numeric envelope is
only a plausibility check. Unverified coordinates are not used for identity
comparison or promoted to verified; missing coordinates are not fabricated.
No geographic reference is loaded, distance calculated or district inferred.

## Repetition and physical-property policy

1. **Repeated identical observation ID:** reject all copies; no arbitrary first/last
   winner. Distinct conflicting payloads cannot reuse the same authorized hash.
2. **Same source/listing across observations:** use the unique latest eligible
   observation in the selected window only when structural and explicit identity
   evidence agree. Equal-time ties/conflicting identities require review. If the
   latest record is ineligible, never fall back to an older convenient price.
3. **Strong physical duplicate:** require the same valid synthetic registry key and
   consistent certificate (ID/version/digest), explicitly covering every source/
   listing key. Structural values and any usable coordinate fingerprints must
   agree. Cross-listing price conflicts also require review. Identical material
   records use the latest timestamp, then stable source/listing/observation IDs as
   the documented tie-break; all nonselected observations remain in audit history.
4. **Possible duplicate:** complete matching structural attributes with unresolved
   identity create a review group, never an automatic merge. Matching area/district
   alone is insufficient. Even a shared verified point may describe multiple units.
   Weak matches can withhold an otherwise known candidate too; false-positive
   review burden is deliberate and explicit.
5. **Distinct property:** supported only by different, valid invented registry
   identities. Similar attributes do not merge records with distinct explicit keys.
6. **Insufficient identity evidence:** unmatched but unproven records are withheld
   for review, not declared unique merely because source IDs differ.

These map to five output classifications: repeated_observation, strong_duplicate,
possible_duplicate, distinct_property and insufficient_evidence. Conflicting
registry/material claims are possible_duplicate with evidence_category=conflicting.
All confidence categories are descriptive evidence labels, never probabilities.

Only one observation per listing and supported property group enters the cohort.
Review-required observations do not enter statistics or ML samples. Older repeats
retain their known group association for leakage audits. Generated queue/group
IDs are engineering identifiers, not invented real property identities. The output
also explicitly says physical_identity_independently_verified=false.

Real historical-run compatibility is unchanged. The existing SQL gate can refuse
older runs when current listing material has changed. Synthetic multi-run fixtures
assert explicitly authorized immutable snapshots for testing only; this framework
does not reconstruct real history or relax that gate. Real longitudinal use still
requires a separately approved historical-cohort policy.

## Reproducibility and invalidation

Membership SHA-256 binds dataset/version/preparation time, rules/dependency
fingerprints and exact selected members/property groups. Dependency fingerprints
bind manifest revision/hash, source binding and semantic operation input. The
full immutable report has a separate checksum, including authorization decision
fingerprints and evaluation time. Logical collections are canonically ordered;
selection never depends on input order or runtime time/randomness.

DatasetPreparer issues an opaque process-local preparation lease only for a
nonempty internally consistent cohort. Reuse delegates every stored context
receipt to the existing enforcement boundary, then recomputes eligibility and
groups at the new explicitly supplied evaluation time. Changed input/rules,
membership, rights, material, identity evidence, stale verification or dependency
snapshots invalidate reuse. Property-evidence expiry can invalidate a cohort even
when source permission remains current.

The original snapshot is never rewritten: successful reuse returns it plus a
separate fresh revalidation report. Failed reuse returns neither the old cohort nor data-bearing revalidation rows
(only diagnostic status) and
permanently invalidates that lease in the instance. It cannot be resurrected by
restoring old inputs. Unknown/cross-instance leases fail closed. These are
in-memory safeguards, not a durable authenticated registry or authorization for
real work. Trusted current-state/time providers and persistent cross-worker
invalidation remain future prerequisites.

## Preview and tests

Safe offline preview from repository root:

    backend/venv/bin/python -B scripts/preview_dataset_preparation.py --scenario demonstration

`--scenario all` demonstrates authorization failures; `--json` prints immutable
report contents as JSON. No input/export paths, URLs or database options exist.
The default invented pool contains 23 candidates: **6 included, 12 excluded,
5 held for review**. Observations 8/9 demonstrate latest-per-listing selection;
10/11 demonstrate one supported duplicate-property representative; 12/13 are
unmerged possible duplicates; 14/15 have conflicting identity/material; 16/17
have distinct synthetic identities despite matching attributes.

Focused tests:

    backend/venv/bin/python -B -m unittest backend.tests.test_dataset_preparation -v

Tests cover scope, exact preauthorization, currency/floor/missing values,
deduplication, privacy, deterministic immutable output, hashes and fresh reuse/
revocation. I/O guards exercise the new code/CLI with file, database and network
access denied. No ML model is trained or serialized by this code.

Existing regression tests alone may read checked-in geographic references under
the approved exception. Their SQLite fixtures are synthetic/temporary. The legacy
production byte-check is redirected at runtime to a temporary synthetic stand-in
with both path constants patched; project databases are never opened, and existing
tests are not edited or skipped. Existing synthetic ML unit fixtures remain tests,
not operational retraining.

## Remaining operational blockers

Authenticated source/purpose rights, trusted exact material/scope evidence,
validated physical-property grouping, verified geography/boundaries, approved
historical-retention semantics, representative real cohorts, durable revocation
and real-world model validation are still missing. Neither a synthetic registry
claim nor an internally consistent cohort resolves them. This step feeds no
production database, API or estimator. Phase 5 Step 7 awaits separate approval.
