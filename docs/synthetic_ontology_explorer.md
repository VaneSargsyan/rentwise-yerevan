# Step 7 — read-only synthetic ontology explorer

## Scope and existing ontology reused

The explorer is the fifth panel in `/research-demo/`, served only by the existing
opt-in `backend.app.research:create_research_app` factory. It uses the existing
RDF/OWL v0.1.0 vocabulary and `OntologyQueries` prepared-query facade. No new RDF
class/property namespace, valuation model, permission mechanism or graph mutation
endpoint was introduced.

Inspected the full assignment audit/roadmap, ontology builder/artifact/query facade,
authorized bridge, reference definitions, research API/client/controllers, translations,
CSS and existing tests before implementation.

`rental_ontology.build_schema_graph()` exposes the existing deterministic `_schema`
generation: namespaces, class/property axioms, the twelve stable district identities
and four hypothesis tiers. The original audited `build_ontology()` now calls that
same helper before adding its reference snapshot/examples. Its artifact remains
**1,035 triples**, with unchanged SHA-256:

`7075226ed6cff4824ee821665dbea14abcfdcacfd6066322bcee3691cd3452ad`.

The request path does **not** call the original reference-loading builder or read
its Turtle/reference/audit files. `build_explorer_graph()` adds an explicit invented
population to the shared schema in memory. This is a versioned alternative fixture
population of the same ontology, not a replacement or inconsistent edit of the
versioned artifact. Explorer fixture version is **1.0.0**.

Its independent graph fingerprint is:
`9c7f3b5bd4665ae002cc70bbd1a861babace9708bb06da0f9b6367111890c179`.
The actual fingerprint is also returned in every response and checked against the
checked-in frontend test fixture; it is deliberately not the artifact fingerprint.

## Actual entities and relationships

The complete fixed catalog has **21 entities**:

| API category | Count | RDF class / public ID |
|---|---:|---|
| apartment | 2 | Apartment; `apartment:a`, `apartment:b` |
| district | 12 | AdministrativeDistrict; `district:<existing-slug>` |
| metro | 1 | MetroStation; `metro:demo` |
| university | 1 | University; `university:demo` |
| city_center | 1 | CityCenter; `center:demo` |
| value_tier | 4 | ValueTier; `tier:<existing-tier-name>` |

District **identities/names** are the existing public schema values. Apartment-to-
district assignments are invented; they do not establish geographic membership.
Apartments and amenity/center points have explicit invented labels. Coordinates
around (10N,20E) are invented demonstration inputs, not Yerevan locations.

Apartment A has seven outgoing relationships:

- `locatedInDistrict` to Arabkir;
- `nearestMetro` and `nearestUniversity` to the invented references;
- `hasValueTier` to existing UnassessedLocationTier;
- Three `hasProximityObservation` summaries, one per metro/university/center.

The distance summary is explicitly the path
`hasProximityObservation -> proximityTarget`. It does **not** assert that
`proximityTarget` directly relates an Apartment to a center (its ontology domain
is ProximityObservation). Metadata comes from the actual stored observation:
Haversine straight-line kilometers, radius 6371.0km, rounding three decimals.
The invented metro/apartment coordinates coincide, so zero km is valid.

Apartment B has only its asserted Kentron district. No coordinates, distances,
metro/university links or tier assignment are invented for it. The schema's
`nearbyAmenity` property is an available filter but no such individual assertion
is present in this fixture; nearest is not silently promoted to nearby.

The view exposes **outgoing** relationships. Districts, reference points and tiers
have no outgoing relationships in this allowlist. Incoming/backlink exploration is
not implemented; the localized empty-state text explains that limitation. Missing
relationships are not proof of remoteness, unavailability or nonexistence.

## Backend endpoint and validation

```text
GET /api/research/synthetic/ontology/explore
```

Optional query parameters:

| Parameter | Allowlist / semantics |
|---|---|
| category | `all` (default), apartment, district, metro, university, city_center, value_tier |
| entity_id | Optional public ID, exact syntax `prefix:token`; unknown well-formed ID returns empty 200 |
| relationship | `all` (default), locatedInDistrict, nearestMetro, nearestUniversity, nearbyAmenity, hasValueTier, hasProximityObservation |
| sort | Only `id`, ascending deterministic order |
| limit | Canonical integer 1–40, default 40 |

