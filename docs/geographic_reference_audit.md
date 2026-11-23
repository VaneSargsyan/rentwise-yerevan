# Phase 2 Step 3: geographic reference audit

Audit evidence inspected on **2026-11-13** (Asia/Yerevan client date). This is an
evidence inspection/attempt date, not the unknown original data acquisition date.
Web-tool representations can be cached; no live fetch, survey, publication date or
original Overpass response timestamp is inferred from that date.

## Result

| Category | Stored candidates | Active representatives | Independently verified coordinates | Unverified active coordinates | Confirmed active identities |
|---|---:|---:|---:|---:|---:|
| Metro | 10 | 10 | 0 | 10 | 10 |
| Universities | 26 | 23 | 0 | 23 | 1 |
| Project city center | 1 | 1 | 0 | 1 | 1 |
| Total | 37 | 34 | **0** | **34** | **12** |

All candidate names/IDs and numeric coordinates pass existing reference validation:
finite numbers in the correct latitude/longitude order and within the broad Yerevan
envelope. No exact duplicate locations or duplicate IDs were found. There is one
repeated university-name group: the four Agrarian University candidate buildings.
The existing representative `osm:way:133000055` is unchanged; the other three remain
stored and excluded by the original runtime rule. Two of those candidate points
are about 39.8 meters apart. Proximity alone is not treated as entity identity.

**No coordinates, names, IDs, candidates, representative selection or coverage were
changed.** The dataset improvement is explicit per-record source provenance,
access attempts, uncertainty, comparison evidence and integrity checking. The
reference bundle gains a provenance pointer only; its byte fingerprint changes,
while geometric values and nearest-point calculations remain compatible.

## Public-source verification work

