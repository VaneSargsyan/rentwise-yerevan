# Phase 5 Step 5: offline permission enforcement and result invalidation

This layer enforces **invented metadata consistency** before trusted synthetic
callbacks. It has no live collector, file/database adapter, API connection, model
trainer or operational-serving capability. No real source permission, identity,
email, geographic approval or model is authenticated or registered. Every decision
and execution report keeps operational_authorization, real_data_eligible and
coordinate_valuation_enabled false; permission_evidence_authenticated is false.

## Reuse and authority

Existing source-permission, exact feature-authorization, ingestion, immutable
observation verification, Phase 5 readiness and geographic evidence contracts were
inspected before implementation. The layer reuses the strict Member/Manifest/ID/
hash/time models and **evaluate_readiness** as its policy evaluator. It creates no
new grant store, evidence policy or competing approval path. Existing permission
categories and operational services are unchanged. Pydantic is already installed;
no new dependency is required.

Input is a strict synthetic-only OperationRequest plus the existing readiness
manifest and a SourceBinding. The binding identifies a synthetic source context,
manifest ID and registered-in-that-fixture permission evidence ID. This is an
injected server-owned adapter assertion, not an authoritative real source registry.
A future operational adapter must obtain this mapping from trusted registered
source evidence; matching caller-made labels are not real authorization.

The sole accepted source category is synthetic. WSE and other sources, unknown
purposes/operations, raw records, private evidence, personal fields and arbitrary
parameters are rejected. No callback registry is resolved from user strings or
file paths. Synthetic prefixes and hashes cannot authenticate the caller's evidence.

## Operation and purpose separation

| Wrapper method | Required purpose |
|---|---|
| collection | public_api_collection |
| ingestion | public_api_collection |
| public_api_collection | public_api_collection |
| storage | local_analytical_storage |
| analysis | statistical_analysis |
| training | ml_training |
| serving | public_prediction_serving |

Collection, replay/ingestion and public-API collection have distinct operation
identities, but all require the existing collection right. They do not create a
new broad ingestion permission or imply rights to store, analyze, train or serve.
The five original operational purpose names remain untouched. Educational
presentation is recognized by the request schema but has no supported wrapper/
readiness mapping: it is denied rather than aliased to public prediction serving.
Public serving remains the existing Phase 5 **synthetic-only** purpose; this does
not expand operational permission_policy.USES or authorize a public API.

Collection demos bind an already registered, completed synthetic run and accept
no observation payload. This is a replay/intent-bound demonstration, not a contract
for collecting a new live run. Future pre-fetch operational authorization must
explicitly define trusted planned-run/acquisition semantics and collection scope.
No live script is modified or made safe automatically by this work.

All callbacks receiving observation IDs additionally require the existing cohort
dependency node to be eligible, including storage (whose readiness operation alone
checks permission rights). Revoked/unverified/stale observations therefore cannot
reach a storage callback merely because storage permission remains valid.

Downstream demos require the complete selected cohort's exact observation,
verification, run and material-hash members—no implicit subsets or duplicate
members. Their request grant must also match that cohort's feature-authorization
grant and explicitly cover the requested use. This deliberately conservative
adapter does not infer cross-grant entitlements. Separate-grant operational cases
need an explicitly reviewed mapping, not a relaxed fallback.

Analysis needs an analysis-purpose cohort/authorization; training needs a training
cohort; serving additionally needs the exact dependent model. Source/evidence,
run, current permission, revision/history and every applicable readiness check
must pass before a callback can run. Geographic approval cannot replace listing
permission. Known unverified geography still blocks coordinate-dependent use.

## Strict decision contract

AuthorizationDecision v1.0.0 explicitly contains source/context, operation/purpose,
bound grant, exact run and members, cohort/model identity, evaluation time, validity
interval, allow/deny, reason codes, input/source/manifest fingerprints, relevant
dependency versions/hashes and disabled operational flags. Malformed requests
return sanitized deny records with unavailable fields null; raw invalid values,
Pydantic messages, private evidence and stack traces are never echoed.

Existing grants have no mutable per-grant revision field. Therefore grant_revision
is explicitly tagged **grant_revision_kind=manifest_revision**: the immutable grant
ID/hash is bound to its containing append-only manifest revision and digest. This
is not a new database revision or approval. The exact expected revision is checked;
a new revision requires explicit reevaluation. Source evidence is represented by
opaque fixture IDs and record fingerprints, not exposed correspondence/URLs.

The validity interval is the intersection of relevant grant, observation-verification,
authorization, cohort, geography and model lifetimes as applicable. Evaluation is
at or after the start and strictly before the end. Explicit evaluation time is
normalized with the existing UTC helper. It is not an authenticated server clock;
real integration must supply trusted actual use time.

Semantic operation input SHA-256 binds the entire validated request except the
fresh evaluation timestamp. That timestamp is bound explicitly in the decision
and validity checks, and is not passed to callbacks. Thus identical operation
inputs may be reevaluated later, without treating old eligibility as a bearer
capability. Dependency fingerprints bind the snapshot used by the decision.

## Enforcement and callback scope

EnforcementBoundary exposes the seven wrappers plus execute/reuse. It revalidates
and copies each input snapshot, calls the existing evaluator afresh, checks the
wrapper operation and source/membership constraints, then invokes only an explicitly
marked SyntheticCallback. Denials invoke no callback and return no result/receipt.
Evaluator failures also deny; there is no permissive fallback.

