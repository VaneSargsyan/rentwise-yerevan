# Offline acquisition authorization contract — 1.0.0

> Integration update: the subsequent [operational pre-fetch step](operational_authorization_prefetch_integration.md) now blocks the known live WSE/CBA/Overpass entry points. The unguarded-path findings below describe this document’s earlier implementation state; synthetic positive behavior is unchanged.


## Existing architecture and scope

Inspected the legacy-error/readiness review, `scripts/ingest_wse.py`,
`ingestion/wse_client.py`, `exchange_rates.py`, ingestion repository, source
permission policy, readiness manifests/evaluator, exact membership enforcement,
permission/enforcement tests and existing preview workflows before implementation.

The live CLI currently invokes `fetch_properties()` before source permission
checking; that function may construct a requests session. Its explicit commit
path protects production files but does not authenticate collection rights.
Existing immutable observations/extraction enforce completed-run membership for
later analysis; they must not be fabricated for a future acquisition. Phase 5's
synthetic enforcement also binds completed runs, so it is not a prospective live
collector authorization adapter.

The existing `evaluate_readiness(..., purpose='public_api_collection')` already
evaluates collection independently of completed runs/cohorts/models. The new
wrapper reuses that evaluator and its existing grant/evidence/event/history
semantics, plus `Record`, `Manifest`, `Time`, `opaque`, `utc` and canonical
fingerprints. It adds prospective source/operation/scope binding and a trust check;
it does not create a second grant store or operational permission policy.

**This is an isolated offline boundary. Existing live collectors were not wired to
it. No claim is made that the entire ingestion system is now protected.** No new
dependency, network permission, API route, frontend change, scheduler, actual
source evidence or operational configuration was introduced.

## Typed contracts

`acquisition_contracts.py` uses the existing strict, frozen, extra-forbidding
Pydantic base. Evaluation copies and validates supported input dictionaries or
exact contract instances. Unknown fields/coercions and unsupported objects deny
without invoking their arbitrary serialization methods. Frozen models are not a
sandbox for hostile Python code; their nested collections are copied on entry.

| Record/field | Semantics |
|---|---|
| All records: schema_version | Exactly `1.0.0` |
| Request/context: source | Canonical `synthetic` or `wse`; strip/case normalize, `wse.am` maps to `wse`; other sources denied |
| source_identity | Explicit opaque identity; case-sensitive exact matching, no DNS/URL resolution or inferred source ownership |
| Request: planned_run_id | Proposed opaque run identity; no completed run or observation is invented |
| Request/context: purpose | Explicit purpose, described below; only collection is executable in the test path |
| Request: operation | `manual_snapshot` or `recurring_snapshot` |
| Context: permitted_operations | Explicit list; missing match/duplicate claims deny |
| Request/context: scope_id | Exact source/dataset scope token; no wildcard expansion |
| Context: grant_id | Exact selected grant in the existing manifest |
| evidence_reference | Exact synthetic evidence ID in the existing manifest, bound to selected grant; not a document body, URL or credential |
| evidence_verification | `unverified`, `independently_verified`, or `synthetic_test_verified`; a caller's label is never evidence authentication |
| evidence_valid_until | Optional timezone-aware evidence expiry, exclusive; grant validity remains mandatory under existing Manifest |
| current_decision | `allow` or `deny`; omitted defaults to **deny** |
| manifest / previous_manifest | Existing versioned evidence/grants/events; original append-only predecessor validation retained |
| Guard: evaluated_at | Required timezone-aware controllable clock input; normalized UTC, no ambient clock/environment lookup |
| Outcome | Typed decision/outcome, fixed human-readable explanation, sorted reason codes, normalized time and request/context hashes |

The existing Permission record supplies effective/expiry dates, observation
coverage, decision chronology, evidence link, use vocabulary and restrictions.
Expiry is exclusive; the effective instant is inclusive. Prospective acquisition
time must also be inside the grant's inclusive observation-coverage interval.
Known effective withdrawal/supersession events invalidate the selected grant.
Ambiguous qualifying grants deny; no silent replacement or default selection.
Fingerprints bind inputs but are not signatures, permission tokens or authority.
No outcome is cached or accepted as a reusable authorization receipt.

