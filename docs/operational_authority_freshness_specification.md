# Operational authority, freshness and revocation specification — 1.0.0

## 1. Status and current architecture

**Specification and offline contract tests only. Operational acquisition remains
DENY.** No real issuer, credential, trust anchor, external service, durable backend,
trusted clock or authorization was created. WSE, CBA and Overpass pre-fetch guards,
research APIs, frontend, models and operational configuration are unchanged.

Inspected the actual acquisition/evidence contracts, operational provider, source
normalization/purpose vocabulary, readiness evaluator, evidence verifier/session,
process-local journal, acquisition entry-point inventory and governance tests.

Reusable current guarantees:

- Strict `Record`, `Identity`, `Time`, `SHA`, `AcquisitionRequest` and canonical
  hashing/UTC normalization; source/purpose/operation/scope are explicit.
- `CandidateEvidence`, `FreshnessPolicy`, verification/revocation records and
  `EvidenceOnboardingSession` verify invented evidence and retain process-local
  adverse state. No real authentication or durable checkpoint exists there.
- The operational resolver accepts only its deny-only provider; a local assertion,
  SQL row, signed-looking document, mock object or synthetic approval cannot select
  operational authorization. Known external acquisition entry points remain blocked.

The new isolated modules **reuse**, rather than replace, that policy and evidence
logic. `authority_contracts.py` specifies missing interfaces and records.
`authority_mocks.py` models future invariants only with exact test adapter types,
invented identities and an in-memory collector. Nothing imports those mocks into
operational provider resolution or the live collectors.

## 2. Proposed architecture and trust boundaries

```mermaid
flowchart TD
    R[Strict proposed acquisition] --> G[Future pre-fetch coordinator]
    G --> A[Authenticated authority registry]
    G --> E[Evidence authenticity verifier]
    G --> T[Authenticated time with uncertainty]
    G --> V[Current authenticated revocation state]
    A --> C[Atomic high-water checkpoint]
    V --> C
    T --> C
    C --> X[Independent anti-rollback anchor]
    C --> L[Bounded one-use lease]
    L --> P[Fresh pre-fetch revalidation]
    P --> N[Future bounded collector]
    O[Current operational provider: DENY] -. no connection .-> N
```

All solid external/durable/collector components are **future requirements**, not
services deployed by this step. Tests substitute in-memory adapters. The current
operational provider never reaches a network-capable collector.

Four distinct claims must not be conflated:

1. **Identity:** a label identifying an issuer.
2. **Trust relationship:** independently approved authority/delegation for a source,
   exact uses, operations, scope, validity and verification keys.
3. **Authenticated statement:** exact evidence bytes/projection verified against
   that current trust relationship, not merely a checksum or readable document.
4. **Authorization decision:** current intersection of statement, authority,
   purpose, revocation, time, durable checkpoint and execution constraints.

An email address, domain, accessible API, source name, local file, environment flag
or unsigned statement establishes none of the later claims by itself. Real trust
onboarding requires independent evidence review and explicit approval. Synthetic
prefixes and public test proofs are not authentication of a real organization.

## 3. Typed interfaces and authority verification contract

New future-facing Protocols:

| Interface | Required semantics |
|---|---|
| `AuthorityRegistry.lookup(authority_id)` | Resolve a current authenticated, source-bound trust relationship or fail; never discover trust from candidate-controlled URL/config |
| Existing evidence verifier interface | Authenticate exact evidence against approved algorithm/key epoch and issuer/source/scope/rights; the existing concrete verifier remains synthetic-only |
| `TrustedTime.read()` | Return availability, source/basis, UTC estimate, uncertainty, attestation expiry, monotonic reading and boot identity |
| `AntiRollbackState.observe(observation)` | Atomically validate and advance authority/evidence/time high-water state, with independently anchored integrity, or fail |
| `AntiRollbackState.validate_receipt(receipt)` | Refuse a stale/replaced checkpoint immediately before mock execution; not a permanent bearer authorization |

`AuthoritySnapshot` is a strict versioned synthetic test projection: authority ID,
source identity, relationship, owner/delegate role, delegation evidence binding,
purposes, operations, scopes, authority sequence, anchor ID/epoch, active/suspended/
revoked status, last verification time and validity interval. Future production
adapters must supply authenticated equivalents; copying this local model is not
an authority-verification mechanism.

Normative future requirements:

- Establish source ownership or bounded delegation independently. A delegate cannot
  grant a purpose/operation/scope its parent lacks. Parent/delegate expiry and
  revocation must enter the final deadline/dependency graph.
