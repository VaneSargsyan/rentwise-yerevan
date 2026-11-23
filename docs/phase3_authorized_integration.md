# Phase 3 Step 3: authorized in-memory ontology integration

`backend.app.knowledge.authorized_ontology.build_authorized_ontology` bridges the
existing Phase 2 geographic dataset into an RDFLib Graph, returning `(graph, report)`.
The CLI prints only its aggregate report. No RDF/CSV files, database records,
permissions or authorizations are written. The checked-in v0.1.0 Turtle artifact
remains unchanged, including its 1,035 triples and synthetic demonstration resources.
No ML, scheduled ingestion, valuation API, frontend work or OWL reasoning is added.

The ontology, fixed SPARQL layer, Phase 2 extraction/geography/readiness code and
Step 4 feature authorization evaluator were inspected before implementation. The
existing project RDFLib dependency is reused without dependency changes.

## Safe report-only command

Set the variables to an explicit existing database, completed ingestion run, existing
feature authorization and actual timezone-aware evaluation time:

```sh
backend/venv/bin/python -B scripts/preview_authorized_ontology.py \
  --db "$RENTWISE_DATASET_DB" \
  --run-id "$RENTWISE_RUN_ID" \
  --authorization-id "$RENTWISE_AUTHORIZATION_ID" \
  --purpose statistical_analysis \
  --evaluated-at "$RENTWISE_EVALUATED_AT" \
  --noncommercial --exclude-personal-data
```

Presentation also requires `--attribution`. All three existing educational purposes
are supported under the existing policy; this does not implement training or any
presentation/export feature. No declaration creates WSE permission or a technical
decision. No actual WSE permission or authorization of the 1,042 staging listings
was registered in this step. The original unmigrated staging database cannot yield
an eligible dataset; the CLI never migrates or repairs it.

The CLI has no output-file, serialization, commit or write flag. It prints only
request identifiers, normalized evaluation time, allowed observation count, controlled
reason/exclusion counts, versions, graph/dataset/reference/audit hashes and public
reference status counts. No RDF rows, apartment coordinates, rent values, descriptions,
contacts, evidence correspondence, private permission references or database paths
are printed. Exit 0 means an eligible set was mapped in memory, not that the data
is externally accurate or suitable for valuation. Exit 2 is an evaluated denial or
empty authorized set; exit 1 refuses malformed inputs/files, unavailable schema or
contract/provenance inconsistencies. Errors do not echo raw input values.

## Permission and snapshot boundary

The only public data entry point requires explicit database path, run ID,
authorization ID, purpose and evaluation time. It calls the unchanged Phase 2
`geographic_dataset`, which performs the existing `mode=ro`, `query_only=ON`
extraction in one consistent SQLite transaction. Valid current permission must cover
the requested purpose and observation date and match the authorization's selected
grant. The run must remain compatible, and each extracted member must match the exact
authorized observation, material hash and current technical verification ID.

Missing, expired, withdrawn, ambiguous or superseded permission, incompatible run
material/provenance, wrong authorization/purpose and stale verification cannot be
bypassed. Newly verified or newly captured observations do not enter an old build
membership automatically. Legacy status strings are not eligibility evidence. The
bridge opens no second database connection and does not authorize or verify anything.

The local reference-only base ontology is built with `include_examples=False`,
reusing the existing read-only reference audit. Reference fingerprints in the
geographic report, each row and the ontology must match. Audit manifest bytes must
remain unchanged around the operation, and the enriched dataset hash/count must
match its Phase 2 report. Record run and authorization IDs must match the request;
unknown columns, duplicate identities, invalid numeric values (other than coordinate
absence handled below), unknown districts and unsafe optional text are refused.
The existing readiness aggregate helper is reused for these dataset/schema checks;
the full readiness report is not called because doing so would re-extract a second
database snapshot. Readiness for research, audit integrity and external coordinate
accuracy remain distinct assessments.

An evaluated empty/denied set returns a valid in-memory graph containing the schema,
districts, reference points and bridge vocabulary, with zero rental observations.
No operational run, authorization or verification individual is invented for a denied
request. Contract/audit failures raise an error rather than returning partial mapped
rental data. A graph is returned only after the whole mapping succeeds.