Category/entity filters intersect. Relationship filtering changes only each entity's
outgoing list, not its existence. Maximum response is 40 entities; the fixed graph
has 21, with at most seven relationships on an entity. A smaller limit returns a
prefix, total_count and truncated=true. There is **no pagination** or offset;
this is intentionally a documented small-catalog interface, not a general endpoint.

Unknown/duplicate parameters, invalid enums/IDs/limits, query/file/URL/SPARQL/SERVICE
parameters and a GET body return sanitized **422**. POST/PUT/PATCH/DELETE have no
route and return **405**. Unavailable/failed initialization returns controlled
**503**; failure is cached for that application lifecycle. No submitted value,
filesystem path, private evidence or exception trace appears in error responses.

An application-owned locked `OntologyExplorerProvider` initializes one snapshot
lazily. The graph is created from code only. A fixed prepared catalog SELECT gets
RDF labels/classes; existing prepared `apartments`, `metro`, `universities`, `tiers`
and `distances` queries produce the relationship data. Their original facade
synthetic-resource checks stay intact. All existing nine query operations remain
compatible; coordinate-evidence operations may be empty because this invented
fixture has no fabricated audit/evidence snapshot.

HTTP filters operate on an owned canonical JSON projection of those RDF query
results. They are never concatenated into SPARQL. Neither a graph object, artifact
path, remote URL nor arbitrary SPARQL can enter through this endpoint. Returned
DTOs are separate copies; callers cannot mutate the cached graph/projection.

## Response contract

Strict `ExplorerResponse` includes:

- schema_version 1.0.0; ontology_version 0.1.0; fixture_version 1.0.0;
- input_kind synthetic_only; source provenance marker; fixture graph SHA-256;
- validated filters, category/relationship allowlists, returned/total counts,
  truncated and ready/empty outcome;
- entities with public ID/type, RDF label dictionary, coordinate status,
  hypothesis_only and bounded outgoing relationship list;
- related public ID/type/RDF labels; explicit predicate path; optional distance,
  km unit and Haversine method only for actual proximity observations;
- fixed limitation codes and false geographic/operational/real-data/valuation flags.

An entity excerpt (not a complete response):

```json
{
  "id": "apartment:b",
  "type": "apartment",
  "labels": {
    "hy": "Հորինված բնակարան B",
    "en": "Invented apartment B",
    "ru": "Вымышленная квартира B"
  },
  "coordinate_status": "unavailable",
  "hypothesis_only": false,
  "relationships": [{
    "type": "locatedInDistrict",
    "path": ["locatedInDistrict"],
    "target_id": "district:kentron",
    "target_type": "district",
    "target_labels": {"hy": "Կենտրոն"},
    "distance_km": null,
    "unit": null,
    "method": null
  }]
}
```

Labels come from RDF, not a frontend entity catalog. Safe public IDs replace RDF
resource URNs. Hypothesis status is read from the actual RDF annotation. No price,
contact information, listing description, raw source payload, URL, permission token
or internal filesystem path is projected.

Coordinate statuses: synthetic for invented coordinate-bearing entities;
unavailable for Apartment B; not_applicable for district identities/tier definitions.
`geographic_coordinates_verified` is **false**. The 34 actual reference coordinates
remain unverified and are not loaded into this graph. Structural ontology integrity
is distinct from external geographic accuracy and formal OWL reasoning.

## Frontend interaction and localization

`SyntheticOntologyExplorer` is mounted after coordinate valuation in the existing
research page. It independently loads the fixed endpoint, with native category,
entity and relationship selects. All 21 entities load once; these selections and
language changes are local views of the received RDF projection, not new queries.
Clicking a related-entity button selects its received ID/type and returns focus to
the entity selector. Unknown/unloaded selection shows an explicit empty state.
Reload retries only this panel; controllers reuse existing abort/generation semantics.

The client extends the existing explicit endpoint allowlist with this one route.
It retains same-origin, credential omission, no-store, redirect refusal and explicit
loopback development proxy configuration. There is no legacy/API fallback.
The strict adapter validates versions/flags, shapes, category/predicate/path/target
compatibility, sorted IDs, count limits, label safety and distance semantics.
Malformed/private/unexpected metadata causes a safe panel error, not raw rendering.

