# Phase 2 Step 4: read-only data quality and readiness report

`backend.app.datasets.readiness.readiness_report` returns an aggregate-only JSON-ready
report. It calls the unchanged permission-gated geographic dataset pipeline, which
reuses extraction and cleaning within the existing read-only SQLite snapshot. It
also runs the existing offline reference integrity/provenance audit. It adds no
collection, verification, authorization, database migration, CSV export, network
request, model, ontology, API, frontend, or scheduled task.

## Read-only verification command

Set these variables to an explicit existing database, completed ingestion run,
existing authorization, and the actual timezone-aware evaluation time:

```sh
backend/venv/bin/python -B scripts/report_phase2_readiness.py \
  --db "$RENTWISE_DATASET_DB" \
  --run-id "$RENTWISE_RUN_ID" \
  --authorization-id "$RENTWISE_AUTHORIZATION_ID" \
  --purpose statistical_analysis \
  --evaluated-at "$RENTWISE_EVALUATED_AT" \
  --noncommercial --exclude-personal-data
```

Presentation requires `--attribution`. The other existing educational purposes are
accepted under the same policy, without training models or implementing presentation
features. No request declarations create permission. The actual WSE permission and
authorization for the 1,042 staging listings remain unregistered. An unmigrated or
unauthorized database cannot produce a ready report; nothing is migrated or repaired.

The CLI prints JSON only and has no output-path, commit or export flag. Exit 0 means
technically ready **for preliminary research with limitations**; exit 2 means an
evaluated blocked assessment; exit 1 refuses invalid paths, unavailable schema,
malformed inputs or unreadable references/audit files. It does not echo raw inputs
in errors. No files are written, including when the dataset is empty or denied.

## Three separate assessments

- **Structural integrity:** reference audit result, reference/audit byte consistency,
  schema of the enriched frame, and dataset fingerprint/row-count consistency with
  the pipeline report. Passed integrity establishes structural consistency only.
- **Technical readiness:** requires a permitted, nonempty eligible authorized set,
  valid required numeric data, known districts, usable apartment coordinates,
  complete geographic features, no duplicate records or geographic quality flags,
  and passed structural checks. Result is `blocked` or
  `ready_for_preliminary_research_with_limitations`.
- **External coordinate accuracy:** taken from the reference audit, separately from
  both structural and technical checks. The current reference set has **34 active
  coordinates, all explicitly unverified**, with **12 confirmed identities and
  0 independently verified coordinates**. Every active reference ID appears with
  its coordinate status; identity confirmation never upgrades coordinate accuracy.

`production_valuation_ready` is always false. Unverified reference coordinates can
support preliminary exploratory calculations with an explicit limitation; they are
never reported as verified measurements. This assessment does not establish sample
representativeness, statistical sufficiency, ownership, authenticity, availability,
market accuracy or operational suitability. It sets no new sample-size threshold
and does not imply model readiness.

## Metrics and scope

`data_quality.authorized_record_count` counts the currently eligible authorized
records actually returned by the existing extraction and cleaning pipeline. It is
not a count of raw source records or all historical authorization members. No
additional query reads rejected or unauthorized listing values to populate metrics.

For each property numeric field, original price, FX rate/unit and monthly AMD rent
per square meter, the report counts valid, invalid, missing and missing-required
values. Present valid/invalid and missing counts partition that field's extracted
rows. FX rate and unit are required only for USD observations. Numeric validity uses
finite non-boolean values, Phase 1 ranges, integer checks for rooms/floors, and floor
consistency. Floor zero is valid. Exact currency/provenance consistency remains
checked by the upstream policy/checklist. The existing cleaned values are never
changed or printed by this reporting step.

The report includes:

- Counts for all 12 canonical districts, including zeros, districts represented and
  unknown-district count. Arbitrary district strings are never printed.
- Valid, missing and invalid apartment coordinate counts, with controlled reason
  counts and the same broad Yerevan envelope as Phase 1.
- Complete/incomplete coverage per distance feature, requiring a finite nonnegative
  distance and associated public point ID/name. Missing and invalid distances are
  counted separately. These counts measure presence/plausibility, not accuracy.
- Duplicate observation or run/listing identity counts.
- Upstream exclusions and controlled reason counts, explicitly marked as potentially
  overlapping diagnostics rather than disjoint row totals.

Counts describe **eligible cleaned records only**. Invalid raw fields rejected by
permission/quality gates are not re-read or reconstructed to manufacture a more
complete report. They are represented by available upstream exclusion/reason codes,
not falsely counted as valid fields. A blocked run may therefore have zero metrics
and an upstream incompatibility reason. No fallback obtains a nonempty dataset.

Under current policy, invalid/missing apartment coordinates normally prevent an
observation from reaching the cleaned set. The aggregate transform still handles
such fields defensively, reports them and blocks technical readiness if encountered;
it does not relax eligibility or replace apartment coordinates. Empty sets retain
all metric keys with zero counts, all district categories, reference audit status
and explicit `empty_authorized_dataset`/authorization reasons.

## Determinism, consistency and privacy

The only public entry point requires database path, run ID, authorization ID,
educational purpose and evaluation time as explicit arguments. The internal `_quality`
helper is an aggregate transform, not an access-control API. Existing permission,
run, material hash, snapshot and exact verification-membership checks remain intact.

All listing reads use the existing pipeline's single read-only SQLite transaction;
the report opens no other database connections. Reference enrichment and audit read
local files separately. The report compares their reference fingerprints and checks
that the audit manifest bytes did not change around processing. A mismatch blocks
readiness. These are consistency checks, not signatures or a defense against an
actor deliberately rewriting files and manifests.

Reproducible metadata includes normalized caller-supplied evaluation time, report,
cleaning, geography, authorization-policy and reference-audit versions; cleaned and
enriched dataset SHA-256s; reference and audit-manifest SHA-256s; Python and Pandas
versions; and the historical reference audit date. No current wall-clock timestamp,
filesystem path, database contents, row samples or host identifier is emitted. Fixed
keys, controlled reason codes and sorted categorical maps produce deterministic
reports for identical inputs, database/reference snapshots and runtime versions.

Only aggregate counts, opaque request identifiers, digests and controlled assessment
labels are returned. No individual apartment coordinates, numeric listing values,
contact fields, descriptions, source URLs, evidence correspondence, private references
or institution names are printed. Reference ID/status pairs are public place IDs.
Opaque operational IDs must not encode private data, as in earlier governance steps.

## Tests and boundary

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_governance_migrations backend.tests.test_source_permissions backend.tests.test_observation_verification backend.tests.test_feature_authorization backend.tests.test_wse_ingestion backend.tests.test_phase2_extraction backend.tests.test_phase2_geography backend.tests.test_reference_audit backend.tests.test_phase2_readiness -v
```

The 16 new tests cover preliminary-only assessment, all 34 unverified default
references, deterministic output and unchanged files, empty/unauthorized sets,
withdrawal, changed material and superseded membership, missing coordinates,
invalid numeric values, nullable FX evidence, floor zero, incomplete geographic
features, reference integrity/fingerprint drift, mid-report audit changes, dataset
fingerprint mismatch, privacy, CLI behavior, explicit paths and unknown-column
refusal. Writable fixtures use temporary synthetic databases and reference files.
The checked-in reference set is read only for its aggregate status assertion.

All existing 126 tests remain unchanged. Phase 3 is not implemented and requires
separate approval.
