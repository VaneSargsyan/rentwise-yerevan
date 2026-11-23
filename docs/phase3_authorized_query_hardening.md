# Phase 3 integration hardening Step 1: authorized SELECT interface

This narrow change addresses the final audit's two findings: the existing query
facade intentionally accepts synthetic RDF only, and joining observation distances
through a shared apartment can multiply rows across observations/runs. It adds a
separate permission-gated query entry point and observation-scoped query patterns.
It does not modify the original ontology, bridge, synthetic query facade or versioned
Turtle artifact. No Phase 4 statistics or ML are implemented.

## Separate interfaces and trust boundary

`OntologyQueries` and `scripts/query_rental_ontology.py` retain their existing
synthetic-only behavior. Their nine operations and result shapes are unchanged.
They continue to reject authorized observation graphs rather than relabeling real
observations as synthetic.

The new entry point is
`backend.app.knowledge.authorized_queries.query_authorized_ontology`. It requires:

- Explicit existing database path, selected completed run ID and authorization ID.
- Educational purpose, timezone-aware evaluation time and existing use declarations.
- One fixed operation and its allowed filters.

It accepts **no graph, serialized RDF, graph URI, cached report, authorization token
or graph callback**. Every call invokes the existing permission-gated ontology
bridge anew and privately queries the resulting in-memory graph. The function
returns only the query report, never a graph handle for later reuse. This avoids
an insecure public `from_graph` path based on forgeable RDF provenance assertions.

All nine operations, including public reference/district metadata operations, require
successful current bridge eligibility before any rows are returned. Missing or
invalid permission/verification/authorization, stale run material, replaced grants
and incompatible memberships deny the request. There is no fallback to the synthetic
graph or to arbitrary in-memory RDF. A denied context returns empty rows and reason
codes; malformed input/provenance fails with an error.

The new entry point also reuses the existing alias-aware database-path protection
**before** building a graph: production `DB_PATH` and paths identified by
`RENTWISE_STAGE_DB`/`RENTWISE_REPLAY_DB` are rejected, including resolved aliases.
The helper's `write=True` path-validation option selects these protections only;
no writable SQLite connection is opened. The bridge itself still uses its original
single `mode=ro`, `query_only` extraction snapshot. Unknown project copies cannot
be identified automatically: use explicitly chosen temporary fixtures in this step,
and do not change protected environment variables to bypass the guard.

Python application internals are trusted code, not an adversarial sandbox. Private
query helpers, monkeypatching or modifying module constants are not public access
interfaces. Tests exercise private prepared queries on controlled synthetic unions
to prove query isolation, not to authorize or accept externally supplied graphs.

## Point-in-time eligibility and cached graphs

Every invocation re-extracts and rechecks permission, selected run, exact observation
membership, current technical verification/material hash, geographic references
and audit consistency through the existing bridge. No graph or decision is cached.
Only constant prepared SELECT plans are cached; these contain no data or grant.

`evaluated_at` must represent the actual intended use time. As in existing governance,
this deterministic API does not authenticate the caller's clock or replace it with
the wall clock. Supplying an old time is not a supported way to claim continuing
permission. The returned rows and any previously created graph are point-in-time
results; neither creates a continuing entitlement. Cached graphs must not be reused
without renewed eligibility checks. A concurrent change after the read snapshot
will be seen by the next invocation; the current report remains a snapshot, not a
perpetual guarantee. There is no export, persistence or background query capability.

## Observation/run-scoped queries

Listing-bearing queries bind the exact dataset context returned by the bridge,
selected run ID, authorization ID, purpose and evaluation time using RDFLib
`initBindings`. Their shared pattern requires:

1. Membership in that exact `bridge:DatasetBuild`.
2. A listing's `bridge:inRun` and `bridge:authorizedBy` matching the dataset context.
3. Its explicit observation ID and technical verification link.
4. The verification's exact observation link and matching material hash.

The mandatory `ingestion_run_id` context is the run filter; changing runs requires
a new bridge/eligibility evaluation. Optional `observation_id` filters narrow only
within those authorized members. `listing_id` is a namespaced source ID such as
`wse:1`, rather than the synthetic facade's example-local apartment token.

Distance selection follows:

```text
selected dataset → member listing observation → bridge:calculatedProximity
```

It never discovers distances via the apartment's unscoped
`rw:hasProximityObservation` collection. One listing observation therefore cannot
borrow another observation's distances, even when both describe the same apartment.
The projection includes observation ID, run ID, authorization ID, verification ID
and proximity resource. DISTINCT removes duplicate bindings without collapsing
different observations' legitimate distance records.

Tests demonstrate six distance rows for two observations with three calculations
each, rather than the twelve rows of an apartment-wide cross join. Separate tests
union historical/current-run graphs and separate authorization graphs: dataset/run/
authorization binding selects exactly the intended three distance records. The
public API still refuses stale earlier runs and never accepts such caller unions.

Metro/university association queries also require an observation-specific calculated
proximity target and origin, in addition to the explicit nearest/nearby relation.
They do not infer a qualitative nearby edge from distance. This is a conservative
scope requirement: an unscoped apartment-only nearby edge without observation
provenance is not enough. Missing relationships remain absent; the current bridge
asserts nearest relations only and no value-tier assignments.

