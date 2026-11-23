# Phase 5 Step 3: synthetic coordinate contract and polygon lookup

This is a strictly offline, invented-geometry research engine. No actual Yerevan
administrative polygons, real listing positions or project reference coordinates
are read or asserted. It does not calculate distances, train/load models, open
SQLite, contact services, modify governance records, or connect to any API or UI.
All results keep real-data eligibility, independently verified coordinates and
coordinate valuation disabled, even for a successfully resolved synthetic point.

## Architecture and compatibility

The existing Phase 2 geographic utility, ontology contracts, readiness evaluator,
manifest schema and synthetic test conventions were inspected as source before
implementation. The new module imports only the pure readiness/UTC/schema helpers,
Pydantic and standard-library math/serialization. It deliberately does not import
the Phase 2 geography module, database repositories, reference auditor, ontology
builder, analytics or ML modules: those are unnecessary to this toy engine.
No new dependency or change to legacy services, APIs, ML or frontend is required.

The ontology's distinction between a coordinate assertion and physical verification
is preserved. A synthetic polygon assignment is not an assertion about any of
Yerevan's 12 real districts. Identifiers such as `synthetic-district-alpha` have no
municipal meaning or crosswalk to the existing administrative-district resources.

## Coordinate contract v1.0.0

Coordinates have strict named `latitude` and `longitude` numeric fields, WGS84
`crs="EPSG:4326"`, explicit `axis_order="latitude_longitude"`, schema version,
synthetic-only input kind, provenance and verification metadata. The provenance
includes an opaque synthetic ID, `source="invented_fixture"`, the synthetic
creation method/time and SHA-256 binding the named axes, CRS and numeric values.
Strict finite latitude/longitude bounds are [-90,90] and [-180,180]. Boolean values,
numeric strings, NaN/infinity, nested/malformed values, unknown fields, unsupported
CRS/schema and a declared reversed axis order are refused. No CRS transformation,
geocoding, coordinate repair or geographic default is supplied.

A coordinate hash binds the actual numeric values to their declared provenance.
Swapping two valid-range numbers without changing that evidence is rejected as
`coordinate_provenance_hash_mismatch`. **It is impossible to detect every swapped
pair from numbers alone** when both values lie within valid ranges and the caller
supplies new matching provenance. Such a point is never automatically reversed;
it can simply be outside the supported polygons. Source verification is required
to detect a wrong-but-plausible position. The hash is not a signature.

The only allowed verification states are `unverified` and `synthetic_verified`.
The latter needs an opaque synthetic evidence ID and verification time no earlier
than provenance recording. It is an invented evidence assertion, not independent
verification of a real position. Unsupported `independently_verified` claims are
rejected by this synthetic schema. Missing provenance/evidence produces an explicit
blocked result. Unverified coordinates are blocked by default. The pure lookup
allows `require_verified=False` for explicitly syntactic toy experiments only;
this never establishes real verification. The readiness bridge always requires
synthetic verification and also checks evidence availability at evaluation time.

## Boundary contract and topology

The boundary dataset is versioned, explicitly synthetic, EPSG:4326 and named-axis.
Each district has one or more polygon components; each component has one exterior
ring and zero or more interior holes. Vertices are named latitude/longitude objects,
not ambiguous positional arrays. Rings must be explicitly closed; the engine never
adds or repairs a closing vertex. Winding direction and starting vertex are not
semantically significant.

Validation rejects zero-area, duplicate-vertex, zero-length, self-crossing,
self-touching or backtracking rings. Holes must lie strictly within their exterior,
without touching/crossing it; overlapping, nested or touching holes are rejected.
Components within a district must have disjoint filled interiors and boundaries.
An island component strictly inside another component's hole is allowed. Cross-
district overlaps and shared boundaries are supported as ambiguity to report,
not automatically repaired. Duplicate district IDs are invalid.

This is **local planar topology**, not a general geodesic GIS library. Each polygon
edge is a straight segment in the longitude/latitude plane. Datasets spanning
more than 20 degrees on either axis, reaching |latitude| >= 85 degrees, or crossing
the antimeridian are unsupported. Schema/resource limits include 30 districts,
20 components per district, 20 holes per component, 200 vertices per ring and a
1,000-vertex dataset cap. These are toy-engine support limits, not geographic facts.
Real-world boundary ingestion and a reviewed robust GIS implementation are deferred.

## Point-in-polygon semantics

The engine converts each validated number's decimal float representation into
an exact Fraction. Orientation, segment intersection, boundary membership and
ray-crossing predicates then use exact rational arithmetic. This prevents an
arbitrary epsilon from snapping nearby points onto an administrative border.
It does not increase input measurement accuracy or recover precision already lost
in floating-point input. No GPS uncertainty or survey tolerance is inferred.

Interior lookup excludes hole interiors. Both exterior edges and hole edges count
as boundaries. The deterministic outcomes are:

| Outcome | Meaning |
|---|---|
| resolved | Strictly inside exactly one district, on no district boundary |
| outside_coverage | In no filled polygon, including hole interiors |
| ambiguous_boundary | On any polygon boundary, even a single outer edge; no assignment |
| overlapping_districts | Strictly inside two or more districts; no assignment |
| invalid_coordinate | Malformed values/contract, unsupported CRS/order or provenance hash mismatch |
| unsupported_geometry | Invalid topology, unsupported geometry domain, or unverified boundaries |
| insufficient_evidence | Missing coordinate or synthetic verification/provenance evidence |