## Purpose separation

| Explicit purpose | Relation to this boundary |
|---|---|
| `public_api_collection` | Acquisition; only possible test execution purpose |
| `local_analytical_storage` | Storage; denied here |
| `cleaning_transformation` | Cleaning/transformation intent; denied here, not added to operational grant vocabulary |
| `ml_training` | Training; denied here |
| `statistical_analysis` | Derived statistical analysis; denied here |
| `educational_presentation` | Existing educational presentation intent; denied here |
| `public_display` | Separate public-display intent; denied here, grants no raw-listing/public-serving entitlement |
| `automated_recurring_collection` | Separate recurring intent; denied here |

Even a local operation list containing `recurring_snapshot` cannot enable it.
Frequency entitlement, trusted scheduling and rate/completeness policy do not
exist in this boundary. A one-off collection grant cannot supply them. None of
these request labels expands `permission_policy.USES`, activates downstream use
or reinterprets educational presentation as public prediction serving.

## Guard and trust semantics

Public entry point:

```python
guard_acquisition(request, context=None, *, evaluated_at,
                  provider=None, collector=None)
```

1. Validate/copy request, time and context; default missing/invalid inputs to deny.
2. Check exact source identity, purpose, operation, scope, explicit decision and
   evidence expiry/status. **All real WSE requests are denied** because there is
   no authenticated real-source authority provider.
3. Accept only the exact built-in `SyntheticDecisionProvider` for a positive test.
   No caller callback/provider, subclass, factory, environment flag, local file or
   boolean can install a production trust root. Arbitrary providers are rejected
   without calling them.
4. The test provider recognizes only an invented source/scope/evidence binding,
   `synthetic_test_verified` label and fixed invented evidence hash. An
   `independently_verified` local claim still cannot select this trust path.
5. Reevaluate existing collection readiness and exact bound grant/evidence plus
   prospective coverage. No completed run, cohort, listing, model or geography
   is needed or manufactured. Provider/evaluator exceptions return sanitized deny.
6. Only after these checks can the **exact built-in `InMemoryCollector`** execute.
   Its callback merely increments a counter, has no injected function/URL/path,
   and returns no listing data. Arbitrary callables, wrapped WSE collectors,
   constructors/factories and subclasses are rejected, even after synthetic
   permission checks pass. No network-capable object is instantiated by the guard.
7. Callback exceptions produce `collector_failed`, never a successful acquisition;
   raw exception text/return values are never exposed. The decision reflects the
   prior test authorization; `callback_executed` means invocation was attempted.

Every result has `operational_authorization=false`, `real_data_eligible=false`,
and `permission_evidence_authenticated=false`. Positive outcomes are explicitly
`executed_test_only`, `test_only_positive=true`. This is synthetic internal
consistency and a test trust root, not actual independent evidence verification.
There is no way to enable real WSE acquisition through configuration.

The exact-type restrictions intentionally sacrifice arbitrary callback extensibility
in this offline version. They do not claim to prevent malicious code in the same
Python process from monkeypatching modules or bypassing the guard. A future live
adapter needs a reviewed trust/persistence boundary and authenticated current
source authority; merely wrapping a function with a synthetic marker is insufficient.

## Protected entry points and remaining bypasses

Protected: calls made through `governance.acquisition.guard_acquisition`. The
new preview uses this boundary with built-in fixtures and the harmless collector.
There is no production/live entry point attached to it.

Unchanged and **not protected by this new guard**:

- `scripts/ingest_wse.py` live branch and imported `fetch_properties` alias;
- `ingestion.wse_client.fetch_properties`, `make_session`, caller-supplied sessions;
- `exchange_rates.fetch_rate` and its session construction (separate CBA service);
- `ingestion_repository.commit_ingestion` (persistence, not permission authority);
- Direct imports/calls to network libraries or callbacks outside this boundary.

Other network-capable tooling such as `scripts/fetch_universities.py` is outside
this listing-acquisition boundary and was not activated. Legacy CSV import/model
scripts are not upgraded to governed paths by this change. Do not run live
collection under the assumption this isolated wrapper protects those entry points.