- Bind every permission statement to issuer, source identity, exact scope and
  requested purpose/operation. Never silently union grants or infer ML, storage,
  derived publication, public display or recurring rights from collection.
- Authenticate issuance, evidence format/version, algorithm, normalized content
  and current key epoch. Reject unsupported algorithms/versions and ambiguous
  authorities/keys. Pin actual evidence semantics, not only a digest.
- Trust anchors must be separately reviewed, server-owned, versioned and protected
  against rollback. Candidate data cannot register/replace them.
- Rotation increments authority/anchor ordering. Define approved overlap intervals,
  old-key retirement/revocation and whether pre-existing statements survive. Final
  revalidation invalidates pending leases affected by an epoch/authority change.
- Suspension stops new/active uses pending explicit authenticated reinstatement.
  Revocation cannot be undone by an older registry snapshot. Reinstatement must be
  a new reviewed event, not status mutation or a favorable lookup retry.
- Unknown/untrusted authority, unavailable registry, failed authentication or missing
  delegation means DENY. No lookup failure may fall back to a previous positive.

Audit metadata must bind request/evidence/policy hashes, issuer and key epoch,
trust/delegation references, verification/revocation revisions, time source/interval,
checkpoint receipt and fixed outcome/reason codes. Keep private documents and
credentials outside public outputs; a hash does not prove legal interpretation.

### What the mocks actually establish

`MockAuthorityRegistry` returns only a configured synthetic snapshot. Its trust/
ownership/delegation fields are **fixture assertions**, not external verification.
The existing verifier checks its public invented HMAC anchor; no real signatures
are verified. Only the initial test anchor/epoch is executable. Rotation advances
mock high-water state and then denies until separately reviewed verifier support;
it does not perform production key rollover. Delegation tests require a separate
binding, but authenticate no real delegation document.

## 4. Freshness and effective deadlines

Reuse `FreshnessPolicy` defaults: evidence age 30 days, verification age 3600s,
revocation age 300s, decision age 60s, limited provider timestamp skew 5s.
`ContractPolicy` adds uncertainty <=1000ms, response budget 2000ms, wall/monotonic
step disagreement <=5000ms and mock lease <=30000ms. These are **test policy
parameters**, not approved WSE terms, statistically selected limits or production
security thresholds. All policy fields are strict and versioned.

Let the trusted time interval be `[L, U]`, with `U = wall + uncertainty`.

- Begin-use checks require `L >= all not-before bounds`.
- Expiry/maximum-age limits are exclusive and checked against **U**.
- Verification/revocation timestamps must be present, authentic and chronologically
  consistent. Limited skew never extends not-before, expiry or a maximum age.
- Delayed responses consume time/lease budget. Measure end-to-end delay with a
  monotonic clock and validate again after provider work, not only at request start.
- Unknown freshness, stale responses, unavailable authority/time/revocation or
  unsatisfied offline policy means DENY. Offline availability is not a reason to
  reuse an unverifiable cached positive.

The future wall deadline MUST be the earliest applicable bound:

```text
D_wall = min(
  evidence expiry,
  issuance + maximum evidence age,
  verification + maximum verification age,
  revocation observation + maximum revocation age,
  revocation snapshot valid-until,
  authority/delegation/trust-anchor expiry,
  authority verification + maximum authority-verification age,
  time-attestation expiry,
  original cached-decision deadline,
  initial lease deadline,
  policy execution/cache limit
)
D_mono = mono_now + floor(max(0, D_wall - U_now) * 1e9)
```

Both wall and monotonic deadlines must remain unexpired. Production arithmetic
should use integer durations and conservative rounding. No cache refresh may
extend the original statement/lease bounds. A genuinely new evaluation requires
fresh dependencies; changing a cached timestamp is not reverification.

The mock authority-verification age conservatively reuses the existing revocation
age policy. Future reviewed policy should define authority/key/delegation freshness
independently rather than assume this test alias is operationally appropriate.
The mock has no separate real key-validity certificate; authority validity bounds
its fixed anchor test. All report flags remain false for operational authorization.

## 5. Revocation contract

A future feed must authenticate evidence/authority IDs, statement fingerprint,
issuer, status, sequence/equivalent ordering, observation/valid-until times and proof.

- Explicit revoked means DENY; missing, unknown or stale means DENY.
- Older sequences cannot replace newer ones, including after restart. Conflicting
  contents at one revision require quarantine/reconciliation, never arbitrary choice.