All interface labels, states, warnings and relationship/type names have HY/EN/RU
keys under the existing translations object. Armenian remains default. Entity IDs
are never translated. Entity names use the requested RDF label when present;
otherwise fallback is **hy, then en, then ru**, with original language marked in
HTML and a localized explanation. Districts currently have Armenian labels only;
existing tier names have English labels only. Translations are not invented in
the frontend to conceal those absences.

Native selects/buttons preserve browser keyboard semantics, visible focus and
proper labels. Section heading, busy state, status/alert messages, text relationship
cards and short selection announcements are accessible source structures. Scoped
CSS uses intrinsic-width-safe grids and stacked mobile controls; existing skip/
focus/error improvements remain. No map, graph visualization dependency, external
font, animation or tracker was added.

## Security and integration boundaries

- Read-only synthetic data only; no live WSE, CBA, Overpass or remote RDF request.
- No SQLite, real reference-file read, serialized-model load or training from the
  new endpoint. Existing app lifecycle creates its empty research provider wrappers;
  ontology requests never access/initialize their actual ML models.
- Existing four response contracts, legacy routes, calculations and cohorts unchanged.
  This graph is a separate fixture, not a join into ML/statistics/risk/coordinate data.
- Acquisition provider, pre-fetch guards, permission records and authorization logic
  unchanged. Synthetic ontology results do not grant real-data eligibility.
- No graph mutation API, UPDATE/INSERT/DELETE/LOAD/SERVICE execution, arbitrary query,
  caller graph upload or file-path selection exists.
- All four operational/valuation flags stay false. Proximity and value hypotheses
  never imply fair rent, ownership, availability or verified geographic truth.

## Verification and exact commands

Executed from repository root:

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_ontology_explorer
backend/venv/bin/python -B /tmp/rentwise_operational_tests.py backend.tests.test_ontology_explorer backend.tests.test_rental_ontology backend.tests.test_rental_queries backend.tests.test_authorized_ontology backend.tests.test_authorized_queries
backend/venv/bin/python -B -m unittest backend.tests.test_governance_migrations backend.tests.test_source_permissions backend.tests.test_observation_verification backend.tests.test_feature_authorization backend.tests.test_readiness_manifest backend.tests.test_permission_enforcement
backend/venv/bin/python -B /tmp/rentwise_operational_tests.py
node --test frontend/tests/ontology.test.mjs
npm --prefix frontend test
npm --prefix frontend run lint
final_build_dir=$(mktemp -d /tmp/rentwise-step7-verified-build.XXXXXX)
npm --prefix frontend run build -- --outDir "$final_build_dir"
backend/venv/bin/python -B scripts/verify_rental_ontology.py
git diff --check
```

The temporary complete-run harness is documented in the full project audit. It
redirects both the ingestion test/repository protected DB_PATH references to one
temporary synthetic SQLite fixture. All existing tests execute, including the
production-byte/protection assertions; project databases are not opened. Existing
regression-only reference-file reads retain prior approval. New HTTP tests make
file access fail; no reference dataset is read by the request path.

| Final check | Result |
|---|---|
| New ontology backend tests | **19/19 passed** |
| Focused ontology/schema/query/bridge tests | **91/91 passed** |
| Existing governance tests | **115/115 passed** |
| Complete backend | **734/734 passed**, 0 failures/errors/skips; preserves all 715 previous tests |
| New frontend ontology tests | **26/26 passed** |
| Complete frontend | **174/174 passed**, 0 failures/skips/cancellations; preserves all 148 previous tests |
| Production build | Passed, 86 modules, output under `/tmp/rentwise-step7-verified-build.uo4A3i`; no deployment |
| Frontend lint | Exit 0; **same 10 legacy warnings**, no new warnings after final cleanup |
| Original artifact verifier | Passed, 1,035 triples and original SHA unchanged |
| `git diff --check` | Passed |

Final complete backend runtime: 91.550s. Focused counts overlap the complete suite,
not additional unique tests. The complete suite was rerun after the final RDF
projection change. Focused backend query preparation emits existing-library
RDFLib/pyparsing deprecation warnings (`parseString`/`parseAll`); no package changed
and no suppression or dependency upgrade was introduced.

Backend tests cover categories, existing paths and zero distance, absent links,
unknown IDs, strict filters/limits, sanitized errors, no write verbs, artifact
immutability, nine-operation compatibility, response ownership, cached initialization,
controlled failure, source DENY and frontend fixture equality with actual HTTP DTO.
I/O isolation patches file reads, SQLite, Requests, DNS/socket connections, Graph
parse/update and both model-provider getters to raise while ontology HTTP succeeds.

Frontend tests cover strict request/response validation, privacy/flags/versions,
selection/category/relationship callbacks, actual loading/error views, empty states,
all languages/fallback, native keyboard semantics/labels, five concurrent controllers,
stale responses/cancellation, recovery, state independence, and additive compiled
bundle isolation. The checked-in synthetic JSON fixture is generated from the actual
in-process API and a backend test enforces equality; entities are not hardcoded in UI.

## Browser verification and manual checklist

The Browser skill reported **No browser is available**; its supported troubleshooting
returned an empty browser list. No browser package/download was installed and no
server was started for visual checks. Native control and React callback tests are
**not** live keyboard, mounted DOM, screen-reader or viewport evidence.
Those browser checks remain **NOT VERIFIED**, rather than claimed complete.

For manual local verification in separate terminals:

```sh
backend/venv/bin/python -B -m uvicorn backend.app.research:create_research_app --factory --host 127.0.0.1 --port 8001 --no-access-log
RENTWISE_RESEARCH_TARGET=http://127.0.0.1:8001 npm --prefix frontend run dev -- --port 5173 --strictPort
```

Open only `http://127.0.0.1:5173/research-demo/`.

