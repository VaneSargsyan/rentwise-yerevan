# Authorization evidence onboarding, freshness and revocation — 1.0.0

## Architecture and current trust boundaries

This is an **offline synthetic verification framework**, not an operational issuer
or permission-granting system. Real WSE/CBA/Overpass acquisition remains denied by
the unchanged operational provider and pre-fetch guards. No real evidence was
verified, no grant registered, no API connected and no source accessed.

Before implementation, inspected the acquisition contracts, operational provider,
pre-fetch inventory, readiness models/evaluator, source-permission normalization,
governance tests and prior authorization documentation. Reused:

- `Record` strict/frozen/extra-forbidding validation, `Identity`, `Time`, `SHA`;
- `AcquisitionRequest`/`SourceRecord` and existing purpose/operation vocabulary;
- Existing `utc` timestamp normalization and canonical `fingerprint` hashing.

Existing source-permission/readiness policy continues to decide its supported
permission workflows. This framework checks invented issuer/evidence consistency,
not a competing grant registry. In particular, it does not convert a signed claim
into an operational `allow`, add a new policy purpose or accept a completed-run
fiction for prospective acquisition. The operational resolver still accepts only
its exact deny-only provider and rejects this synthetic verifier and its reports.

The missing real trust root is explicit: there is no approved issuer registry,
authenticated external evidence verifier, current revocation feed or durable
trusted checkpoint. Local JSON, environment variables, SQL rows, hashes and
self-declared verification labels cannot supply those dependencies.

## Files created

- `backend/app/governance/evidence_contracts.py`
- `backend/app/governance/evidence_onboarding.py`
- `backend/app/governance/synthetic_authorization_evidence.py`
- `backend/tests/test_authorization_evidence.py`
- This document, `docs/authorization_evidence_onboarding.md`

No existing application, provider, pre-fetch guard, API, frontend, migration or
permission setting was modified. No dependencies were added. The workspace also
contains pre-existing work unrelated to this step.

## Versioned evidence schema

`CandidateEvidence` is strict, synthetic-only and schema version `1.0.0`:

| Fields | Semantics |
|---|---|
| `id`, `issuer_id` | Synthetic-prefixed evidence and issuer identities |
| `source`, `source_identity` | Existing canonical source contract plus exact opaque source identity |
| `permitted_operations`, `permitted_purposes` | Explicit nonempty, unique lists; requested operation and purpose must both be present |
| `scope_id` | Exact dataset/source scope; no wildcards or nearest/default scope |
| `issued_at`, `not_before`, `expires_at` | Required timezone-aware timestamps, normalized UTC |
| `revocation_status` | Candidate claim: not_revoked/revoked/unknown; never replaces provider revocation records |
| `verification_status` | Candidate/unverified/synthetic_verified vocabulary; onboarding accepts only candidate input, never self-promotes an asserted verified status |
| `evidence_format`, `format_version` | Exactly synthetic-hmac-json and 1.0.0 |
| `integrity` | Fixed test algorithm, anchor identity, normalized payload SHA-256 and test authenticity proof |

Unknown fields, unsupported versions/formats/algorithms, malformed hashes,
non-string/coerced values and missing required timestamps fail closed. Source
normalization reuses the existing strip/case/known-alias rules; identities/scopes
remain exact case-sensitive tokens. Even well-formed evidence/request pairs naming
WSE or another real source are refused before synthetic verification.

`RevocationRecord` binds evidence ID and **full candidate fingerprint** to an issuer,
unique record ID, contiguous sequence, observed/valid-until times, status, optional
revocation time and its own integrity proof. `VerificationRecord` binds issuer,
evidence ID/fingerprint and verification time inside the trusted test provider.
Records are held in immutable tuples and copied/revalidated at provider construction.

## Four distinct layers

1. **Candidate:** caller-supplied claims, with no authority from storage or syntax.
2. **AuthenticatedEvidence:** a synthetic-only projection returned after test issuer,
   proof, metadata, timing and revocation checks. It is not external authentication.
3. **OnboardingReport:** `synthetic_verified` or `denied`, fixed reason codes, evaluated
   time, exact request/evidence/policy hashes, revocation revision/hash and a strict
   deadline. It never contains an operational allow or raw proof/document body.
4. **Operational enforcement:** unchanged, deny-only. These reports, projections and
   verifier objects are neither bearer tokens nor registered operational providers.

Every report retains `operational_authorization=false`, `real_data_eligible=false`,
`external_evidence_authenticated=false`, `network_accessed=false` and
`database_accessed=false`. Successful fixture checks do not establish legal rights,
real issuer identity, real source authorization or geographic truth.

## Issuer registry, integrity and authenticity