## Operations and results

| Operation | Allowed filters | Baseline synthetic authorized fixture |
|---|---|---:|
| `apartments` | Required `district`; optional `listing_id`, `observation_id` | 1 for Arabkir |
| `metro` | `listing_id`, `observation_id`, `reference_id`, `relationship` | 1 nearest, 0 strict nearby |
| `universities` | Same as metro | 1 nearest |
| `distances` | `listing_id`, `observation_id`, `reference_id` | 3 |
| `tiers` | `listing_id`, `observation_id` | 0; no inferred assignments |
| `tier-definitions` | none | 4 uncalibrated hypotheses |
| `districts` | none | 12 |
| `coordinates` | `reference_id` | 34, all unverified |
| `evidence` | `reference_id` | 38 public source links |

Fixed SELECT source is assembled only from developer-owned constant fragments and
allowlisted schema names. No user value is concatenated into SPARQL. Parameters are
validated and bound as RDF terms. Arbitrary queries, endpoints, predicates, update
commands and unknown filters are refused. The metadata operations reuse the original
fixed query templates only after eligibility has passed.

Every query has ORDER BY and DISTINCT. Final rows receive a canonical JSON sort to
give a deterministic total order for optional values/ties. This is not numeric price
or distance ranking. RDF literals retain lexical values/datatype/language; optional
values are null. Reports include explicit context, graph fingerprint, controlled
eligibility/exclusion reasons, uncertainty and read-only flags. No raw descriptions,
contacts, permission correspondence or private evidence references are projected.
Apartment query rows deliberately contain authorized analytical fields, including
asking rent; this is a local read-only query interface, not a publication/export API.

All **34 reference coordinate statuses remain unverified**. Identity confirmation,
structural integrity and technical eligibility do not upgrade coordinate accuracy.
Haversine distances remain straight-line kilometers, not walking, driving or transit
measurements. Tiers remain uncalibrated hypotheses, not fair-price assessments.
Observation counts do not establish physical-property identity, long-term duration,
sample representativeness or real-data readiness.

## CLI and safe verification

The new CLI has no graph input, export, cache, endpoint or write option. All context
arguments are required, and each invocation performs fresh eligibility checks.

For an explicitly selected temporary database with existing synthetic authorization:

```sh
backend/venv/bin/python -B scripts/query_authorized_ontology.py distances \
  --db "$RENTWISE_DATASET_DB" \
  --run-id "$RENTWISE_RUN_ID" \
  --authorization-id "$RENTWISE_AUTHORIZATION_ID" \
  --purpose statistical_analysis \
  --evaluated-at "$RENTWISE_EVALUATED_AT" \
  --noncommercial --exclude-personal-data
```

Optional examples include `--observation-id o1`, `--listing-id wse:1`,
`--reference-id local:metro:01` and, for apartments, `--district arabkir`.
Presentation additionally requires `--attribution`. Operation filters must match the
table. Exit 0 is a successfully eligible query (including legitimately zero rows),
2 is an evaluated authorization denial, and 1 is a refused operation/input/schema/
path. Argparse usage errors exit 2. Generic operation errors do not echo rejected
filter values.

A safe verification command requiring no existing project database or permission is:

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_authorized_queries -v
```

All new tests use synthetic temporary databases, grants, observations and authorizations.
No actual WSE permission or real-data authorization is registered. No production,
original staging or replay database is opened or queried by this work.

## Test execution and boundaries

The 20 new tests cover all nine operations, unchanged synthetic behavior, explicit
observation/run/source filters, rejection of graph/cached inputs, denied metadata
operations, fresh permission and verification checks, ambiguity/replacement/expiry,
cross-run and cross-observation isolation, missing relationships, preserved uncertainty,
safe binding/injection rejection, one read-only database connection, protected path
aliases, deterministic process output, privacy, authorization context isolation and
import without I/O.

The existing 194 tests remain unchanged. One legacy WSE regression hashes a
production file by default. For this step's full-suite execution, its module-level
`DB_PATH` and the Phase 1 production guard's corresponding path are temporarily
patched in memory to a synthetic temporary SQLite stand-in. The original test files
are not edited or skipped; the byte-immutability and production-rejection assertions
execute against that stand-in. This avoids reading the actual production database.
No protected database inspection or permission mutation is needed to run the new
focused verification command above.

The authorized query implementation is an integration hardening step only. Passing
synthetic tests demonstrates implementation behavior, **not real-data readiness**.
Phase 4 statistical work and any further operational integration remain deferred
pending separate approval.


## Final currency/floor/freshness hardening

Authorized-query version 2 adds optional currency provenance columns to `apartments`:
`originalCurrency`, `originalPrice`, `fxRate`, `fxUnit`, `fxDate`, `fxSource` alongside
`monthlyRentAMD`. These are existing observation-level RDF literals, not new FX
calculations. AMD observations retain null FX bindings. Existing columns, filters,
observation/run scoping, and the separate synthetic interface remain unchanged.
See [the final hardening verification notes](phase3_currency_floor_freshness.md).
