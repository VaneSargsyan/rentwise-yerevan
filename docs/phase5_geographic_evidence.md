# Phase 5 Step 4: offline geographic evidence and approval framework

This version evaluates invented evidence assertions only. It never fetches URLs,
loads reference files or actual administrative polygons, opens project databases,
trains/loads models, writes artifacts, or connects to APIs/frontend. No existing
reference coordinate is upgraded. Synthetic approval cannot establish geographic
truth, legal rights or operational authorization.

## Contracts and compatibility

The existing reference-audit structure, Phase 5 dependency manifest, synthetic
geometry contracts, ontology provenance semantics and test conventions were
inspected as source. The implementation reuses strict Record/ID/hash/time/purpose
contracts and the invented geometry engine. It does not import the geographic
reference loader, database repositories, RDF/OWL builder or ML modules. No new
dependency is required and existing schemas/services remain unchanged.

Contracts are strict, version 1.0.0, forbid extra/coerced fields and require
`input_kind="synthetic_only"`. Opaque IDs have synthetic prefixes. Supported
reference types are district_boundary, metro, university and city_center. Real
reference IDs/approvals need a separately reviewed operational schema/ingress;
this version must not be used by relabeling real data synthetic.

Each immutable asset binds a stable reference ID/type to an exact dataset/record
version, named latitude/longitude order, CRS, point semantics and content hash.
It carries source identity/authority tokens, an HTTPS source URL, retrieval time/
actor, source snapshot and identity/authority evidence hashes, and license evidence.
Coordinate payloads use strict finite Position values; boundaries use the existing
invented polygon contract. District boundary assets must contain exactly their
named synthetic district. Unsupported CRS or topology cannot be approved.

Source URLs reject credentials, query strings, fragments and whitespace. **An
HTTPS URL, familiar hostname, authority token or hash does not authenticate its
source.** Missing identity/authority evidence blocks the workflow. Demo URLs use
example.invalid and are never contacted. Evidence hashes are assertions about
artifacts, not signatures; no actual source/license artifact is loaded.

License records bind source ID and normalized content hash to an explicit license
identifier, permitted-use list, review actor/time and effective/expiry dates.
Collection, storage, analysis, training and public prediction serving remain
separate purposes. Permission for one never supplies another. License compatibility
is evaluated for the exact intended purpose, not inferred from reviewer approval
or a source's apparent authority. The public-serving label is manifest-only; no
operational source-permission policy is extended here.

Independent verification records bind the exact asset ID, dataset/record versions,
content hash, independently retrieved source, CRS/axis order, methodology, numeric
comparison geometry, verifier and validity window. Required methods are exact
coordinate matching or an independent boundary crosscheck. Source authority IDs
must differ, the verifier cannot be the primary collector, and explicit independence
and identity/authority evidence hashes are required. These checks detect internal
inconsistency; different IDs/URLs alone do not establish actual independence.

Station/campus representatives and entrances are distinct allowed semantics.
The center is explicitly project-defined, never an invented official centroid.
Boundary comparison uses canonical synthetic geometry fingerprints, not an assumed
real-world tolerance. Approximate agreement and OSM-derived corroboration cannot
silently become independent exact verification.

## Workflow and states

The append-only bundle has assets, independent verifications, reviewer decisions
and withdrawal/supersession events. `append_review` is an explicit in-memory action;
evidence ingestion/population never automatically approves a record. Approval
requires complete, consistent, currently usable source/license/independent evidence,
chronology and a reviewer separate from collector/verifier. The review fingerprint
binds the full evidence snapshot and selected verification. An old approval cannot
cover changed source/license/hash/verification assertions.

`append_review` returns a new revision, never writes or mutates the original.
Rejection can be recorded before independent verification exists; approval cannot.
A later review of the same reference requires a new asset revision and explicit
supersession, not overwriting or silently choosing the latest decision. Ambiguous
review/verification or active reference identities block use.

Derived workflow states are:

| State | Meaning |
|---|---|
| pending_evidence | Required source/license evidence or retrieval availability missing |
| pending_verification | Independent comparison missing, ambiguous, inconsistent or stale |
| pending_review | Consistent evidence still lacks a compatible explicit reviewer approval |
| approved | All synthetic evidence/licensing/review prerequisites pass for this purpose |
| rejected | Rejected review, invalid content/CRS/topology, incompatible license or conflicting identities |
| withdrawn | A known effective withdrawal affects asset/source/license/verification/review |
| superseded | Relevant evidence or an approval's verification was explicitly superseded |

When several states apply, precedence is withdrawn, superseded, rejected,
pending_evidence, pending_verification, pending_review, approved. All reason codes
remain visible. Reports separately expose evidence completeness, asserted synthetic
source authentication, independent comparison status, license authorization,
reviewer approval and operational eligibility. The latter is always false.

`append_event` returns a new validated bundle with the withdrawal/supersession
history preserved. Events can target assets, sources, licenses, verifications or
review decisions. Supersession requires an existing explicit replacement; it never
selects that replacement for downstream use. Coverage/model bindings must be
explicitly updated under a separately reviewed new revision. All known effective
events apply conservatively, even if recorded after the supplied evaluation time;
future-effective events do not yet apply. This is not an as-known-then replay.