Safe integration was possible for the new isolated boundary without refactoring
legacy behavior. Wiring it into real acquisition is deliberately deferred: a real
provider does not exist, and the synthetic-only callback must not be substituted
with a live collector under test approval.

## Fixtures and offline verification

`synthetic_acquisition.py` defines deterministic scenarios using an invented source,
a prospective planned run and a minimal existing manifest containing permission
metadata only (no completed runs, observations, cohorts or models).

Scenarios: positive test only, missing authorization/evidence, unverified/expired
evidence, wrong source/purpose/operation, malformed context, revoked/superseded
permission, unsupported source, explicit denial, apparently valid but untrusted
local evidence. No documents, credentials, access tokens or real approval claims
are included. The demonstration date is a fixed **invented test clock**.

Tests additionally cover exact expiry/effective boundaries, future evidence and
decisions, grant expiry, coverage bounds, ambiguous grants, unrelated uses,
changed evidence hashes/reviews/kinds, evidence/grant substitutions, wrong scope,
unknown fields, malicious strings, provider exceptions, typed/dict equivalence,
no mutation, determinism, duplicate operation claims, recurring denial, real-source
normalization, no cached success after withdrawal and callback failures.

Denied tests use mocked callbacks and `requests.Session` constructors and assert
zero calls. All preview scenarios additionally run with requests session creation,
socket connection, SQLite connection, `open`, `Path.read_text` and `Path.read_bytes`
made to raise. This is executable I/O isolation coverage, not a claim of live-source
verification. No actual network request was made.

Commands executed from repository root:

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_acquisition_authorization
backend/venv/bin/python -B -m unittest backend.tests.test_governance_migrations backend.tests.test_source_permissions backend.tests.test_observation_verification backend.tests.test_feature_authorization backend.tests.test_readiness_manifest backend.tests.test_permission_enforcement
backend/venv/bin/python -B /tmp/rentwise_backend_review_tests.py
backend/venv/bin/python -B scripts/preview_acquisition_authorization.py --scenario all
git diff --check
```

The full runner is the same temporary, explicit-file-inventory unittest harness
shown in `backend_legacy_errors_and_real_data_readiness.md`. It redirects both the
ingestion test's imported protected `DB_PATH` and the repository protected constant
to one temporary synthetic SQLite stand-in. No project database bytes are read or
written. All existing tests execute; existing regression-only reference-file reads
retain the prior approval. The new guard/preview reads none of those files.

Final results:

| Run | Passed | Assertion failures | Errors | Skipped |
|---|---:|---:|---:|---:|
| New acquisition tests | 31 | 0 | 0 | 0 |
| Existing focused governance/authorization | 115 | 0 | 0 | 0 |
| Complete backend inventory, 30 modules | 611 | 0 | 0 | 0 |

The complete run preserved all 580 previous tests and added 31; its runtime was
91.143 seconds. Existing ingestion and all 61 research API/coordinate tests passed
within that run. The focused runs overlap the full inventory, not additional unique
tests. All 14 CLI scenarios executed; only `allowed_test_only` executed its harmless
callback. `git diff --check` passed.

Frontend tests, build/lint and live HTTP/source verification were not rerun; no
frontend or API code changed. No manual live-source verification is claimed.

## Deployment restrictions and next step

This module is not deployable authorization infrastructure. Real evidence cannot
be independently authenticated here, so real acquisition always denies. The caller
supplies test time/current context; no live authority feed, trusted clock,
persistent anti-rollback checkpoint, frequency entitlement or revocation service
has been implemented. A fresh evaluation of an old caller-made snapshot cannot
discover a real withdrawal. Prior-model/cohort invalidation is still the existing
separate governance responsibility.

Next: design and review the operational authority-provider interface and pre-fetch
integration plan using mocks. Define authenticated evidence/source binding,
current adverse-event retrieval, trusted time, freshness/rollback policy, frequency
rights and all collector entry points before any live adapter is implemented.
Actual permission evidence requires separate private review and explicit approval.
Do not wire the test provider into WSE, activate scheduling, migrate databases,
train real models, or deploy based on passing synthetic tests.