The registry is fixed to the invented `synthetic-authority-1`,
`synthetic-source-1`, `synthetic-rentals` scope and public test anchor. A candidate
cannot register its own issuer or select another verifier by a path/config string.
Missing/untrusted provider or issuer denies. Only the exact built-in
`SyntheticEvidenceVerifier` type is accepted; arbitrary providers/callbacks are
not invoked. Provider exceptions become fixed sanitized denial codes.

The algorithm is **hmac-sha256-test-only**, using an explicitly PUBLIC INVENTED
TEST ANCHOR. It is not a private key, production secret, externally issued signature
or authentication of a real organization. Anyone with the source can generate
these test proofs; that is why the entire interface is synthetic-only and cannot
be attached to operational acquisition. No cryptographic library was added.

Proof input is a domain string, newline, and SHA-256 of the existing canonical
normalized payload excluding its integrity object. Domains differ for candidate
evidence and revocation records. SHA/HMAC comparisons use `hmac.compare_digest`.
Timestamp/source normalization occurs before fixture signing. The full candidate
fingerprint, including proof, binds verification/revocation records; changing
scope, rights, dates, source or proof invalidates that binding. Unknown anchors,
invalid proof/hash, mismatched issuer and unsupported algorithms deny.

## Onboarding workflow

`onboard_evidence(candidate, request, evaluated_at=..., provider=..., policy=...)`:

1. Validate/copy candidate, exact request, explicit test clock and strict policy.
2. Require synthetic source, fixed issuer registry, exact source identity/scope,
   and explicit requested purpose/operation; reject duplicate/empty rights lists.
3. Reject self-verified/unresolved/revoked candidate claims.
4. Require the configured fixed synthetic verifier and validate integrity/proof.
5. Check issuance, validity, evidence age and matching verification record age/time.
6. Require authenticated, bound, contiguous revocation history with current status.
7. Produce a bounded synthetic report only when all checks pass; otherwise deny.

Storing a candidate does not perform any of these steps. Repeating onboarding does
not rewrite its issuance, verification or revocation timestamps. Reverification
requires a separately supplied new matching verification record in the trusted
synthetic provider, not merely calling the function again or changing a status
label. There is no collector or user callback in this workflow.

Purpose-specific rights stay separate: collection does not imply storage, cleaning,
training, statistics, public display or recurring collection. The request and
candidate must explicitly match the intended purpose and operation. A successful
synthetic ML-purpose check does not train a model or grant operational ML rights.

## Deterministic freshness policy

`FreshnessPolicy` v1.0.0 defaults:

| Limit | Default |
|---|---:|
| Maximum evidence age | 2,592,000 seconds (30 days) |
| Maximum verification age | 3,600 seconds |
| Maximum revocation snapshot age | 300 seconds |
| Maximum decision age | 60 seconds |
| Maximum accepted clock skew | 5 seconds |

These are explicit **test policy defaults**, not WSE terms or an approved operational
risk policy. Policy values are bounded strict integers; booleans/unknown fields
are rejected. Tests always inject explicit timezone-aware evaluation time; the
onboarding functions never consult the system clock.

Rules:

- `issued_at <= not_before < expires_at` is mandatory.
- Validity begins at not-before inclusively and ends at expiry exclusively.
- Issuance/verification/revocation observations later than evaluation + skew deny.
- Skew tolerates limited observation-clock disagreement only. It does **not** move
  not-before earlier, extend expiry, or extend any age/deadline limit. A future-issued
  document still cannot be used before its explicit not-before instant.
- Verification must be on/after issuance; revocation observations must be on/after
  issuance and nondecreasing by revision.
- Each maximum age is exclusive: a record at exactly its age limit is stale.
- Missing timestamps, invalid chronology, unavailable freshness or stale state deny.

The report deadline is the minimum of evidence expiry, issuance + evidence-age
limit, verification time + verification-age limit, revocation observation +
revocation-age limit, revocation valid-until, and evaluation + decision-age limit.
No timestamp is silently refreshed, and no validity is invented from filesystem
mtime or receipt time.

## Revocation, pending requests and cache protection

Unknown, missing, stale, mismatched, malformed or bad-proof revocation information
denies. No missing state is interpreted as not-revoked. Sequence gaps, duplicate
sequences/IDs, reordered times and changed same-revision contents deny. Known
revoked evidence remains denied even if a later row claims not-revoked; a new
reviewed evidence identity would be required. Unknown historical status is also
conservatively unresolved, not silently replaced by a favorable later row.

`recheck_pending_evidence` always reruns complete onboarding using the supplied
**current** provider before considering an old positive report. It validates exact
request/evidence/policy binding, age/deadline and revocation revision/hash. It never
extends the prior report's deadline. A newer revocation while a request is pending
therefore blocks the pending check; an old positive does not override it.

