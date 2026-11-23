# Phase 3 Step 1: initial municipal rental ontology

This is an offline RDF/OWL design for Yerevan long-term apartment rental research,
version **0.1.0**. It is a project vocabulary, not an official municipal standard,
a pricing model, an authorization mechanism, or evidence of property authenticity.
The Turtle artifact is `data/ontology/yerevan_rentals_v0_1_0.ttl`.

The existing README/backend structure, Phase 2 extraction/geography/readiness
and reference-audit documentation, permission connection guard, and feature-build
evaluator were inspected before implementation. The builder lives under
`backend/app/knowledge/`, separated from the FastAPI application and existing
valuation/ML services. It has no startup hook, database argument, listing importer,
query endpoint or scheduled task.

## Dependencies and verification

RDFLib was not installed in `backend/venv` before this step. **RDFLib 7.1.4** was
installed into that project environment only, with its new transitive dependency
**isodate 0.7.2**. Both are pinned in `backend/requirements.txt`; the existing pinned
pyparsing satisfies RDFLib's other dependency. No global/unrelated Python environment
or package-manager upgrade was performed. The pin is a reproducible Python 3.9
compatible project choice, not a claim to use the newest RDFLib release.

The dependency is used for in-memory graph construction, typed literals, parsing
and serialization validation. RDFLib's SPARQL support is not invoked. Reference
material: [RDFLib project/package documentation](https://pypi.org/project/rdflib/7.1.4/)
and [W3C OWL 2 Primer](https://www.w3.org/TR/owl2-primer/). The implementation imports
no remote ontology and dereferences no external RDF vocabulary/source URLs.

Read-only verification from the repository root:

```sh
backend/venv/bin/python -B scripts/verify_rental_ontology.py
```

This reconstructs the expected graph in memory, parses the local Turtle artifact
and checks exact bytes, reporting its version, triple count and SHA-256. It does not
rewrite the artifact, connect to any database, import listings, query SPARQL or use
the network. Exit 0 means an exact artifact match, 2 a parseable byte mismatch, and
1 a refused malformed/missing artifact or failed reference audit. `--artifact PATH`
selects a local artifact to verify; it is not a write option.

## Namespaces, identity and versions

| Purpose | Namespace/identifier |
|---|---|
| Schema | `urn:rentwise:yerevan:ontology:` (`rw:`) |
| Ontology identity | `urn:rentwise:yerevan:ontology` |
| Version IRI | `urn:rentwise:yerevan:ontology:version:0.1.0` |
| Districts, public references, evidence and snapshots | `urn:rentwise:yerevan:resource:` |
| Invented rental examples only | `urn:rentwise:yerevan:synthetic:` |

Project URNs are identifiers, not claims that a web namespace has been registered
or that this is a government-issued ontology. Existing public reference IDs remain
literal `localReferenceId` values and stable reference URI suffixes. No `owl:sameAs`
assertion conflates a local representative with a building, entrance or university
institution as a whole.

Point resources remain stable; each coordinate assertion is represented by a
`GeographicLocation` whose URI includes both reference and audit manifest hashes.
A later audit therefore need not overwrite an old coordinate assertion/status.
The attached `ReferenceSnapshot` records those exact hashes and historical audit
date. This supports explicit provenance; hashes are not signatures and do not
establish truth or permission.

## Classes

| Class | Meaning |
|---|---|
| `RentalListing` | A rental listing observation, distinct from the physical apartment |
| `Apartment` | A property potentially described by multiple observations |
| `AdministrativeDistrict` | One of the twelve canonical Yerevan districts |
| `MetroStation` | Public metro representative point, potentially different from an entrance |
| `University` | University representative from the existing curated reference subset |
| `CityCenter` | Project-defined Republic Square representative, not an official centroid |
| `GeographicLocation` | A coordinate assertion with provenance and a separate verification status |
| `ValueTier` | Uncalibrated qualitative location/value research hypothesis |
| `Place` | Common parent of apartments, districts, amenities and center points |
| `Amenity` | Parent of metro and university reference classes |
| `ProximityObservation` | Explicit target and distance calculation for an apartment |
| `CoordinateEvidence` | Source URL, source kind, date and access/comparison result |
| `ReferenceSnapshot` | Reference/audit hashes, audit date and structural-integrity result |

`RentalListing` and `Apartment` are disjoint. `MetroStation` and `University` subclass
`Amenity`, which subclasses `Place`. Apartments, districts and city centers also
subclass `Place`. Coordinates do not determine a district or imply a verified place.
District instances have no invented centroids, boundaries or apartment coordinates.

## Object properties

Every object property has a single declared domain and range:

| Property | Domain → Range | Interpretation |
|---|---|---|
| `describesApartment` | RentalListing → Apartment | Observation/property distinction |
| `locatedInDistrict` | Apartment → AdministrativeDistrict | Explicit membership assertion |
| `hasLocation` | Place → GeographicLocation | Contextual coordinate assertion |
| `nearbyAmenity` | Apartment → Amenity | Optional qualitative proximity assertion; no threshold |
| `nearestMetro` | Apartment → MetroStation | Nearest within the specified metro reference set |
| `nearestUniversity` | Apartment → University | Nearest within the curated university reference set |
| `hasProximityObservation` | Apartment → ProximityObservation | Links an apartment to a calculation |
| `proximityTarget` | ProximityObservation → Place | Exact reference point used |
| `usesOriginLocation` | ProximityObservation → GeographicLocation | Exact apartment coordinate assertion used |
| `usesTargetLocation` | ProximityObservation → GeographicLocation | Exact reference coordinate assertion used |
| `hasValueTier` | Apartment → ValueTier | Explicit preliminary hypothesis, not an inferred price |
| `fromReferenceSnapshot` | GeographicLocation → ReferenceSnapshot | Coordinate/status provenance |
| `hasCoordinateEvidence` | GeographicLocation → CoordinateEvidence | Source evidence without a verification upgrade |

`nearestMetro`/`nearestUniversity` are deliberately **not** subproperties of
`nearbyAmenity`: nearest does not establish that a place is nearby, accessible or
within an unstated distance. No distance-based classification or property-chain
inference is implemented. The example uses explicit proximity observations.

## Datatype properties

Every datatype property is declared with its domain, range and explanatory comment
in the artifact. The principal groups are:

| Domain | Properties and ranges |
|---|---|
| Apartment | `areaSqm` decimal; `rooms`, `totalFloors` positiveInteger; `floor` nonNegativeInteger (zero preserved) |
| RentalListing | `monthlyRentAMD` decimal, monthly asking rent rather than fair rent |
| GeographicLocation | `latitude`, `longitude` decimal; `coordinateStatus` string; `originalAcquisitionKnown` boolean; `originalAcquiredOn`, `coordinateVerifiedOn`, `auditEvidenceAcquiredOn` date |
| Place | `identityStatus`, `localReferenceId` string |
| AdministrativeDistrict | `districtSlug` string |
| CoordinateEvidence | `sourceURL` anyURI; `sourceKind`, `accessResult` string; `accessedOn`, `sourcePublishedOn` date; `comparisonLatitude`, `comparisonLongitude` decimal |
| ReferenceSnapshot | `referenceSHA256`, `auditSHA256` string; `auditDate` date; `structuralIntegrity` string |
| ProximityObservation | `straightLineDistanceKm`, `earthRadiusKm` decimal; `distanceMethod`, `inputAccuracy` string; `distanceRoundingDecimals` nonNegativeInteger |
| ValueTier | `hypothesisOnly` boolean; `marketCalibrationStatus` string |

`rw:isSynthetic` is an annotation property applied to invented example resources.
Labels and limitations use standard RDF Schema annotations. No contact fields,
raw descriptions, personal information, private evidence references or arbitrary
real listing URLs are represented.

These OWL domain/range axioms describe inferential meaning. They are **not**
closed-world input validation, required-field constraints or access controls.
Missing values are omitted rather than represented by the string `null`. Absence
of a date is not a known date or evidence of verification. Actual numeric ranges,
floor consistency, privacy, eligibility and currency provenance remain responsibilities
of the existing ingestion/governance/Phase 2 code. No OWL reasoner, SHACL validator,
property cardinality enforcement or ontology consistency proof is added here.

## Twelve districts

The stable project district URI convention is
`urn:rentwise:yerevan:resource:district:<slug>` with Armenian labels matching the
existing Phase 1 controlled vocabulary. Slugs are project identifiers, not official
municipal codes.

| Slug | Armenian label |
|---|---|
| `avan` | Ավան |
| `arabkir` | Արաբկիր |
| `ajapnyak` | Աջափնյակ |
| `davtashen` | Դավթաշեն |
| `kanaker-zeytun` | Քանաքեռ-Զեյթուն |
| `kentron` | Կենտրոն |
| `malatia-sebastia` | Մալաթիա-Սեբաստիա |
| `nor-nork` | Նոր Նորք |
| `nork-marash` | Նորք-Մարաշ |
| `nubarashen` | Նուբարաշեն |
| `shengavit` | Շենգավիթ |
| `erebuni` | Էրեբունի |

## Preliminary location/value tiers

Four `ValueTier` vocabulary individuals are defined:

- `MetroProximityResearchTier`: a possible metro-oriented research hypothesis.
- `UniversityProximityResearchTier`: a possible university-oriented research hypothesis.
- `CentralityResearchTier`: a possible city-center-oriented research hypothesis.
- `UnassessedLocationTier`: no location/value hypothesis has been assigned.

They are non-ordinal, potentially overlapping **provisional research categories**,
not market-estimated premium/budget bands. All carry `hypothesisOnly=true` and
`marketCalibrationStatus="not_calibrated"`. There are no numeric boundaries, rent
multipliers, tier ordering, automatic classifications or inference that location
alone determines fair rent. The synthetic apartment receives only the unassessed
tier. The other hypotheses are vocabulary for later review, not empirical findings.

## Geographic provenance and accuracy

The builder runs the existing read-only reference audit and loader, requires passing
integrity and matching reference fingerprints, and carries only the existing active
points: **10 metro, 23 university and 1 city-center representative**. The three
pre-existing excluded Agrarian candidates are not resurrected. No coverage, ID,
name, coordinate or reference JSON/audit record is changed by ontology creation.

All **34 reference coordinates remain `coordinateStatus="unverified"`**. Twelve
reference identities are `identityStatus="confirmed"`, which does not verify their
coordinates. The historical audit date remains 2026-11-13. Original acquisition
dates are unknown, represented by `originalAcquisitionKnown=false` and no invented
original date. No independent verification date is asserted.

Source URLs, source categories, recorded access/attempt dates and access results
come from the local audit manifest. Known public-source comparison coordinates
remain separate evidence literals; they never replace the reference coordinates
or upgrade their verification status. Unknown publication dates remain absent.
Evidence source records are deterministically content-addressed. The ontology does
not contact any of these URLs or copy page bodies/contact information.

Synthetic proximity observations use the existing Haversine helper (radius
6371.0 km, latitude before longitude), unrounded nearest selection with stable ID
ties, and three decimal places in km. They explicitly say
`distanceMethod="straight_line_haversine"`. They establish neither walking/driving
route distance nor travel time, accessibility, service availability, campus entrance
location or verified survey accuracy. Decimal formatting is not an accuracy claim.

## Synthetic examples and authorization boundary

There is exactly one invented rental listing and one invented apartment, with
synthetic location, example monthly AMD rent, area, rooms and floor data. Their
namespace and `isSynthetic=true` annotations explicitly identify them as examples.
The invented apartment is asserted to be in Kentron for demonstration only; that
assertion is not derived from a district centroid or a real listing. Its three
proximity observations are synthetic calculations against public reference data.

Public districts and reference amenity individuals are real reference vocabulary,
not real WSE rental examples. **No WSE listing is imported, read, authorized or
verified.** `build_ontology(include_examples=False)` omits the invented property
and proximity observations while retaining the schema/district/public references.
Importing the module performs no file, database or network I/O; explicit creation
reads only local reference/audit JSON files.

The builder does not accept a database path or a real listing payload. It does not
call existing ingestion/extraction authorization APIs and therefore cannot replace
their gates. Any future real-listing RDF mapping must separately use the existing
permission-gated extraction with exact run/authorization/observation/verification
membership and material hashes; this step intentionally implements no such bridge.
A graph assertion is not a permission grant, technical decision or feature-build
authorization. Legacy status strings remain irrelevant to that boundary.

## Deterministic Turtle and tests

The builder uses RDFLib Graph/URIRef/Literal, deterministic named resources, fixed
version metadata and no blank nodes, clocks or random identifiers. Its serializer
sorts full-IRI RDFLib `n3()` triples into a valid Turtle subset, with a fixed header
and LF newlines. It does not depend on RDFLib prefix grouping or graph iteration
order. Parsing the bytes with RDFLib's Turtle parser must reproduce the exact triple
set. Cross-process/hash-seed tests confirm byte reproducibility under the pinned
runtime. This is a project deterministic serialization, not general-purpose RDF
canonicalization for arbitrary external graphs.

To deliberately regenerate the checked-in ontology during future reviewed design
work, call `turtle_bytes(build_ontology())` and write only the ontology artifact.
The verification CLI never performs that write. Reference/audit changes require
review and explicit artifact regeneration; verification fails on a stale artifact.

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_governance_migrations backend.tests.test_source_permissions backend.tests.test_observation_verification backend.tests.test_feature_authorization backend.tests.test_wse_ingestion backend.tests.test_phase2_extraction backend.tests.test_phase2_geography backend.tests.test_reference_audit backend.tests.test_phase2_readiness backend.tests.test_rental_ontology -v
```

The 14 new tests cover required classes/version, property domains/ranges, twelve
stable districts without centroids, synthetic-only rental instances, uncalibrated
tiers, straight-line proximity semantics, all 34 unverified references, unchanged
public reference values/IDs, evidence metadata, serialization/round-trip/artifact
agreement, cross-process determinism, absent database/network/SPARQL access, import
without I/O, schema-without-examples mode, failed-audit refusal and read-only CLI.
Existing 142 focused/regression tests remain unchanged. No full OWL inference or
reasoner-based consistency validation is claimed.

Phase 3 Step 2, including any query layer or real-data integration, remains deferred
pending separate approval.
