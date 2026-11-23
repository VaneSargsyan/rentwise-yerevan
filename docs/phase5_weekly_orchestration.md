# Phase 5 Step 7 — offline weekly lifecycle (1.0.0)

This is an explicit, single-process, synthetic simulation. It is not a scheduler,
source-permission registration, real collection adapter, operational queue, or
market analysis. Every top-level simulation report retains
`operational_authorization=false`, `real_data_eligible=false`, and
`coordinate_valuation_enabled=false`. No databases, reference files, network,
serialized models, production APIs, or persistent logs are used by this code.

## Contracts and scheduling

`weekly_contracts.py` defines strict, versioned job, source snapshot, inventory,
review, commit, and attempt records. A job binds source identity, run, exact
registered cohort/membership SHA-256, candidate payload and full snapshot hashes
(including removal/coverage evidence), authority dependency hash, preparation,
statistics, outlier, retirement and review policies. Execution outcomes and reason
codes are in the returned run envelope and immutable attempt journal. Invented
IDs must use the `synthetic-` prefix; unknown input fields are rejected.

`next_weekly_run` calculates Tuesday 10:00 **Asia/Yerevan** slots in the preview.
The weekday and time are configurable. UTC timestamps are explicit; no system
clock or host timezone is consulted. The standard-library ZoneInfo database
provides historical/future civil-time rules. Ambiguous or nonexistent local times
are rejected rather than shifted. Reproducibility across timezone rule updates
requires pinning the runtime timezone database. There are no threads, cron jobs,
APScheduler registrations, timers, or persistent workers. A proposed slot grants
no access. Execution is an explicit `WeeklyEngine.run` call.

## Permission and exact membership

Collection, analytical storage and statistical analysis each pass through the
existing Step 5 `EnforcementBoundary`. Its existing collection purpose is
`public_api_collection`; storage is `local_analytical_storage`; analysis is
`statistical_analysis`. No new permission interpretation is introduced. Collection
receives no observation payload through the gate. Storage and analysis bind the
full, exact registered cohort. The fixture grants only these three purposes,
never training or public serving. Step 6 `DatasetPreparer` makes quality and
physical-grouping decisions; nothing substitutes legacy permission strings.

This is a retrospective simulation: synthetic completed runs, verification
assertions and authorizations are registered **in fixture memory before replay**.
Existing enforcement requires completed run evidence even for collection. This
step does not solve prospective live-run permission acquisition or create real
observation verification. A completely empty or entirely excluded cohort cannot
produce a successful retirement/analytics transaction: existing eligibility is
not relaxed and no dummy observation is inserted. Empty districts and small
eligible samples are supported.

Each execution requires an explicitly supplied trusted synthetic authority
provider. It must return current source-wide append-only evidence at the supplied
evaluation time, not a cached historical grant. The simulation provider exposes
explicit adverse-event appends. Independent weekly manifests have separate root
IDs to avoid mutating immutable completed-run evidence at the same revision.
Remembered adverse events must appear in subsequent snapshots across those roots;
a rollback that drops them is blocked. Ordinary Step 5 revision, purpose,
expiry, verification, revocation and exact membership checks remain authoritative.
A missing provider fails closed. Neither a synthetic marker nor Python callback
is a sandbox or a real identity/authority proof.

Before commit, **all three gate receipts** and the opaque preparation lease are
revalidated against fresh provider evidence. Changed dependencies block the whole
publication. Cached replay performs the same checks, including time and prepared
membership, before returning prior analytics. A denied receipt remains invalid.
There is no unguarded analytics getter. Past Python return values cannot be
retracted; the implementation offers point-in-time eligibility, not digital
rights management. A future real provider needs authenticated current revocation
state and a trusted evaluation clock.

## Inventory and retirement

Inventory is keyed by source/listing, not assumed unique physical apartment.
All authorized source-present observations contribute presence, even when quality
excludes them from statistics. Invalid or identity-conflicting presence is
`review_required`, never silently interpreted as absence. Known absence becomes
`missing_pending_retirement`; explicit source-confirmed removal can immediately
soft-retire an absent listing. Presence/removal conflicts require review.

Default retirement requires **two distinct increasing successful, complete,
authorized weekly coverage slots** with matching coverage ID and version. The
threshold is configurable from 2 to 12 and bound to the job. Failed/incomplete
captures neither increment nor reset the count; retrying a slot cannot count it
again. Different run IDs cannot reuse a committed slot. Coverage changes leave
prior inventory untouched and create review conflicts. Successful reappearance
resets the absence slots. This count is a demonstration policy, not evidence of
real unavailability; two slots need not be consecutive calendar weeks. A live
policy requires validated completeness/freshness and source-specific semantics.

Rows are never physically deleted. Entries retain latest identity/hash metadata;
append-only transitions retain prior states, source/run/time, evidence, reason,
count and policy version. Immutable prepared publications and commit hashes retain
observation lineage. Withdrawal/revocation is distinct from missing inventory:
a failed run changes no inventory, while an explicit separate
`invalidate_authorization` control transaction appends review invalidations and
marks affected non-inactive source inventory `review_required` without increasing
absence counts. Revocation conservatively blocks the entire dependent cohort.
The control action never grants permissions or returns old analytics.

## Existing analytics and privacy