ProtectedInputs is frozen and holds only source/operation context, exact immutable
Member tuples, cohort/model IDs and the input fingerprint. It contains no manifest,
private evidence, raw listing records, filesystem path or arbitrary payload. The
callback cannot replace the scoped members supplied to it. Full material properties
are not present, so hashes are linked to existing manifest assertions rather than
recomputed from real data. A future real adapter must verify actual payload hashes
and retrieve only authorized immutable observations.

Callbacks return only strict SyntheticResult metadata: synthetic ID, operation,
input hash, exact observation IDs and processed count. Extra/raw fields, mismatched
observations, wrong counts/operation/hash and callback exceptions produce sanitized
failure reports and no reusable result. Callback output cannot be used to claim a
real ingestion, model training or prediction. Reports distinguish executed, reused,
denied and failed outcomes; a policy allow is not itself evidence of successful
execution or permission to reuse a particular result.

**Trusted callbacks only:** an explicit marker is a programming boundary, not a
Python sandbox. A malicious callable can close over external state or bypass the
module entirely. The implementation does not claim to confine arbitrary Python,
authenticate operators, or replace OS isolation. All built-in callbacks only count
already scoped synthetic member IDs. No callback is attached to real operations.

## Receipts, withdrawal and dependency invalidation

Successful metadata results are stored immutably inside that boundary instance.
The caller receives an opaque, process-local receipt—not a serialized model or
self-authorizing decision. Mutation of the public report cannot change its cached
result. Receipts from another boundary/unknown tokens are rejected.

Reuse always revalidates current request, source binding, manifest history and
readiness. It checks the semantic input hash, source binding, whole manifest hash,
monotonic time and original exclusive expiry. No callback is invoked on reuse.
Withdrawal, expiration, supersession, observation revocation, stale verification,
changed hashes/permissions/membership/model provenance, or mismatched inputs block
reuse and return no cached data. A failed reuse invalidates that receipt for the
rest of the boundary lifetime; replaying its old request cannot resurrect it.

Whole-manifest matching is deliberately conservative: even an unrelated snapshot
change requires a new result rather than selectively trusting an old cache. The
boundary records the highest observed manifest revision/digest. A rollback or
conflicting same-revision digest quarantines that manifest ID in the instance,
preventing reuse of other outstanding receipts against a replayed snapshot.
There is no API to clear quarantine. A fresh instance loses this process-local
knowledge; it must be supplied externally trusted state in any real deployment.
This is not a durable, omniscient revocation registry.

Checks and synthetic callback execution are serialized under a boundary lock.
Eligibility is point-in-time for an injected snapshot, not proof against changes
outside this process. Future real execution needs a trusted transactional snapshot/
lease, current-state provider and persistent revocation/cache invalidation across
workers. This module neither deletes nor rewrites project data or audit records.

## Preview and verification

Safe offline command from repository root:

    backend/venv/bin/python -B scripts/preview_permission_enforcement.py --scenario all

`--json` prints full strict decisions and metadata execution reports. Built-in
examples include valid authorization, all specified denial cases, changed membership/
model provenance, and an append-only withdrawal after a successful result. The
withdrawal demo shows old-result reuse denied and a fresh callback not executed.
The CLI accepts only built-in scenarios, never data/model/database/reference paths.

Focused verification:

    backend/venv/bin/python -B -m unittest backend.tests.test_permission_enforcement -v

Tests cover purpose/source/run/member binding, callback nonexecution on denial,
immutable scoping, sanitized failures, receipt replay/cross-instance/result mutation,
exclusive expiry, history/revocation propagation and deterministic output. I/O guards
cover new evaluator/wrappers/preview; an isolated subprocess verifies no database,
geographic-loader, ontology or analytics/ML modules are imported.

Only existing regression tests may read checked-in geographic references under
the previously approved exception. Their database fixtures are synthetic temporary
databases; the legacy production-byte test is redirected to a temporary synthetic
stand-in with both relevant path constants patched. No existing test is edited
or skipped and no project database is opened. Existing synthetic ML regression
fixtures remain test-only; this step does not retrain or load an operational model.

## Prerequisites before operational integration

1. Authenticate source identity, authority and purpose-specific permission evidence;
   register it through the existing reviewed governance workflow. Emails/labels are
   not automatic operational authorization.
2. Approve environments/migrations and define pre-network collection intent, planned
   runs, retention and separate public-serving rights without broadening scope.
3. Bind actual immutable payloads to exact authorized run/observation/verification/
   material hashes, with current permission and trusted evaluation time.
4. Implement durable, authenticated, append-only revocation/dependency state and
   transactional execution/cache invalidation across workers and derived models.
5. Independently approve actual geographic coordinates/boundaries and coverage;
   validate real-world models and inference rights. All 34 existing coordinates
   remain unverified and no real boundary dataset is approved by this work.
6. Review operational security, least-privilege callbacks, data access and deployment
   independently before wiring any real collector, storage, training or API service.

Synthetic consistency, verified permission evidence, operational authorization and
real-data eligibility are four distinct stages. This implementation demonstrates
only the first; all three latter claims remain unavailable. No production API,
ingestion script, ML estimator or frontend is changed. Phase 5 Step 6 awaits approval.
