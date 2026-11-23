# Phase 2 Step 2: authorized geographic feature engineering

This step adds deterministic geographic columns to the existing read-only cleaned
rental dataset. It performs no geocoding, network calls, database mutation, CSV
export, permission registration, verification, authorization, geographic valuation,
ML training, ontology work or frontend changes.

## Entry point and preview

`backend.app.datasets.geography.geographic_dataset(db_path, **request)` calls the
existing `extract_dataset` first with the same explicit run, authorization, purpose,
evaluation timestamp and use declarations. Only that exact cleaned observation set
is enriched. Current permission, exact verification membership and run compatibility
are checked by the existing extraction pipeline. No additional database connection
is opened by the geographic code. An empty/denied extraction remains empty/denied;
no nearby records, district centroids or alternative authorization are substituted.

Safe read-only preview (set variables to existing identifiers and the actual
explicit evaluation time):

```sh
backend/venv/bin/python -B scripts/preview_geographic_dataset.py \
  --db "$RENTWISE_DATASET_DB" \
  --run-id "$RENTWISE_RUN_ID" \
  --authorization-id "$RENTWISE_AUTHORIZATION_ID" \
  --purpose statistical_analysis \
  --evaluated-at "$RENTWISE_EVALUATED_AT" \
  --noncommercial --exclude-personal-data
```

Presentation additionally requires `--attribution`. The preview prints only the
safe extraction report, geographic versions/parameters, reference fingerprint and
validation counts, column names, dataset fingerprints and reason counts. No rental
rows, reference names, contacts or private source metadata are printed. Exit codes
are 0 for a ready extraction, 2 for an evaluated denial, 1 for an invalid request,
schema/path failure or malformed references. There is no write/export flag. Original
unmigrated staging cannot yield a dataset; this command never migrates it.

## Columns and calculations

Every original cleaned value, dtype, row order and authorization/provenance column
is preserved. Added columns are:

- `distance_to_nearest_metro_km`, `nearest_metro_id`, `nearest_metro_name`.
- `distance_to_city_center_km`, `city_center_id`, `city_center_name`.
- `distance_to_nearest_university_km`, `nearest_university_id`,
  `nearest_university_name`.
- `geographic_reason_codes`: a sorted JSON array (`[]` for no geographic issue).
- `geographic_reference_sha256`: SHA-256 of the exact local reference bytes.

Haversine input order is **latitude, longitude**, in decimal degrees. The spherical
Earth radius is **6371.0 km**, matching the existing location utility. The intermediate
Haversine term is clamped to [0, 1] for numerical stability. Selection uses the
unrounded distance; an exact distance tie selects the lexicographically smallest
public reference ID. Distances are rounded only after selection to **three decimal
places in km**, using Python's round (nearest, ties to even). Duplicate removal and
nearest selection do not depend on input array order.

The existing location utility was inspected, but its nearest-station routine uses
already rounded distances and input-order ties. This implementation reuses its
radius, metro coordinates and center constant, while implementing validated,
unrounded selection independently. Existing services are unchanged.

Distance columns use Pandas nullable `Float64`; IDs, names and reasons use nullable
strings. Missing coordinates produce `missing_apartment_coordinates`; nonfinite,
nonnumeric, boolean or out-of-range coordinates produce
`invalid_apartment_coordinates`. NaN is treated as missing. Finite globally valid
coordinates outside the Phase 1 broad Yerevan envelope produce
`apartment_outside_yerevan_envelope`, which also catches common local lat/lon swaps.
All three distances and nearest names/IDs are null for these rows; the input row is
preserved unchanged by the internal geographic transform. Apartment coordinates
are never filled, swapped, geocoded or replaced with district centers.

Step 1 and governance currently require valid apartment coordinates before a rental
can be eligible. Thus invalid-coordinate apartment records are normally excluded
upstream rather than admitted just to obtain geographic nulls. The transform's null
handling is defense in depth and does not weaken that authorization/quality boundary.
The internal `_enrich` helper is a transformation, not an authorization API; consumers
must use `geographic_dataset`.

If one reference category has no valid points, its features remain null with
`metro_reference_unavailable`, `city_center_reference_unavailable` or
`university_reference_unavailable`. Valid categories still receive distances.
Missing/malformed files or unsupported reference schemas refuse the operation.

## Reference inspection and provenance

The frozen local snapshot is `data/reference/yerevan_geography_v1.json`. It carries
source descriptions, selection notes and the SHA-256 of the inspected university
input. The runtime validates it on every call and reports its byte fingerprint.
Source free text is documentation only; it never enters output rows or reports.
No reference data is refreshed automatically.

**Metro:** ten points copied exactly from `METRO_STATIONS` in
`backend/app/services/location_analyzer.py`. Existing constants had no stable IDs,
so this snapshot assigns `local:metro:01` through `local:metro:10` in their existing
order. These are local dataset identifiers, not claimed operator or OSM IDs. External
coordinate provenance and survey date are unknown. All ten have valid numeric
coordinates inside the broad Yerevan envelope and unique identities/names/positions.
They have not been independently checked against station entrances or a current
operator inventory.

**City center:** the unchanged existing `CITY_CENTER` point named Republic Square,
latitude 40.1776, longitude 44.5126. Its ID is
`local:center:republic-square`. It is a project-defined representative point, not
an official city centroid, station location, boundary or independently surveyed
landmark. The Republic Square metro point is distinct and remains unchanged.