- Authority and evidence ordering are separate. Authority suspension/revocation and
  key retirement can invalidate many dependent statements/leases simultaneously.
- Persist authenticated adverse events independently of whether the original grant
  is still usable. Production feed ingestion must not discard a valid revocation
  merely because some unrelated positive-eligibility check fails.
- Concurrent workers must share an authoritative high-water checkpoint. Successful
  reads without an atomic compare/advance are insufficient.
- After provider failure, obtain current authenticated state and compare it with
  retained high-water marks before recovery. Do not erase adverse state, reduce a
  sequence or resurrect an old positive to restore availability.

The mock reuses the existing full revocation-history evidence checks. When they
expose a validated revision, it persists that revision, including known revoked
state, before returning denial. If onboarding cannot validate the history at all,
no favorable status is manufactured. It is **not** a standalone production negative-
event ingestion service; decoupled adverse-event capture remains future work.

## 6. Trusted time assumptions

`TimeReading` carries source ID, basis (`synthetic_test`, `local_system`, unavailable),
availability, wall time, uncertainty, monotonic nanoseconds, boot identity and expiry.
The positive mock accepts only its exact `MockClock` with a synthetic test source;
a local-system-clock claim is explicitly insufficient.

Future requirements:

- Define authenticated time-source identity, freshness, uncertainty and failure
  behavior. A machine's wall clock alone is not externally trusted.
- A monotonic clock measures elapsed durations but cannot establish calendar time
  or survive reboot as the same timeline.
- Compare wall progression with monotonic elapsed time and persisted checkpoints;
  deny on rollback, unacceptable jumps or source disagreement. Bound uncertainty
  and reject ambiguous validity boundaries, rather than average disagreement away.
- A forward jump may expire a lease; it cannot make stale data fresh. A backward
  jump cannot renew an evidence/cache deadline.
- On restart require current authenticated wall time, retained durable checkpoint
  and new boot identity. Old monotonic leases cannot resume across boots. Retired
  boot identities must not be replayed.
- Define production source/quorum selection, uncertainty-interval reconciliation
  and jump limits explicitly. No trusted network time service is fabricated here.

In a multi-host design, monotonic readings must be scoped to their authenticated
host/clock/boot domain; never compare raw monotonic values from unrelated hosts.
Retain wall-time/issuer high-water continuity across workers, while validating each
worker's boot-bound elapsed deadline separately. The mock deliberately models one
clock domain and sequential boots, not a distributed multi-clock store.

The mock checks before/after-provider clock progression, total response delay,
attestation validity and uncertainty. Checkpoint state records a nondecreasing
conservative wall upper bound plus monotonic/boot state; zero-uncertainty rollback
and wall/monotonic divergence are tested. Production policy must additionally
specify handling of center-time changes within overlapping uncertainty intervals;
this prototype is not a general secure clock implementation.

## 7. Durable anti-rollback design

`CheckpointObservation` binds authority sequence/hash/anchor epoch, optional exact
evidence fingerprint and revocation sequence/hash/status, plus clock/boot state.
`CheckpointReceipt` is revision + digest, not permission.

Normative production storage semantics:

1. Atomically read/compare/advance authority-specific and evidence-specific marks.
2. Reject lower ordering, conflicting same-revision content, evidence-ID substitution
   and attempts to replace known revocation with a favorable prior snapshot.
3. Commit checkpoint plus append-only audit with concurrency control/CAS. Conflict
   requires fresh state/revalidation; it must not be treated as a successful read.
4. Bind recoverable storage integrity to a separate trusted anti-rollback anchor:
   e.g. a reviewed independently retained checkpoint or equivalent approved trust
   service/hardware boundary. This spec chooses no production product or credential.
5. Recovery must verify continuity and reconcile crash/partial-commit states before
   allowing work. Missing/corrupt/unavailable image or anchor means DENY.
6. Record authenticated time/boot ordering and deny old boot/clock replay.
7. Define backups, migrations, retention and safe compaction. Deleting high-water
   tombstones or resetting the anchor cannot silently make old evidence current.
   Keep enough independently anchored ordering to prevent identifier/key reuse
   attacks after cleanup; real legal/retention review is still required.

**Ordinary persistence alone is not anti-rollback protection.** An attacker or faulty
restore can replay an old, internally valid database and its checksum/hash chain.
If the checkpoint anchor is in the same restored trust domain, both can roll back.
Hashes detect alteration only relative to a trustworthy retained reference.

