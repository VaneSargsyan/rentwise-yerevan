# Phase 5 Step 2: offline synthetic readiness/dependency manifest

This is an invented-evidence consistency evaluator, not an operational permission
checker or a real-data authorization mechanism. It performs no collection, database
operations, reference-file reads, model training/loading, network access or writes.
The only public CLI inputs select built-in synthetic scenarios and a purpose;
there are no file, database, model or reference paths. No existing API is changed.

## Compatibility and trust boundary

The existing permission policy, immutable observation/hash contracts, completed-run
membership evaluator, geographic audit metadata, and synthetic ML provenance were
inspected before implementation. This module reuses pure opaque/hash/UTC concepts
and existing purpose spellings. It does not import database repositories, geometry
loaders, analytics pipelines, RDFLib or scikit-learn, and does not read their data.
Pydantic is already a project dependency. Existing governance schemas and policies
are unchanged.

The strict manifest has `schema_version="1.0.0"`, `input_kind="synthetic_only"`,
an opaque synthetic ID, revision and predecessor fingerprint. All dependency IDs
must have a `synthetic-` prefix. Record types forbid extra fields and coercion;
time fields normalize through the existing UTC function; hashes use the existing
lowercase SHA-256 validator. Raw source text, URLs, paths, personal/contact data,
listing descriptions, coordinates and actual model objects have no schema fields.
Unsupported schemas and malformed inputs produce sanitized refusal reports,
without echoing invalid input or validation exceptions.

Even a structurally valid manifest is unauthenticated caller-supplied evidence.
A prefix, digest, reviewer token or `synthetic_reviewed` assertion does not establish
external authority. The positive fixture does not register a permission, build a
model or approve geographic data. It merely asserts invented dependencies for
logic testing. Every report has:

    operational_authorization=false
    real_data_eligible=false
    real_coordinates_verified=false
    models_loaded_or_trained=false

These remain false even when the selected synthetic state is `eligible`.

## Linked records

The manifest stores separate collections of immutable record values:

| Collection | Required meaning |
|---|---|
| evidence | Synthetic evidence digest, kind, review actor/status and recording time |
| permissions | Evidence link, explicit uses, observation-date coverage, effective/expiry/decision times, decision and policy version |
| permission_events | Append-only withdrawal/supersession; target grant and optional explicit replacement |
| runs | Synthetic source, completion state/times, artifact fingerprint and exact accepted identities/material hashes |
| observations | Observation/source/listing/run identity, observed time, schema, acceptance and captured/current material hashes |
| observation_events | Append-only observation revocation events |
| verifications | Exact observation/run/hash, checklist version, automated passed/failed/review decision, decision lifetime and supersession |
| authorizations | Exact run, purpose, original grant, decision lifetime and observation/verification/hash members |
| references / boundaries | Versioned synthetic geography fingerprints, evidence links, status, verification time/lifetime and CRS |
| cohorts | Exact membership digest, dataset fingerprint, authorization/run/purpose, lifetime and optional geographic binding |
| models | Model/schema version, exact cohort/dataset/member digest, synthetic generator/seed, training time/lifetime and geographic binding |

No material snapshot or training rows are embedded. Material hashes are checked for
shape and agreement across run/observation/verification/authorization/cohort links;
the evaluator cannot recompute source-property hashes or authenticate a run artifact
without underlying data. The dataset hash similarly links assertions, not actual
training results. Synthetic fixtures hash explicitly invented labels, never real
properties or coordinates. Fingerprints are not signatures.

The existing governance contracts do not define the same expiry fields for every
dependency. Manifest verification/authorization/cohort/model/geography lifetimes
are explicit **synthetic readiness policy**, not changes to the operational v1
schema or claims that those records exist in a database. `current_material_sha256`
is another fixture assertion, not a read of current listing data.

## Independent purposes and dependencies

The evaluator reports independent permission nodes for:

- `public_api_collection`
- `local_analytical_storage`
- `statistical_analysis`
- `ml_training`
- `public_prediction_serving`

The first four reuse existing purpose names. Public prediction serving is a new
**manifest-only synthetic purpose**, not an extension or reinterpretation of the
operational permission policy. Educational presentation or training never implies
public-serving rights. Existing operational training grants remain insufficient
for public deployment. The positive scenario explicitly names every use.

This initial policy is deliberately conservative: observation eligibility requires
currently eligible collection and storage dependencies; training cohorts require
analysis rights plus explicit training rights and their training-purpose build
authorization. Public serving additionally requires its separate right and an
eligible dependent model. It is not a legal interpretation of retention rights
following expiry of collection rights. Any actual collection/retention/inference
policy requires separate review rather than direct adoption of this simulation.

A feature authorization must bind the selected run, cohort purpose, original grant
and exact selected pairs. A replacement grant is never silently substituted.
The authorized set may contain additional members; the selected training cohort
must be an explicit subset, and model membership must match that exact cohort.
Generic analysis and training operation results require the corresponding cohort
purpose; the default positive fixture is a training cohort, so it does not assert
a separate analysis-purpose build authorization. Permission to analyze can be
present while the generic analysis operation is denied for that purpose mismatch.