**Universities:** the inspected `data/processed/yerevan_universities.json` has 52
records. `scripts/fetch_universities.py` shows an OpenStreetMap `amenity=university`
query within a Yerevan administrative area via the Overpass endpoint
`https://maps.mail.ru/osm/tools/overpass/api/interpreter`. The stored records use
node coordinates or way/relation centers and preserve OSM type/ID. The acquisition
time and original response are not recorded. That script was inspected, never
executed: it has top-level network/write actions.

The frozen subset contains 26 candidates: records explicitly named as universities
and the conservatory, theatre institute and Armenian-named architecture university.
The selected OSM IDs and source spellings are preserved in the snapshot. Faculties,
research centers, academies, campuses with ambiguous institution identity, a monastery,
and incomplete labels such as `Haybusak` are not treated as independent universities
by this version. This conservative selection is not a statement of accreditation,
current operation or a complete university inventory.

Three repeated normalized `Armenian National Agrarian University` names are removed
at runtime, leaving one representative and **23 university points**. The selected
representative is `osm:way:133000055` under the ID rule below. Its coordinates are
an existing input point; no average or inferred campus location is generated.
Other translated aliases/nearby buildings may still represent the same institution;
this snapshot does not claim complete institution-level entity resolution. Distances
are to this inspected subset of representative points, not necessarily the closest
actual university entrance or every campus.

OpenStreetMap data is subject to ODbL and attribution requirements; preserve
OpenStreetMap contributor attribution and review applicable terms before any future
publication or export. WSE source permission does not establish reference-data rights.
This implementation adds no publication or redistribution action.

## Validation, deduplication, privacy and reproducibility

Every point must have exactly `id`, `name`, `latitude`, `longitude`. IDs must be
OSM type/positive ID identifiers or local public place tokens. Names are normalized
Unicode public-place labels with bounded length; contact URLs/emails, control
characters, phone-like long digit sequences and unknown metadata fields are refused.
This syntax check is not a semantic guarantee that arbitrary user-supplied text is
public; the default snapshot was inspected as public institution/station labels.
Reference replacement requires review; the CLI intentionally exposes no override.
The Python API accepts a reference path for synthetic fixtures and reviewed versions.

Coordinates must be finite numeric non-booleans with latitude [-90, 90], longitude
[-180, 180], and within the Phase 1 envelope [40.00, 40.35], [44.35, 44.70]. That
is a plausibility check, not an administrative boundary or external ground-truth
verification. No coordinates were invented or corrected.

Exact duplicate identities collapse to one. Conflicting rows with the same ID are
all excluded. Remaining rows are sorted by public ID; duplicate normalized names
or exact coordinate pairs keep the first ID. Name equality uses NFKC and casefold,
not translation/geocoding. Distinct names/coordinates are not merged merely because
they are nearby. Validation/removal counts are reported without echoing rejected
contents. The default counts are 10 metro, 23 university, 1 center, with three
university duplicates and no invalid coordinates. Original reference files remain
unchanged.

Reports include geographic version 1, radius, rounding, reference fingerprint,
unchanged cleaned dataset fingerprint and enriched dataset fingerprint. Reproduction
requires the same database snapshot, request/time, reference bytes and runtime.
The enriched digest uses Step 1's fixed in-memory CSV serialization; no file is
exported. Straight-line spherical distances ignore streets, terrain, service hours,
accessibility, travel time, entrance geometry and institution status.

## Tests and remaining work

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_governance_migrations backend.tests.test_source_permissions backend.tests.test_observation_verification backend.tests.test_feature_authorization backend.tests.test_wse_ingestion backend.tests.test_phase2_extraction backend.tests.test_phase2_geography -v
```

New tests use only synthetic reference fixtures and temporary databases. They cover
analytic known coordinates, zero/antipodal distance, latitude/longitude order, rounding,
invalid/missing apartment coordinates and unchanged rows, exact ties and close rounded
distances, invalid/duplicate/conflicting references, empty reference categories,
deterministic output/digests, preserved provenance, authorization/permission/material
boundaries, privacy and a preview without writes/CSV output. All prior tests remain
unchanged.

Remaining work requires approval: independently sourced/current reference validation,
review of institution aliases/campus coverage, and any subsequent Phase 2 step such
as persistence/export. No next step is implemented automatically.


## Phase 2 Step 3 audit addendum (2026-11-13)

The per-record audit is now recorded in
`data/reference/yerevan_geography_v1.audit.json`; see
[the geographic reference audit](geographic_reference_audit.md). The reference
bundle gained only a provenance pointer. No point IDs, names, coordinates, candidate
coverage, or runtime deduplication rules changed. Its byte fingerprint changes
because provenance metadata changed; distances and chosen representatives do not.

All 34 active coordinates remain explicitly **unverified**. The ten metro names,
Republic Square identity and the AUA OSM identity have public-source confirmation;
identity confirmation is not coordinate verification. Original acquisition dates
remain null/unknown. 2026-11-13 is the evidence inspection/attempt date, not an
invented original survey date. The offline audit reports integrity separately
from independent verification completeness. A passed integrity audit does not
upgrade reference coordinates or source permission.

```sh
backend/venv/bin/python -B scripts/audit_geographic_references.py
```