Evaluation is a point-in-time check using the explicit request time and extraction
snapshot. The resulting graph is not a permanent use authorization. Future query,
persistence, export or use after permission/data changes requires a new policy check.
There is no graph export or future-use mechanism in this step.

## RDF mapping and stable identity

The v0.1.0 classes/properties and resource namespace are reused. Integration-specific
provenance uses the additive **in-memory only** namespace
`urn:rentwise:yerevan:bridge:` (`bridge:`). The versioned artifact is not extended
or rewritten. New bridge properties have explicit RDF/OWL domains and ranges.

| Source/concept | RDF representation |
|---|---|
| Immutable observation ID | `resource:observation:<id>`, typed `rw:RentalListing` |
| Namespaced listing ID | `resource:apartment:wse:<source-id>`, typed `rw:Apartment` |
| Apartment location in that observation | `resource:observation-location:<id>`, typed `rw:GeographicLocation` |
| Selected run | `resource:ingestion-run:<id>`, typed `bridge:IngestionRun` |
| Feature authorization | `resource:feature-authorization:<id>`, typed `bridge:FeatureBuildAuthorization` |
| Exact technical decision | `resource:verification:<id>`, typed `bridge:TechnicalVerification` |
| Dataset build context | Content-addressed `resource:authorized-dataset:<sha256>` |
| Calculated proximity | Observation/category/target-context-specific `resource:observation-proximity:...` |

All original operational IDs are preserved as literals as well as URI components.
An apartment URI is a source-keyed representation, not proof of unique physical
identity, ownership or deduplication across different source listings. New runs keep
the source-keyed apartment URI but require a new observation and authorization.
Observation IDs remain stable across separate authorization contexts. Graphs are
single-build snapshots; do not merge builds and treat their accumulated assertions
as one current authorization or one timeless apartment state.

Each listing observation has:

- `rw:describesApartment`, `bridge:observationId`, `bridge:listingId`,
  `bridge:source`, `bridge:sourceId`, `bridge:materialSHA256` and `bridge:observedAt`.
- `bridge:inRun`, `bridge:authorizedBy` and `bridge:technicallyVerifiedBy` links.
- A technical decision with original verification ID, exact observation link and
  matching `bridge:verifiedMaterialSHA256`.
- `rw:monthlyRentAMD` asking rent and allowlisted original currency/price and optional
  exact FX rate/unit/date/CBA source evidence under bridge properties.
- Any controlled `bridge:geographicReasonCode` values from geographic processing.

The dataset node lists exact `bridge:member` observations and links its selected run
and authorization. It records purpose, normalized evaluation time, bridge version 1,
ontology version 0.1.0 and exact dataset/reference/audit SHA-256 fingerprints. This
metadata records a successful gate at that evaluation snapshot; RDF types and links
do not replace the original relational audit ledger or prove future entitlement.

Apartment area, rooms, floor (including zero), total floors and district use existing
ontology properties. Districts use existing stable slugs and Armenian labels. Numeric
values use explicit RDF datatypes; original currency evidence retains canonical decimal
values. Nullable condition and listing URL are omitted, as they are not in historical
snapshot v1. Mutable listing text is never backfilled.

## Coordinates and nullable geography

The graph preserves the current **34 public reference coordinates as unverified**,
including their existing source evidence, identity statuses and snapshot fingerprints.
The apartment's source coordinate is also labeled unverified: technical verification
checks consistency, not surveyed coordinate accuracy. No independent verification date
or claim is inferred from passing the eligibility gate.

`rw:hasLocation` identifies the observation-specific coordinate assertion. Missing
or invalid apartment coordinates result in no latitude/longitude literals, no nearest
amenity edges and no proximity calculations. The reason is retained on the listing
observation; no string `null`, guessed coordinate, swapped coordinate or district
centroid is substituted. A missing category's target or distance omits that category's
relationship/calculation and records its unavailable-reference reason. Valid remaining
categories can still be mapped. Zero distance is preserved as a value, not absence.