1. Check all five panels load independently; submit estimates and change other
   selections while ontology reloads/fails. No selection/request must cross cohorts.
2. Browse all six categories; choose Apartment A and follow an amenity/center/tier
   link. Choose B and the nearestMetro filter: no link/distance should be fabricated.
3. Switch HY/EN/RU while preserving selections/data. Verify original-language label
   fallback, stable IDs and no new requests solely from language changes.
4. Tab/arrow/Enter/Space through native controls and related buttons; check focus
   returns to entity selector, status announcements, visible focus and no trap.
5. Check 320/375/768/1024/1440px and 200% zoom for long HY/RU text, fingerprints,
   relationship cards, dropdowns and warnings. Inspect Network for only the five
   same-origin synthetic endpoints, with no maps/fonts/external resources.
6. Test controlled local API failure/reload and observe sanitized alert, recovery,
   loading/busy states and no stale results. Do not use live source APIs.

The production build still intentionally disables research transport; successful
compilation does not mean a production API was deployed/configured.

## Files created and modified

Created:

- `backend/app/knowledge/synthetic_ontology.py`
- `backend/app/knowledge/ontology_explorer.py`
- `backend/app/api/ontology_schemas.py`
- `backend/app/api/ontology_research.py`
- `backend/tests/test_ontology_explorer.py`
- `frontend/src/api/ontologyAdapter.js`
- `frontend/src/research/ontologyController.js`
- `frontend/src/components/SyntheticOntologyExplorer.jsx`
- `frontend/tests/ontology.test.mjs`
- `frontend/tests/fixtures/synthetic-ontology.json`
- This documentation file.

Modified:

- `backend/app/knowledge/rental_ontology.py` (pure schema helper reuse)
- `backend/app/research.py` (additive provider/router lifecycle)
- `frontend/src/api/researchClient.js` (one allowlisted method/route)
- `frontend/src/components/SyntheticResearch.jsx` (fifth section)
- `frontend/src/research/translations.js`
- `frontend/src/research/research.css`
- `frontend/tests/build-isolation.test.mjs` (explicit fifth endpoint assertion)

No dependency, legacy module, authorization provider, dataset, real reference,
versioned Turtle, model artifact, migration or scheduler was changed. Existing
workspace changes were preserved. Audit/roadmap documents remain historical and
were not rewritten to imply real-data completion.

## Remaining gaps and next step

This closes synthetic ontology **application integration**, not real knowledge-graph
population or formal OWL reasoning. No arbitrary SPARQL service, graph editing,
incoming-link browsing, map, production valuation or verified real geography exists.
The evidence/coordinate query portions of the original facade can remain empty in
this fixture because no real audit evidence is copied or fabricated.

Exactly one recommended next implementation step: an **isolated synthetic outlier
review queue vertical slice**, reusing existing review items/status/audit history,
with a small reviewer API and research UI. It requires separate approval. Do not
start inventory cleanup, a weekly worker, real acquisition or deployment in Step 7.
