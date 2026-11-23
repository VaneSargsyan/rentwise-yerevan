# Phase 3 Step 2: read-only SPARQL query layer

This step adds a fixed, parameterized RDFLib query layer over the existing ontology
v0.1.0. It does not change the ontology vocabulary, Turtle artifact, namespaces,
identifiers, geographic references, governance state or the 1,035-triple design.
The ontology builder, artifact, verification CLI and Step 1 documentation were
inspected before implementation. Existing RDFLib dependencies are reused unchanged.

## Safe verification and CLI

From the repository root:

```sh
backend/venv/bin/python -B scripts/query_rental_ontology.py demo
```

This demonstrates every fixed query using the verified local artifact. It reads
local files and an in-memory RDF graph only. No database, network request, ontology
write, permission registration, authorization, real-listing retrieval, CSV export,
OWL inference, ML, API or frontend integration occurs.

Other read-only examples:

```sh
backend/venv/bin/python -B scripts/query_rental_ontology.py districts
backend/venv/bin/python -B scripts/query_rental_ontology.py apartments --district kentron
backend/venv/bin/python -B scripts/query_rental_ontology.py metro --relationship nearby
backend/venv/bin/python -B scripts/query_rental_ontology.py universities --apartment apartment01
backend/venv/bin/python -B scripts/query_rental_ontology.py distances --apartment apartment01
backend/venv/bin/python -B scripts/query_rental_ontology.py coordinates --reference-id local:metro:01
backend/venv/bin/python -B scripts/query_rental_ontology.py evidence --reference-id osm:relation:16017332
backend/venv/bin/python -B scripts/query_rental_ontology.py tiers
backend/venv/bin/python -B scripts/query_rental_ontology.py tier-definitions
```

Exit 0 means a successfully executed fixed query, including a legitimate empty
result. Exit 1 refuses an invalid filter/operation or stale/incompatible artifact.
Argument-parser usage errors exit 2. No CLI option accepts query text, endpoints,
database paths, arbitrary graph input or a write destination. Errors from the query
operation do not echo supplied values or raw graph data. An invalid CLI choice is
handled by argparse before execution.

## Fixed operations and expected baseline results

| Operation | Parameters | Meaning | Baseline rows |
|---|---|---|---:|
| `districts` | none | All explicit administrative district IDs, project slugs and Armenian labels | 12 |
| `apartments` | required `district`; optional `apartment` | Synthetic listing/apartment records with explicit district membership, optional area/rooms/floor/rent | 1 for Kentron; 0 for the other districts |
| `metro` | optional `apartment`, `reference_id`, `relationship` | Explicit `nearestMetro` or `nearbyAmenity` associations to a typed metro station | 1 nearest; 0 strictly nearby |
| `universities` | optional `apartment`, `reference_id`, `relationship` | Explicit `nearestUniversity` or `nearbyAmenity` associations to a typed university | 1 nearest; 0 strictly nearby |
| `distances` | optional `apartment`, `reference_id` | Stored proximity observations, targets, origin/target location IDs, distance/unit, method, radius, rounding and uncertainty | 3 |
| `tiers` | optional `apartment` | Explicit apartment tier assignments and hypothesis/calibration metadata | 1, unassessed |
| `tier-definitions` | none | All preliminary tier vocabulary individuals, without implying assignment | 4 |
| `coordinates` | optional `reference_id` | Per-place coordinates, identity/coordinate status, dates and snapshot/audit provenance | 34 |
| `evidence` | optional `reference_id` | Public source access/comparison metadata attached to reference coordinates | 38 source links, not 38 distinct places |

`--district` accepts one of the twelve existing project slugs, not a free-text label
or a government code. `--apartment` accepts a synthetic local token such as
`apartment01`, resolved only in the existing synthetic namespace. `--reference-id`
accepts an existing-format local public token or OSM type/ID identifier, not an
arbitrary URI. A syntactically valid absent identifier returns no rows.
`--relationship` is `nearest` or `nearby`; omission returns both kinds of explicit
assertion, with the actual predicate projected as `relation`. Unsupported parameters
for a query are refused. Demo takes no filters and uses Kentron for its apartment
example.

## Security and graph lifecycle

`backend.app.knowledge.rental_queries.OntologyQueries.from_artifact()` reads the
local Turtle bytes, compares them exactly with the existing audited ontology builder,
then parses those bytes with the Turtle parser into an in-memory graph. A stale or
modified artifact is refused; it is never silently rewritten. The existing builder
verifies reference audit integrity and snapshot fingerprints without database access.

`run(operation, **parameters)` selects one of nine constant SELECT query templates.
RDFLib `prepareQuery` prepares only those constants, cached lazily by operation.
Validated filters become RDF URI terms through `initBindings`; user values are
never concatenated/interpolated into SPARQL source. There is no arbitrary SELECT,
UPDATE, SERVICE, FROM or remote-store interface. No query string, predicate, prefix,
operator, sort expression or endpoint is accepted from the caller.