`EvidenceOnboardingSession` adds process-local watermarks and an append-only report
journal. Once it observes a verified revocation, replaying the older provider/report
remains denied. It also rejects known revision rollback, clock rollback, same-ID
content replacement and changed same-revision snapshots. Returned journal records
are defensive copies; callers cannot rewrite its audit through returned lists.
The provider's `with_revocation` returns a new snapshot, leaving old records intact.

A future acquisition integration **must recheck immediately before network-capable
initialization**, and must define atomic authority/lease/cancellation semantics for
events arriving after that check. This step executes no network callback and does
not implement that operational race-control layer. The current operational guard
always denies independently of these reports.

The journal is single-process, nonpersistent and not a sandbox or multi-worker
trusted registry. A restarted/new session or a caller that never supplies a newer
event cannot discover that external event. Authentication of current state,
persistent anti-rollback checkpoints and trusted time remain unresolved. These
limitations must not be hidden by caching synthetic approvals.

## Synthetic lifecycle examples

Executed using the built-in fixture and explicit test times:

```text
synthetic_onboarding: synthetic_verified / synthetic_evidence_consistent
revoked_while_pending: denied / evidence_revoked
replayed_old_snapshot: denied / known_revocation_cannot_be_overridden
operational provider given the synthetic verifier: deny
```

All cases keep operational authorization false. Fixtures contain only invented
identities, dates, hashes and proofs; no real permission document, private key,
credential, listing, geographic asset or contact data is included.

## Verification

Commands executed from repository root:

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_authorization_evidence
backend/venv/bin/python -B /tmp/rentwise_operational_tests.py backend.tests.test_authorization_evidence backend.tests.test_operational_authorization backend.tests.test_acquisition_authorization backend.tests.test_wse_ingestion
backend/venv/bin/python -B -m unittest backend.tests.test_governance_migrations backend.tests.test_source_permissions backend.tests.test_observation_verification backend.tests.test_feature_authorization backend.tests.test_readiness_manifest backend.tests.test_permission_enforcement
backend/venv/bin/python -B /tmp/rentwise_operational_tests.py
git diff --check
```

The temporary runner is the explicit file-inventory harness documented in
`backend_legacy_errors_and_real_data_readiness.md`, with optional module arguments.
It replaces both the ingestion test's protected DB_PATH and repository protected
DB_PATH with the same temporary synthetic SQLite fixture. No project database is
opened. Existing regression-only reference-file reads use the prior approval;
new evidence code/tests load none of those datasets.

New tests cover schema/version/issuer failures; source/purpose/operation/scope
substitution; expiry/not-before/age/skew boundaries; missing timestamps; proof/hash
and anchor tampering; absent/untrusted/failing verifier; stale/missing verification;
unknown/missing/stale/mismatched/revoked revocation state; pending cache expiry,
revision/hash/policy/request substitution; known adverse-event rollback; audit
immutability; deterministic results and no synthetic-to-real escalation.

The positive and denied onboarding lifecycle runs with `open`, `Path.read_text`,
`Path.read_bytes`, SQLite connection, Requests session construction and socket
connection patched to raise. Existing real WSE fetch remains denied with network
constructor and DNS spies confirming zero calls. These are offline behavior tests,
not a sandbox guarantee or live-source verification.

| Run | Passed | Assertion failures | Errors | Skips |
|---|---:|---:|---:|---:|
| New evidence/freshness/revocation tests | 38 | 0 | 0 | 0 |
| Evidence + existing operational/acquisition + ingestion | 116 | 0 | 0 | 0 |
| Existing focused governance | 115 | 0 | 0 | 0 |
| Complete backend inventory, 32 modules | **675** | **0** | **0** | **0** |

The final complete run took 90.899 seconds, preserving all 637 prior tests and
adding 38. The complete inventory was rerun after a final denial-reason reporting
adjustment; both complete runs passed (the earlier run took 90.225 seconds).
Focused counts overlap the complete inventory rather than adding unique tests.
`git diff --check` passed.

All 61 relevant research API/coordinate tests are included in the complete
inventory, not a separate new HTTP verification. Frontend tests/build/lint were
not rerun: no frontend or API contract changed. No live-source requests, migrations,
real-data training, model artifact loading or deployment were performed.

## Remaining blockers and next step

Operational authorization remains **DENY**. Needed before any future real evidence
integration: approved authority identities and purpose/source rights interpretation,
real authenticity verification and secure trust-anchor distribution, current
revocation/freshness service semantics, trusted time, durable anti-rollback/audit
state, lifecycle/retention policy, and independent review of race/lease handling.

Recommended next step: review that operational trust/authority specification and
provider conformance threat model using mocks. Do not connect this synthetic verifier
to acquisition or replace the deny-only provider. Any real-source evidence onboarding
adapter is a separate gated implementation requiring explicit approval.