Only Step 6 included, deduplicated rows enter existing Phase 4 Pandas statistics,
leave-one-out MAD outliers and explainable risk indicators. There is no second
currency conversion. Original amount/currency, rate, unit, date and source remain
in preparation and row-level analytical provenance. Floor zero remains distinct
from null. Registered source listing IDs are not proof of unique physical
apartments: explicit invented identity links choose one representative; possible
links are withheld. Repeated same-run source listing identities are rejected by
existing run integrity, not arbitrarily selected. Subsequent weekly observations
are analyzed only in their exact selected run.

Statistics reuse district medians and mean rents, sample standard deviation
(`ddof=1`), all twelve districts, and city-median-relative price indexes. Default
index reporting minimum is 3. Outliers reuse district-scoped leave-one-out
`(price_per_sqm - peer_median)/(1.4826 * peer_MAD)`, default 5 peers and threshold
3.5; zero MAD and small samples remain insufficient with no citywide fallback.
No new valuation, fraud score or ML model is introduced.

No contact data, addresses, raw descriptions or photos are accepted by the source
contract. The queue retains opaque identities, codes, aggregate peer evidence,
versions, configuration fingerprints and hashes only. Risk evaluation uses explicit null apartment coordinates
in this scope; no geographic reference dataset is loaded and no distances or
approximate centers are introduced. Missing/unverified geographic evidence stays
informational, not proof of fraud. Real coordinates remain outside this step.

## Review lifecycle

Stable case IDs bind source, listing set, category and rule; item IDs additionally
bind exact observations and evidence/dependency revision. Categories cover prices,
possible duplicates, conflicting identity, metadata, geography and inventory.
Priorities are workflow hints: `high` for inventory evidence conflicts, `normal`
for statistical/quality/identity review, `info` for evidence gaps. They are not
calibrated harm rankings or fraud probabilities. Every item records rule,
preparation and outlier versions plus the authority dependency hash.

Items begin open. Audit output includes an explicit derived `current_status`; the
immutable item status records its initial open state. Backdated supersession is
refused. Versioned immutable decisions append acknowledgement,
resolution, supersession, reopening on new evidence, or invalidation. Historical
items and resolved decisions remain present. New evidence creates a new item and
links to the superseded item; it does not edit old evidence. Duplicate observation,
rule and evidence revisions produce no new entry. Manual acknowledgement/resolution
cannot alter inventory, cohorts, grants or eligibility. No reviewer verdict is a
fraud accusation or proof that an apartment is authentic/available.

## Atomicity and failure recovery

The engine stages capture, storage gate, analysis gate, preparation, inventory,
analytics and reviews in local memory. Nothing is published until fresh final
checks, state-version comparison and construction/serialization all succeed.
Then a single state reference swap publishes inventory, transition history,
reviews and commit metadata together with its privately cached immutable report.
This coordinator is explicitly single-threaded; it provides an optimistic check
against reentrant state changes, not a concurrent persistent transaction system.

Failures return no preparation/cohort/analytics publication. In-memory attempts
still record sanitized reason codes and before/after state hashes; intent hashes
reserve run IDs even for failed attempts. Retry of the same plan/run is allowed;
conflicting run reuse is denied. Execution/preparation evaluation times may
advance on retry; original capture inputs, coverage, policies and dependencies
remain bound. Successful replay rechecks current authority, returns the original
publication plus explicit revalidation time, and adds only an attempt audit—no
inventory transitions, statistics population changes or duplicate reviews.

For future SQLite/PostgreSQL persistence, use a transaction containing immutable
run/observation evidence, unique run+plan and source+coverage-slot constraints,
optimistic state version, soft inventory transitions, prepared publication and
review decisions. Lock or validate a current authoritative dependency revision at
commit and roll back all business writes on mismatch. A separately controlled
attempt/outbox audit would need explicit retention and permission policy. None of
those database changes or live workers is implemented here.

## Offline demonstration and tests

```
backend/venv/bin/python -B scripts/preview_weekly_update.py
```

`--json` gives deterministic full synthetic reports. Fixed invented November 2026
captures show first run, replay, next-week failed commit/retry, another complete
absence and authorization withdrawal. Week 1: 8 active and 8 included. Week 2:
9 active, 1 pending retirement, 1 inactive, 4 review-required; 8 included after
quality/deduplication. Week 3: 9 active, 2 inactive, 4 review-required. Review
history grows 10 → 23 → 36 items; after explicit withdrawal control, 21 historical
items are superseded and 15 current items invalidated. These are not market data.

Focused tests:
`backend/venv/bin/python -B -m unittest backend.tests.test_weekly_orchestration -q`

Combined regression verification uses the established 480-test module set plus
this module (44 focused tests, 524 combined). The legacy ingestion test that hashes its production path is rebound
to a temporary synthetic SQLite stand-in, including the repository path guard, so
no actual project database is touched. All other regression database fixtures are
temporary. Only existing regression tests may read checked-in reference data.
New implementation/preview tests prohibit file, database, network and worker I/O.

Live scheduling remains blocked by real source permissions for every operation,
prospective run authorizations, independently verified observation/physical
identity/completeness evidence, real retention/revocation policy and durable
transaction design. Coordinate valuation additionally requires approved boundaries,
verified reference coordinates and real-world model validation. No Step 8 work,
API integration, frontend, scheduler activation or real authorization is included.