### Mock persistence and its limits

`MockStoreImage` retains state/audit in memory; new coordinators/store adapters can
reuse it to model restart. `MockExternalAnchor` retains an independent revision/hash.
The store serializes compare/update with locks, clones state before committing,
appends hash-bound observations and rejects image/anchor mismatch. No file or
production database is involved.

Tests cover concurrent updates, no lost newer sequence, conflicting revisions,
restart, image corruption, image-only rollback and unavailable anchor/storage.
A **counterexample test** restores both image and anchor and demonstrates that
this coordinated rollback is undetectable by the model. It still grants no real
permission. This establishes why actual independent durability/trust is required.
The mock's two-lock in-memory commit is not a distributed crash-consistency protocol,
transaction log implementation, multi-host store or durable credential registry.

## 8. Pre-fetch sequence and TOCTOU

The future coordinator MUST:

1. Validate the exact proposed acquisition and immutable request identity.
2. Resolve authenticated authority/source ownership or bounded delegation.
3. Authenticate exact permission evidence under current approved key/policy.
4. Match source, purpose, operation and scope explicitly.
5. Verify trustworthy time, uncertainty, validity and all freshness bounds.
6. Obtain current authenticated revocation/authority status.
7. Atomically check/advance durable high-water marks.
8. Issue an opaque, bounded, request/dependency-bound one-use lease.
9. Immediately before network-capable initialization, repeat current verification,
   time/deadline and durable-state checks; consume the lease without fallback.
10. Deny on any failure, including a changed checkpoint between revalidation and
    the final local check. A fresh result cannot extend the original lease deadline.

`MockPreFetchCoordinator` exercises this order using the existing evidence verifier
and a process-local opaque `MockLease`. Serialized reports, foreign/restarted
coordinator leases, reused leases and arbitrary collector factories cannot execute.
Only the exact existing `InMemoryCollector` test double can run after mock checks.
A failed revalidation consumes the original mock lease. Final wall/monotonic checks
use the minimum of original and refreshed deadlines; clock rollback after refreshed
verification also blocks execution. A changed checkpoint refuses the callback.
Potentially delayed checkpoint validation precedes the very last clock/deadline
check, so a receipt-read delay cannot consume the remaining lease unnoticed.

**Pre-fetch revalidation cannot prevent a revocation occurring after its final
check.** The same applies after releasing a local checkpoint lock. No distributed
atomicity with an external issuer, immediate cancellation or zero-latency revocation
is claimed. Future real collection needs:

- A reviewed maximum execution/lease duration and explicit revocation propagation SLO;
- Bounded pages/batches/retries, each requiring still-current authorization;
- Cancellation/adverse-event signaling and revalidation during long operations;
- Revalidation before persistence/publication, with retention/discard rules for data
  received after rights changed and no automatic downstream use;
- Trusted worker ownership/idempotence, cancellation acknowledgement and fail-closed
  behavior on partitions/time/store failures.

No operational worker, scheduler, retry job, collector factory or execution lease
was connected in this step. Existing operational pre-fetch guards still always deny.

## 9. Mock contract coverage and verification

New test coverage includes valid synthetic authority + harmless mock execution;
unknown/untrusted/suspended/revoked authority; wrong source/purpose/operation/scope;
missing delegation; anchor rotation refusal/rollback; expired evidence and stale
verification/revocation/authority; uncertainty/unavailable/local/disagreeing clocks;
wall/monotonic rollback and forward jumps; storage/anchor unavailability, corruption,
rollback and restart; concurrent verification/high-water updates; provider failure
and recovery; pending expiry/revocation; minimum refreshed deadlines; late clock
rollback and delayed checkpoint expiry; invalid/reused/restarted leases; changed final checkpoint; no arbitrary
collector; no operational mock-provider selection; and synthetic-to-real refusal.

Positive mock execution and denial checks run with file reads, SQLite, Requests,
DNS and socket connections made to raise or spied with zero calls. No browser,
real evidence, project dataset, production database, network service, serialized
model or real source was accessed. Full regression tests retain the prior narrow
approval to read checked-in reference files; new code/tests read none.