## Fail-closed evaluation

`evaluate_readiness` takes a strict manifest, explicit timezone-aware evaluation
time, selected cohort/model IDs, requested purpose and a coordinate-based flag.
No clock is consulted. It returns deterministic states, reason codes and the
full dependency graph, including reasons propagated from blocked prerequisites.
The default request assesses public prediction serving with coordinate support.

State precedence when several failures exist is:

    withdrawn > expired > denied > stale_dependency > unsupported_geography
              > insufficient_evidence > eligible

All underlying findings remain visible; the top state does not hide other failures.
Collection and storage operation reports do not require a trained model; a training
readiness report does not require public-serving permission. Model-serving readiness
does require the full downstream chain. An invalid model blocks serving without
turning an otherwise valid cohort into invalid training input.

Checks include:

- Exactly one currently usable grant per required purpose; nonempty valid evidence,
  allowed decisions, inclusive observation coverage and exclusive expiry.
- Known effective withdrawal/supersession events apply conservatively, including
  events recorded after the supplied evaluation time. These are not historical
  as-known-then replays. Future-effective events do not block until effective.
- Completed run provenance, exact identities/material hashes, accepted observations,
  and no ambiguous/duplicate run or cohort identities.
- One selected latest unsuperseded passing verification for each exact pair,
  correct run/hash and decision lifetime. No fallback to an older passing decision.
- Explicit feature authorization matching purpose/run/original grant and membership,
  with compatible permission, verification and cohort chronology.
- Matching cohort membership/dataset digests and model training provenance/lifetime.
- Coordinate use requires both reference and boundary bindings with matching versions
  and fingerprints, usable synthetic evidence, pre-cohort verification and lifetime.

Unverified references/boundaries cannot pass coordinate readiness. Turning off a
request's coordinate flag cannot bypass geography required by the cohort/model.
Nongeographic research can be eligible only when both cohort and model explicitly
lack geographic bindings and the request is non-coordinate.

The positive geography status is deliberately named `synthetic_verified`, never
`independently_verified`. No actual coordinate or polygon is included or approved.
None of the project's 34 unverified reference coordinates is read, changed or
upgraded. The manifest does not calculate distances or map coordinates to districts.

## Invalidation and append-only semantics

Withdrawal invalidates affected permission nodes and downstream observations,
cohorts/models/use decisions. Observation revocation invalidates its dependent
cohort and model, without invalidating unrelated collection rights. Failed,
expired, stale or superseded verification and mismatched hashes also propagate.
These results do not delete or overwrite prior records.

`manifest_sha256(manifest)` normalizes timestamps and canonicalizes logical
collections. `membership_sha256(members)` binds exact selected pairs independent
of ordering. `fingerprint` is a generic canonical fingerprint; use
`manifest_sha256` for predecessor links because raw timestamps may have equivalent
but different spellings.

To assess revision n+1, supply revision n as `previous_manifest`. The evaluator
requires the same manifest ID, incremented revision and exact predecessor digest.
Every old record in every collection must remain present and unchanged. New records
and events can be appended; deletion, replacement or rewriting old decisions is
refused. New records should receive new identities; supersession/revocation events
carry the change rather than editing previous records.

An unanchored revision greater than one is insufficient evidence. This validates
one explicitly supplied history link; it does not authenticate an entire history
or persist a tamper-proof log. A root revision is a declared starting snapshot,
not proof that earlier adverse evidence was never omitted. No signing, journal,
operator authority or persistent revocation mechanism is implemented.

Pydantic freezes record attributes but nested containers remain ordinary Python
containers. The evaluator revalidates the full instance at each call, never
mutates supplied values, and compares immutable logical records for history.
Do not treat model freezing as an adversarial storage boundary.

## Preview, tests and limitations

Safe offline command from repository root:

    backend/venv/bin/python -B scripts/preview_readiness_manifest.py --scenario all

The default human-readable output shows all built-in eligible/blocked examples.
Use `--json` for full reports, or `--purpose ml_training` for training readiness.
Evaluation time is a fixed fixture timestamp, not current entitlement. No file
input, export, operational request, API or automatic approval is provided.

Focused tests:

    backend/venv/bin/python -B -m unittest backend.tests.test_readiness_manifest -v

Tests use invented records and guard evaluator/CLI execution against file,
database and network access; a fresh subprocess verifies that no analytics,
scikit-learn or RDF modules are imported. Model metadata is not a serialized model.

The user explicitly authorized geographic reference reads **only for existing
regression tests**, resolving the conflict between preserving the 340-test suite
and this step's reference-file prohibition. The new module/tests/fixtures do not
read those files. Existing database regression tests use synthetic temporary
databases; their legacy production-byte test is redirected at runtime to a
synthetic temporary stand-in with both relevant path constants patched. Existing
tests are neither edited nor skipped, and project databases remain untouched.

Remaining work includes authentic evidence acquisition, actual permission review,
verified geography/boundaries, physical-property identity and scope validation,
secure persistent dependency registries, real model validation, trusted current-time
use checks and operational withdrawal enforcement. None is enabled by an eligible
synthetic report. Phase 5 Step 3 remains deferred pending approval.