Current upstream governance and cleaning ordinarily exclude apartments with invalid
or missing required coordinates. The internal mapper's missing-coordinate behavior
is defensive and preserves nullable semantics for appropriately gated future data;
it does not relax today's permission/technical verification requirements. The
internal `_map_rows` helper is not a data-access API and must never be called to
bypass the public bridge's extraction gate.

Each available calculated distance becomes `rw:ProximityObservation`, connected to
the apartment by `rw:hasProximityObservation` and to its exact source listing by
`bridge:calculatedProximity`. It uses the exact phase-2 target and coordinate
assertion, straight-line distance in km, Haversine method, Earth radius 6371.0 km,
three-decimal rounding metadata and explicit input-accuracy limitation. Reference
context contributes to the calculation URI so updated audits/references do not
silently reuse the same calculation identity.

These are the already calculated Phase 2 values, not new routing calculations.
`rw:nearestMetro`/`rw:nearestUniversity` identify nearest members of the curated
reference sets. No `rw:nearbyAmenity` relation or distance cutoff is inferred. A
nearest point need not be nearby, accessible, an entrance, or open. Straight-line
Haversine values are not walking, driving or transit distances, travel times or
verified survey measurements.

No value tier is assigned from geographic proximity—not even a price band inferred
from the distance. The existing uncalibrated tier definitions remain vocabulary
only. No fair-market-price, ownership, authenticity or availability claim is added.
Phase 1's generic rental scope does not establish long-term duration, so the bridge
also does not assert `rw:rentalScope="long_term_apartment"` for source records without
that evidence. The original ontology remains a long-term rental research design;
real-data scope refinement remains future reviewed work.

## SPARQL compatibility and safety

The resulting graph is standard RDFLib RDF using the existing classes/properties and
can be read with fixed prepared SELECT queries and `initBindings`. Integration tests
check apartment/district/distance/provenance patterns and execute existing district
and reference-coordinate queries against the graph.

The Phase 3 Step 2 `OntologyQueries` demo intentionally remains synthetic-only and
refuses these authorized observation resources. Real observations are not mislabeled
synthetic to bypass it, and its guard is not weakened. No new arbitrary query interface,
remote SPARQL endpoint or production query execution path is implemented here. A
separately reviewed authorized query entry point is remaining work.

Only allowlisted analytical/property values, controlled reason codes, opaque operation
IDs and existing public reference provenance enter RDF. No contacts, addresses,
arbitrary condition text, raw listing descriptions, private permission references
or correspondence are copied. Source URLs in reference evidence and the fixed CBA
endpoint are public provenance, not personal listing URLs. Opaque IDs must not be
used to encode private information.

## Determinism, tests and remaining work

The bridge graph is constructed in memory with named resources, explicit types and
no random IDs or wall-clock metadata. The same request and source/reference/audit
snapshots produce the same RDF and report. Its optional in-memory byte representation
sorts triples using the existing deterministic serializer, with a bridge-specific
header that does not falsely say real observations are synthetic. It never writes
a file. The ontology artifact, references and audit manifest are untouched.

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_governance_migrations backend.tests.test_source_permissions backend.tests.test_observation_verification backend.tests.test_feature_authorization backend.tests.test_wse_ingestion backend.tests.test_phase2_extraction backend.tests.test_phase2_geography backend.tests.test_reference_audit backend.tests.test_phase2_readiness backend.tests.test_rental_ontology backend.tests.test_rental_queries backend.tests.test_authorized_ontology -v
```

The 20 new tests use synthetic temporary databases and cover permission boundaries,
withdrawal/ambiguity/supersession/expiry, exact subsets, stale decisions, changed
material, repeated runs, deterministic RDF/report/CLI output across processes,
privacy, missing coordinates and nullable relationships, zero distance, provenance,
reference hashes/status, read-only connections and unchanged artifacts, SPARQL
compatibility, malformed contracts, reference/audit drift, explicit paths and
aggregate-only CLI behavior. Existing 174 tests remain unchanged.

Limitations remain those of Phase 2: curated incomplete geographic coverage, unknown
original coordinate acquisition dates, unverified reference accuracy, source-derived
apartment identity, generic rental scope and no guarantee of current availability.
No inference, model, export, persistence or automatic future-use authorization is
implemented. Further integration/query capabilities require separate approval.