Commands executed from repository root:

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_authority_specification
backend/venv/bin/python -B /tmp/rentwise_operational_tests.py backend.tests.test_authority_specification backend.tests.test_authorization_evidence backend.tests.test_operational_authorization backend.tests.test_acquisition_authorization backend.tests.test_wse_ingestion
backend/venv/bin/python -B -m unittest backend.tests.test_governance_migrations backend.tests.test_source_permissions backend.tests.test_observation_verification backend.tests.test_feature_authorization backend.tests.test_readiness_manifest backend.tests.test_permission_enforcement
backend/venv/bin/python -B /tmp/rentwise_operational_tests.py
git diff --check
```

The temporary runner is the explicit inventory harness documented in the legacy
readiness review. It redirects both ingestion-test/repository protected DB_PATH
references to the same temporary synthetic SQLite fixture. Thus byte/protection
checks execute without opening project databases. Existing research API tests and
synthetic model tests remain in the full suite; no real model was trained.

| Final run | Passed | Assertion failures | Errors | Skips |
|---|---:|---:|---:|---:|
| New authority/time/checkpoint/mock pre-fetch contracts | 40 | 0 | 0 | 0 |
| New + existing evidence/operational/acquisition/ingestion | 156 | 0 | 0 | 0 |
| Existing focused governance | 115 | 0 | 0 | 0 |
| Complete backend inventory, 33 modules | **715** | **0** | **0** | **0** |

The final complete run took 89.614 seconds, preserving all 675 prior tests and
adding 40. It was rerun after the final delayed-checkpoint/deadline regression.
Focused runs overlap the full inventory. All 61 relevant research API/coordinate
tests passed within the complete run; no separate live HTTP check was made.
`git diff --check` passed. No tests were skipped.

Frontend build/lint/tests and live verification were not rerun: no frontend or API
contract changed. No real acquisition or deployment occurred.

## 10. Files and operational dependencies

Created only:

- `backend/app/governance/authority_contracts.py`
- `backend/app/governance/authority_mocks.py`
- `backend/tests/test_authority_specification.py`
- This document, `docs/operational_authority_freshness_specification.md`

Existing interfaces/modules were reused without modifying them. No dependency,
migration, credential store, production service or permissive feature flag was added.
Pre-existing workspace changes were preserved.

Operational dependencies still missing: independently approved issuer/delegation and
source rights; secure trust-anchor onboarding/rotation; authenticated real evidence
and current revocation; trustworthy time; independent durable rollback protection
and crash recovery; multi-worker lease/cancellation semantics; retention/audit policy;
provider conformance/security review and explicit deployment approval.

## 11. Unresolved security questions

Before an operational adapter can be implemented, decide and approve:

1. Who can authenticate WSE ownership/delegation and interpret allowed uses? Which
   exact evidence format/algorithm and source authority will be accepted?
2. How are keys provisioned, rotated/revoked, independently reviewed and recovered
   without trusting candidate-controlled files or a mutable local registry?
3. What are revocation freshness/propagation guarantees during issuer outage or
   network partition? How are negative events ingested independently of grant age?
4. Which time sources/uncertainties/boot identities are trusted? What are acceptable
   skew, source disagreement and jump policies? The test defaults are not approval.
5. Where is the independently protected rollback anchor, and how are partial commits,
   cross-host races, restored backups and administrator compromise handled?
6. Which issuer changes invalidate pending work, models, cohorts and published
   derivatives? How are active collectors cancelled and acquired bytes retained/discarded?
7. What minimal audit/tombstone retention meets legal duties without restoring old
   privileges after compaction or deletion?

## 12. Readiness checklist and recommended next step

| Gate | Current status |
|---|---|
| Reused typed contracts and deterministic mock tests | Implemented in this step |
| Existing evidence/governance/ingestion/research regressions | Verification recorded above/below |
| Real issuer/ownership/delegation authenticated | **BLOCKED** |
| Real key/evidence verification and current revocation | **BLOCKED** |
| Externally trusted time with approved uncertainty policy | **BLOCKED** |
| Independently anchored durable checkpoint/crash recovery | **BLOCKED**; mock only |
| Distributed TOCTOU/lease/cancellation policy | **BLOCKED**; specification only |
| Operational provider and acquisition | **DENY**, unchanged |
| Real-data ML/geographic valuation/deployment | **Not authorized** |

Smallest safe next step: review and select a concrete operational trust/evidence,
time and checkpoint threat model, including ownership of each independent trust
domain and crash/revocation SLOs. Then add adapter conformance/fault-injection tests
using mocks, with explicit acceptance criteria. Do not choose a live provider or
wire these mocks into operational resolution. Actual integration needs separate
approval and evidence; passing synthetic tests cannot supply either.