For revision n+1, a caller supplies revision n as previous_bundle. Identity,
revision increment, predecessor SHA-256 and every prior record must remain intact.
Deletion/rewriting is refused. This verifies one supplied history link; a root
snapshot is only a declared starting point. There is no authenticated persistent
journal or proof that a caller supplied all adverse evidence. Cryptographic signing,
operator authorization and operational revocation enforcement remain future work.

## Dataset coverage and feature readiness

An explicit versioned CoverageRequirements manifest selects exact asset IDs,
stable reference types, record versions and content hashes for one dataset/version
and purpose. Its feature requirements list every expected boundary, metro,
university and center needed by that feature. **There is no hardcoded university
quota.** The demo happens to require one invented university; a manifest requiring
two cannot pass when only one is present. Future Yerevan coverage must be explicitly
reviewed and versioned, including the expected 12 district boundaries and selected
institution/campus coverage.

Every declared feature must include the full expected set for its reference type;
duplicate/omitted/conflicting IDs are refused. Missing or unapproved references
block the feature, without substituting nearest available points. Artifact hash
mismatch blocks features using that frozen artifact. Coverage is always the stated
manifest scope, not a claim to include every university/campus in the city.

The dataset report includes per-record workflow/reason codes and separate feature
coverage results. Boundary and reference approval-snapshot fingerprints bind selected
assets, source/license provenance, verification records and reviewer decisions.
Lifecycle status is always evaluated separately: an old matching fingerprint does
not defeat a withdrawal. Requirements have their own deterministic fingerprint.
Collection ordering is normalized; geometry vertex adjacency is preserved.
No coordinates are sorted into a different polygon.

## Offline dependency adapter

`integrate_geographic_readiness` first evaluates evidence and coverage, then calls
the unchanged Phase 5 readiness evaluator. It checks exact boundary/reference ID,
version, hash and evidence bindings against the selected synthetic cohort/model.
The coordinate-valuation adapter conservatively requires all four feature scopes:
administrative district, nearest metro, nearest university and center. Standalone
dataset reports may evaluate narrower explicitly scoped research requirements.

Approval must predate the dependent cohort, and the readiness metadata cannot
claim verification before the underlying verification evidence. Withdrawn, expired,
unverified, incomplete or incompatible dependencies block downstream readiness.
Existing permission, exact-membership, verification and cohort/model invalidation
checks are never replaced or weakened. The adapter never edits a supplied manifest
to manufacture a passing dependency.

Even a positive report preserves:

    input_kind=synthetic_only
    operational_authorization=false
    real_data_eligible=false
    coordinate_valuation_enabled=false
    real_coordinates_verified=false

A synthetic state of approved/eligible means internal invented-evidence consistency,
not verified Yerevan geography. No trained model, real license, public-serving grant
or operational entitlement is produced. The positive fixture explicitly binds its
invented snapshots; these are not actual geographic/model approval artifacts.

## Future evidence collection and human verification

These are future instructions, not actions performed by this step:

1. Obtain separate approval for real evidence acquisition and processing. Identify
   the intended purpose and required reference/boundary coverage before collection.
2. Obtain authoritative boundary/source artifacts, CRS and versions through an
   approved process. Retain immutable original bytes, actual retrieval time, public
   source identity, license/terms evidence and acquisition provenance. Never infer
   dates from file mtime or promote an authoritative-looking URL to verification.
3. Have a human assess source identity/authority, license scope, attribution,
   redistribution and derived-output restrictions. Record evidence of that review;
   this offline software cannot authenticate a license or determine legal authority.
4. Obtain independent geographic evidence and document independence, exact point
   semantics, positional accuracy, CRS/axis order and method. Review municipal
   polygon topology/coverage and metro/campus representative selection. A common
   upstream OSM source is not an independent survey merely because URLs differ.
5. Resolve discrepancies rather than inventing coordinates or tolerances. Define
   a city-center anchor explicitly. Missing/ambiguous evidence remains pending.
6. Require separate reviewer approval of the exact evidence snapshot and purpose.
   Publish a versioned coverage manifest; do not silently add/remove institutions,
   boundaries or campus representatives.
7. Connect approved real evidence only through a separately reviewed real-data
   ingress and authenticated append-only registry. Renew dependencies at use time;
   withdrawal must invalidate affected features, cohorts and models. Real data
   rights and external model validation are additional independent prerequisites.

None of these future steps changes the current status: all 34 active geographic
reference coordinates remain unverified; no approved real administrative boundary
dataset or real-data operational authorization is established.

## Preview and verification

Safe offline command from repository root:

    backend/venv/bin/python -B scripts/preview_geographic_evidence.py --scenario all

`--json` prints full deterministic reports. No file, URL, database, model or external
coordinate input option exists. Scenarios demonstrate synthetic approval, missing
source/license, missing/stale verification/review, withdrawal/supersession, missing
district/university coverage, incompatible purposes and mismatched content hashes.

Focused tests:

    backend/venv/bin/python -B -m unittest backend.tests.test_geographic_evidence -v

Tests use invented points/polygons and I/O guards; a fresh subprocess verifies no
reference loader, database, RDFLib or ML imports. Existing regression tests alone
may read checked-in geographic references under the approved narrow exception.
Their database fixtures are synthetic and temporary. The legacy production byte-
check is redirected at runtime to a temporary synthetic stand-in with both relevant
constants patched; no project databases are opened and no test is edited or skipped.

Phase 5 Step 5, external evidence fetching, actual approvals, model/API/frontend
integration and real coordinate valuation remain deferred pending approval.