Multiple interiors take precedence over boundary ambiguity; both interior and
boundary hit lists remain in evidence. A point inside one district but on another's
boundary remains ambiguous. There is no nearest-center fallback, distance tie-break
or district-name priority. Candidate IDs are sorted for deterministic output.
Only `resolved` may carry a `district_id`; all other outcomes return null.
Dataset ID/version/hash and coordinate status/hash are returned where validation
reached those stages. Invalid coordinates do not cause the engine to invent
unassessed geometry metadata.

Boundary SHA-256 canonicalization rotates/reverses rings without changing vertex
adjacency, and sorts holes, components and district records. Sorting vertices
independently would change geometry and is never done. Equivalent orientation,
starting vertex and collection ordering produce identical fingerprints/results.
Public entry points revalidate Pydantic instances to catch nested-container edits;
inputs are never mutated. Unknown input fields/text are not echoed in errors.

## Geographic feature manifest v1.0.0

The strict manifest links the coordinate assertion with boundary/reference IDs,
versions, fingerprints, evidence and verification/coverage status. It declares:

- administrative district: point-in-polygon, identifier unit;
- nearest metro, nearest university and city-center distances: Haversine, kilometers,
  straight-line semantics and Earth radius 6371.0 km;
- explicit distance scope: the selected approved reference subset, not an exhaustive
  nearest-amenity claim;
- required coordinate provenance, approved boundaries/reference coverage, source
  permissions, exact membership, feature authorization, eligible cohort and model.

These are **definitions only**: no distance value or real reference is calculated.
Missing definitions, omitted dependencies, unsupported methods/units/radius and
arbitrary target-derived features are rejected. The synthetic reference fingerprint
is an invented dependency token from the existing readiness fixture, not a loaded
coordinate file. Coverage may be complete for the invented fixture or an explicitly
declared subset; unknown coverage blocks readiness. Subset coverage does not become
complete real-world coverage. Future adapters must explicitly map these definitions
to the existing Phase 2 field names and retain reference scope/fingerprints.

## Readiness integration

`assess_geographic_readiness` calls the existing offline evaluator for coordinate-
based public-serving readiness. It cross-checks feature bindings against the actual
invented boundary fingerprint and selected cohort/reference/boundary records.
Evidence IDs, versions, coverage, coordinate assertions and availability timestamps
must agree. Selected cohort/model IDs and an optional predecessor manifest can be
passed through, preserving Step 2's append-only revision checks.

Missing/unverified/incompatible geographic data, changed versions, withdrawn artifact
assertions, revoked observations, expired/withdrawn permissions and invalid cohorts/
models block readiness. No manifest is modified and no permission is registered.
The wrapper uses Step 2 state precedence and retains dependency reason codes.
An invented point may resolve geometrically while its dependency state is withdrawn;
geometry alone is not a permission check. A successfully resolved result therefore
must never be used as authorization to process real data.

The positive example is internally consistent invented evidence only:

    state=eligible
    operational_authorization=false
    real_data_eligible=false
    real_coordinates_verified=false
    coordinate_valuation_enabled=false
    distances_calculated=false

`synthetic_verified` is not a promotion of any current project coordinate. All 34
existing geographic references remain unverified and untouched. No approved Yerevan
boundary dataset or coordinate-based valuation is created by this work.

## Fixtures, preview and tests

Fixtures draw invented rectangles/holes near (10N,20E), not Yerevan district
boundaries. They demonstrate alpha/beta districts, a disconnected component, a
shared border and a gamma overlap. Only opaque synthetic identities are used.

Safe offline command from repository root:

    backend/venv/bin/python -B scripts/preview_synthetic_geometry.py --scenario all

Use `--json` for typed full reports. The CLI accepts only built-in scenario names,
not coordinates, paths, external polygons, database handles or model artifacts.
It has no write/export option and consults no runtime clock.

Focused tests:

    backend/venv/bin/python -B -m unittest backend.tests.test_synthetic_geometry -v

Tests cover topology, boundaries/holes/components, swaps and strict CRS/provenance,
nonfinite values, exact near-edge behavior, deterministic orientation/order,
readiness invalidation, privacy and I/O guards. A fresh subprocess verifies that
no geographic loader, database repository, ontology or ML module is imported.

Only existing regression tests may read checked-in geographic references, as
explicitly approved. New engine/preview/tests never read those files. Database
regressions use synthetic temporary databases; the legacy production byte-check
is redirected at runtime to a temporary synthetic stand-in with both path constants
patched. Existing tests are not edited or skipped and project databases stay closed.

## Remaining blockers

Future real use needs separately authorized processing, source-position provenance
and accuracy assessment, approved/licensed district boundaries, CRS/topology and
coverage verification, an explicit policy for uncertain border points, independently
reviewed amenity positions/representatives, stable ontology district crosswalks,
real-world model validation and operational revocation enforcement. Authoritative
geography cannot be inferred from a nearest center or heuristic location score.
No API/ML/frontend wiring is included. Phase 5 Step 4 awaits separate approval.