The [metro operator's inventory](https://yermetro.am/stations/) and each of its ten
station pages were accessible. Their headings confirm the stored Armenian names.
Retrieved text describes station locations but supplies no numeric coordinate
establishing the exact project point. Names are therefore confirmed; coordinates
are not upgraded. Each record lists its actual inspected station-page URL.

The [municipality's square description](https://yerevan.am/en/square/) confirms
Republic Square's identity and central location. It does not define the project
point (40.1776, 44.5126) as an official city centroid or surveyed reference coordinate.
The city-center coordinate remains explicitly unverified and project-defined.

Every one of the 26 university candidates' OSM object URLs was attempted. Only
the [AUA relation page](https://www.openstreetmap.org/relation/16017332) was readable
through the tool; it confirms the identifier and English institution label but
exposes no representative coordinate in the retrieved text. The other 25 object
pages were inaccessible through this tool. This does not imply that those objects
are missing, the university is closed, or OSM is offline. The separate OSM API
attempts for French University and YSU were also unavailable; no API-derived
geometry or Overpass center was reconstructed.

The [AUA Wikidata record](https://www.wikidata.org/wiki/Q467164) links the same OSM
relation. Its displayed general coordinate, converted from DMS without changing
the rental/reference dataset, differs from the stored relation representative.
It is corroboration of identity and a numeric comparison, not proof of the exact
stored coordinate or an independent survey.

Traceable public comparisons were recorded as follows. Differences are Haversine
separations computed from the displayed source point and the unchanged local point:

| Local reference | Public numeric comparison | Separation | Assessment |
|---|---|---:|---|
| `local:metro:04` | [OSM-derived Republic Square station](https://mapcarta.com/N5377634303), 40.17758, 44.51554 | 0.012097 km | Different representative; unverified |
| `local:metro:08` | [OSM-derived Shengavit station](https://mapcarta.com/N5332871624), 40.14492, 44.48585 | 0.031382 km | Different representative; unverified |
| `local:metro:09` | [OSM-derived stop position](https://am.geoview.info/garegin_nzdehi_hraparak,386606120n), 40.15026, 44.48269 | 0.023429 km | Stop-position geometry may differ from station point; unverified |
| `osm:relation:16017332` | [Wikidata general AUA coordinate](https://www.wikidata.org/wiki/Q467164), 40°11′35.520″N, 44°30′16.200″E | 0.053251 km | General entity point differs from relation center; unverified |

Neither approximate agreement nor same-name matching constitutes verification.
OSM derivatives are not independent surveys of their originating OSM dataset.
No tolerance was selected to turn these comparisons into passing verification.
Other search results were not promoted to evidence where the page was unavailable,
the entity was ambiguous, or the point semantics did not establish the stored point.
No contact fields, editor names, raw page bodies or full source correspondence are
copied into the audit dataset.

## Machine-readable provenance and audit

`data/reference/yerevan_geography_v1.audit.json` records every candidate ID/category,
its point fingerprint, original local source, explicit unknown (`null`) original
acquisition date, evidence acquisition/attempt date, source URLs and access results,
unknown source publication dates, identity status, coordinate status and limitations.
All `verified_on` and `verification_evidence` values are null because no independent
coordinate verification was established. Failed attempts remain recorded as failures.

The sidecar binds the exact reference-file bytes and separately fingerprints the
baseline point geometry. The offline auditor detects stale provenance, missing or
orphaned records, duplicate identities, schema issues, coordinate/name/ID invalidity,
unreviewed geometry/coverage changes and inconsistent date/status/evidence claims.
It also reports duplicate names/locations and near pairs (diagnostic threshold
50 meters; no new deduplication or geographic features are derived from it).

The reference schema remains v1, with unchanged four-field point objects. Metadata
lives under the existing provenance object and in the sidecar, preserving existing
loader compatibility. No audit metadata changes eligibility, technical verification,
source permissions or authorizations. The geographic pipeline does not reinterpret
`unverified` as independently surveyed; its existing documented uncertainty remains.
This step adds no new gate or automatic coordinate correction.

Run this **read-only offline audit**, requiring no database or credentials:

```sh
backend/venv/bin/python -B scripts/audit_geographic_references.py
```

It prints deterministic JSON with per-record status/source-access metadata, counts,
comparisons, fingerprint checks and diagnostic findings. It does not connect to
SQLite or the network and does not create, write or refresh any files. For synthetic
or separately reviewed snapshots, `--references PATH --audit PATH` selects both
explicit local inputs. Importing the module performs no file reads.

Exit 0 means **integrity and provenance completeness passed**, not that coordinates
are independently verified. Exit 2 reports integrity/provenance failures; exit 1
refuses malformed, missing or unsupported files. Always inspect
`coordinate_verification_complete` and `active_coordinate_status_counts` separately.
The current report says `coordinate_verification_complete: false`.

A future `independently_verified` status requires explicit exact numeric source
evidence, an operator/municipality/independent-survey source, a verification method
and ordered acquisition/verification dates. Identity-only pages, unavailable sources,
OSM-derived comparisons and malformed claims cannot satisfy that status. These
checks validate evidence structure and logical consistency; they cannot authenticate
a human assertion or a rewritten manifest. Fingerprints are not digital signatures.

## Remaining limitations

Original acquisition dates and external origins of the metro/center constants remain
unknown. Most university object data was inaccessible through the audit tool, so
current names, operational status, campus entrances, institution aliases and point
geometry were not independently established. Coverage remains the existing curated
subset, not an accreditation inventory or exhaustive campus catalogue. Runtime
name-based representative selection can discard distinct campus buildings; this
pre-existing tradeoff is now explicit and not silently revised.

The broad coordinate envelope establishes plausibility only, not city-boundary
membership or physical accuracy. Different source points can refer to station
platforms, entrances, buildings, geometry centers or general institution locations.
Accessible pages may be cached. Upstream publication dates are unknown. OSM-derived
sources retain their original attribution/licensing considerations; no publication
or export is implemented here.

Production, original staging, replay databases, WSE permission and feature-build
authorizations were not opened or modified by this audit. Further coordinate
corrections, coverage changes or continuation of Phase 2 require separate approval.

## Validation

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_governance_migrations backend.tests.test_source_permissions backend.tests.test_observation_verification backend.tests.test_feature_authorization backend.tests.test_wse_ingestion backend.tests.test_phase2_extraction backend.tests.test_phase2_geography backend.tests.test_reference_audit -v
```

New tests cover checked-in reference integrity and provenance coverage, deterministic
read-only reporting, unknown dates, point/file drift, missing/duplicate/orphan records,
invalid coordinates, date/URL completeness, independent evidence requirements,
identity versus coordinate status, comparisons, loader compatibility, CLI results,
and absence of database/network access. Fixture mutations use temporary files only.