The graph constructor is available for controlled synthetic tests/development only.
It requires an in-memory RDFLib graph, checks the ontology version, and refuses
explicit RentalListing, Apartment or ProximityObservation resources without both
the existing synthetic namespace and `isSynthetic=true`. It copies the input graph
into an owned memory snapshot so later changes to the caller's graph cannot alter
results. No query mutates that snapshot. Projection is limited to the fixed SELECT
columns; extra raw description/contact predicates are not returned.

These safeguards are not authorization for real RDF data or a semantic proof that
arbitrary caller annotations are true. In-process application code can mutate Python
objects; a synthetic annotation is not a permission grant. The public CLI accepts
only the locally verified artifact. Future real-listing mapping/querying still needs
the existing exact permission/run/observation/verification/authorization gate and a
separately reviewed data bridge. This step provides no such bridge.

## Semantics and limitations

Association queries and distance queries are intentionally separate. A
`nearbyAmenity` edge is an explicitly modeled qualitative relationship, not a
measurement or automatic threshold test. `nearestMetro`/`nearestUniversity` say
nearest within the selected reference set and do not entail nearby or accessible.
The baseline artifact has nearest relationships but no `nearbyAmenity` edges, so
strict nearby queries return an empty result. Distances are not used to manufacture
those missing edges.

Distance queries retrieve existing `ProximityObservation` assertions. They do not
compute distances, change targets, perform geocoding or supply missing relationships.
The `unit` binding is explicitly `km`, reflecting the ontology's
`straightLineDistanceKm` predicate, not an invented unit stored as new graph data.
The stored method is `straight_line_haversine`, with radius 6371.0 km and three
reported decimals. Results are synthetic-origin calculations against unverified
reference targets, not surveyed distances, routes, walking/driving/public transport
distances, travel times or service guarantees. The origin and target coordinate
assertion IDs and input uncertainty are returned to preserve context.

Coordinate queries retain all **34 current reference coordinate statuses as
unverified**. The **12 confirmed identities** remain separate. Passed snapshot
structural integrity is not independent coordinate verification. Unknown original
acquisition and independent verification dates return JSON null; dates are not
inferred or filled. The source-evidence query retains recorded access failures,
identity-only results and four numeric comparison points as evidence. Comparisons
never replace stored coordinates or upgrade verification status. Source URLs are
public reference provenance, never fetched by queries.

Assigned tiers are explicit uncalibrated hypotheses, not verified fair-price
assessments. The synthetic apartment remains `UnassessedLocationTier`; querying the
four definitions does not assign the other categories. No tier thresholds, ranking,
premiums, price inference, automatic classifications or OWL reasoning are added.
Missing edges produce empty results; optional values such as missing floor or dates
remain null. RDF's open-world absence is not proof that an amenity or relationship
does not exist outside this graph. Type assertions are matched explicitly; class
membership is not inferred through a reasoner.

## Reproducibility and result format

Each result reports query-layer version 1, ontology version 0.1.0, the owned graph's
deterministic Turtle SHA-256, operation, validated parameters, ordered projected
columns, row count, rows and a query-specific interpretation. It states read-only,
synthetic rental examples only, no database/network access, no graph mutation and
no production valuation. It includes no current timestamp, random identifiers,
filesystem path or host information.

Bound URIs serialize as `{type: "uri", value: ...}`. Literals serialize with exact
RDF lexical value, datatype IRI when explicit, and language tag; missing optional
bindings are null. Decimal values remain strings with datatype information rather
than being converted to lossy JSON binary floats. Unicode Armenian labels are
preserved. Zero floors remain the literal `0`, not a missing value.

Every SELECT is DISTINCT and declares ORDER BY. A final canonical JSON row sort
provides a total deterministic order, including ties/optional values, independent
of RDF triple insertion order and hash seed. This final order is not a numeric
ranking by distance, price or importance. Demo operation names and JSON keys are
sorted. Separate-process tests verify identical CLI bytes for different hash seeds.

The pinned RDFLib/Pyparsing combination may emit dependency deprecation warnings
while running unittest. Tests and query semantics pass; no unrelated dependency
upgrades or global warning suppression were introduced.

## Validation and next boundary

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_governance_migrations backend.tests.test_source_permissions backend.tests.test_observation_verification backend.tests.test_feature_authorization backend.tests.test_wse_ingestion backend.tests.test_phase2_extraction backend.tests.test_phase2_geography backend.tests.test_reference_audit backend.tests.test_phase2_readiness backend.tests.test_rental_ontology backend.tests.test_rental_queries -v
```

The 18 new tests cover district coverage/filtering, nearest versus nearby edges,
university/reference filters, stored distance values/units, explicit tier assignments
and definitions, all unverified coordinates, public evidence metadata, missing
relationships/optional values, injection refusal, prepared/bound parameters,
synthetic-only resources, no-example graphs, graph-order/process determinism,
unchanged graphs/artifact bytes, database/network/update absence, projection privacy,
CLI behavior and import without I/O. The previous 156 tests remain unchanged.

Phase 3 Step 3 and real-data integration remain deferred pending separate approval.
