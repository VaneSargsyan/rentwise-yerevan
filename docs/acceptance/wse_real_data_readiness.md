# Step 13 — WSE.AM source assessment and authorized import preparation

**Step 15 evidence addendum:** the owner now reports affirmative general educational
permission in response to a detailed request. See [the correspondence review](wse_permission_evidence_review.md)
for exact supplied wording and unresolved scope. The historical assessment below is
not a claim that no reply exists today. Automated acquisition remains DENY; no real
dataset import or operational permission registration has occurred.

Assessment completed November 21, 2026 (Asia/Yerevan); hard project-completion target December 1. Earlier planning began November 20. Fixture observation/evaluation dates are explicitly invented test metadata, not this assessment time.
**Assessment/preparation only. No real collection or import was performed.**
Operational acquisition remains **DENY**. WSE is a prospective primary source, not
an established authorized dataset. Public visibility, educational intent, a local
reference, old correspondence or a passing parser test is not permission.

## 1. Evidence examined and current authorization status

Inspected actual WSE client/pipeline/normalizer/CLI, fixture tests, source identity,
FX parser, listing/ingestion/observation repositories, exact authorization/extraction,
cleaning, synthetic statistics/ML schemas and inventory/retirement policy. Reviewed
`docs/source_permissions.md`, `docs/wse_ingestion.md`,
`docs/phase5_permission_enforcement.md`, governance source contracts and the Step 12
traceability/gap/deadline documents. No project database, private evidence bundle,
correspondence contents, credentials, real listing dump or model artifact was opened.

| Question | Assessment |
| --- | --- |
| Current operational acquisition decision | DENY, verified by existing/new negative tests |
| Authenticated WSE permission located in reviewed public policy material | Not established; reviewed docs describe schemas/restrictions, not current authenticated authority |
| Actual permission rows / migration state / stored real listing counts | NOT INSPECTED / NOT VERIFIED; no project DB access |
| Current WSE terms, robots, API license/contact channel, access restrictions | **UNVERIFIED**; no external requests, including robots/terms pages |
| Current live response shape, coverage, pagination, long-term semantics | **UNVERIFIED**; only local fixture assumptions tested |
| Right to train, display, redistribute or collect repeatedly | Not established; no use inferred from collection/storage permission |
| Can WSE be used now for real import? | **No enabled authorized path.** Written scope and trusted operational integration must first be established |

Historical Phase 1 notes mention sample response counts and educational correspondence.
They are not current source verification or an authenticated permission decision.
The older local source-policy use vocabulary/restrictions are **policy code**, not a
WSE license. No real grant/evidence was created, registered, edited or inferred.

## 2. Actual parser audit

| Area | Existing implementation | Findings / limitation |
| --- | --- | --- |
| Entry points | `wse_client.parse_property_response`, `read_fixture`, `wse_pipeline.process_properties`, `validation.normalize_record`; `scripts/ingest_wse.py` | JSON adapter, not HTML scraping; no CSS/XPath selector exists |
| Expected transport | Code constant `https://wse.am/api/properties`; top-level array of objects | This is an unverified expected interface, not proof of a supported public API or permission |
| Scope | Exact `transaction_type=rent`, `property_type=apartment`, `city=Ереван`, `status=active` | Does not independently establish **long-term** or **monthly** rental period; alternate city/status spellings are not guessed |
| Fields | Integer positive ID; district; price/currency; area; rooms/floor/total floors; latitude/longitude | Source field names/types/current units need confirmation; `price_usd` is ignored, not treated as a conversion oracle |
| Identity | Source-qualified `wse:<integer ID>`; canonical district aliases | Stable source ad ID is not physical-property identity; nonnumeric future IDs need a reviewed contract change |
| URLs / condition | URL stays null; raw condition/description not mapped | Listing URL pattern and controlled condition semantics unverified; no fabricated slug URL or free-text extraction |
| Pagination | No page/cursor traversal or completion proof | One array is not proof of full inventory; legacy report explicitly has completeness false |
| Error handling | Sanitized `SourceError`; row rejection/quarantine codes | Per-row scope exclusions originally only summarized; new preview gives every input row a receipt |
| HTTP/rate limits | Live functions deny before session/client use; `retry_configuration` describes 2 retries, Retry-After, transient statuses, timeout 10/45 seconds | Metadata only; **no operational retry/session/rate-limit execution exists now**; source-approved limits still required |
| Duplicate IDs | Every repeated occurrence quarantined; no winner chosen | Conflicting duplicates also quarantined; ordering must not pick a preferred price |
| Possible duplicate property | Existing structural + rounded-coordinate heuristic | Review hint only: distinct units can share those characteristics; not verified physical deduplication |
| FX | Explicit AMD/USD, Decimal conversion with CBA rate/unit/date/source; up to 7 days before observation | No unknown-currency AMD default, future rate or guessed fallback; CBA itself is deny-only; local XML is not authenticated evidence |
| Dates | Timezone required; future capture refused; stale replay cannot overwrite newer listing | Legacy listing `collected_at` follows observed time; import start/completion are separate; future acquisition needs distinct evidenced collection/observation instants |
| Persistence | `commit_ingestion` writes accepted listings + provenance and rejected/quarantined review items in one SQLite transaction; creates a fresh run UUID | Does not perform permission/verification/build authorization; repeated batch imports are not idempotent; no safe real-import ledger exists |
| Path/side effects | Commit blocks production path/same-file aliases and requires existing initialized target; may migrate ingestion schema | Does not itself establish purpose permission or all later protected-stage/replay guards. Do not call it as an authorized importer |
| Cleaning/analytics | Governance extraction rechecks exact membership, hash/permission/verification before Pandas; Phase 4 analytics/ML require synthetic input | Real import does not automatically make rows eligible or enable real ML/serving; a separately approved real analytical adapter is still needed |
| Retirement | Existing persistent inventory is synthetic-only; Phase 1 does not retire missing rows | Do not feed real ads into synthetic stores or treat one failed/partial source run as removal |

### Narrow parser correction

`wse_client.py` no longer labels its fixture shape a confirmed live contract.
JSON MIME validation now checks the exact media type (parameters allowed), rejecting
misleading HTML/JSONP strings. The shared decoder rejects duplicate object members
at any nesting level and nonstandard NaN/Infinity literals instead of accepting
ambiguous IDs/values. Errors remain sanitized; valid approved fixtures still parse.
No acquisition function, provider, permission or network capability was changed.

### Unsafe-to-promote legacy seams

The legacy `--fixture` branch reads the supplied local file **without an operational
storage permission check**; offline file access is not proof of rights. Its `--commit`
and direct `commit_ingestion` are technical seams used with synthetic temporary DBs,
not a production authorization boundary. Do not point them at real exports or original
staging/replay/project DBs. Do not use `upsert_listing` defaults as an import adapter.
This milestone does not activate or claim to repair the complete legacy real-import
chain. It supplies a nonexecuting pre-read gate and a reviewed future design instead.

## 3. Separate permissions required

| Use | Evidence/decision needed | Current implementation consequence |
| --- | --- | --- |
| Automated collection / method | Authorized WSE representative, endpoint/export method, field/scope limits, access restrictions, attribution and rate terms | Collection guard DENY before network construction |
| Local storage | Explicit permitted dataset/fields, secure storage, noncommercial purpose and access roles | No real file reading/import enabled |
| Retention | Duration, update/delete/withdrawal obligations, backup and derived-data handling | Existing append-only metadata is not permission to retain source content forever |
| Cleaning/transformation/analysis | Permission for normalization, deduplication, aggregates and research use | Collection permission does not imply analysis rights |
| ML training | Express authorization for training, derived model retention and revocation consequences | No real-data training; synthetic models remain separate |
| Model inference | Permitted users/purpose and model/output use, distinct from training | No implicit right to publicly serve predictions |
| Source-derived display | Explicit classroom/public scope and fields, canonical links/attribution, visibility/privacy limits | Current policy permits no raw-listing public publication |
| Redistribution | Dataset/raw/derived sharing scope and license obligations | Currently excluded/unsupported; never infer permission |
| Repeated/scheduled collection | Frequency, coverage/rate limits, duration and revocation mechanism | No scheduler or recurring real collection may be enabled |

Existing `permission_policy.py` covers a restricted educational subset and excludes
redistribution/commercial/raw publication; `acquisition_contracts.py` has additional
prospective purpose names but **no trusted operational positive provider**. These
vocabularies must not be broadened just to fit a reply. Any unsupported use needs an
explicit reviewed policy/schema/authority integration, not an environment flag.
CBA/other ancillary sources need their own applicable authorization/evidence. Permission
says nothing about ownership, authenticity, actual availability or coordinate accuracy.

Draft, **not sent**: [wse_permission_request.md](wse_permission_request.md). No contact
address, current terms URL or named representative was invented. The owner must choose
a verified channel and supply their own contact details when sending.

## 4. Versioned normalized schema and mapping

`wse-normalized-proposal-1.0.0` in
`backend/app/ingestion/wse_import_readiness.py` is a **synthetic conformance instance
of a proposal**, not an enabled real-data model/importer. All records say
`source_provenance.input_kind=synthetic_fixture`; authorization reference is forced
null. An operational variant is intentionally unavailable: it must carry server-
resolved actual evidence/decision lineage before any real dataset reader runs.

| Proposed field | Mapping / requirement / missingness | Verification meaning |
| --- | --- | --- |
| source / source_listing_id | `wse` + canonical positive integer text from raw `id`, required for normalized candidate | Claimed source ad identity, not verified property/advertiser identity |
| source_url | null in proposal; no trusted URL pattern/privacy contract | No URL synthesized or scraped |
| collected_at / observed_at | Required timezone-aware evidence metadata; observed ≤ collected ≤ evaluation | Fixture times are invented simulation values, not real acquisition dates |
| district | Russian/canonical aliases → one of 12 Armenian values; unknown → null + quarantine | Label consistency, not verified spatial district assignment |
| original_price / original_currency | Positive **exact decimal text** + explicit AMD/USD; unknown currency remains null | No silent AMD assumption or reconstruction from a rounded float |
| monthly_rent_amd | Existing normalized amount; null if unknown currency/missing FX | Derived once; AMD must equal original amount; USD must match exact rate/unit conversion to cents |
| area_sqm | Positive finite number, required analytical core; missing/invalid → rejected receipt | 15–350m² plausibility band is a review policy, not market truth |
| rooms / floor / total_floors | Nullable representation; floor 0 valid; invalid count/range/floor relation flagged | Missing is never filled with zero; legacy verification still requires complete numeric fields |
| condition | null until a controlled, privacy-safe vocabulary is verified | No free descriptions/contacts inferred |
| listing_status / rental_term / rent_period | Source active claim; **explicit long_term/monthly evidence required** for proposed normalized candidate | Active is not verified availability; no long-term/monthly default |
| latitude / longitude | Nullable latitude/longitude range checks only; source CRS/datum unverified; missing preserved; no geocoding/default district center | Always unverified/missing in this assessment; no geographic valuation eligibility |
| fx_rate / fx_unit / fx_date / fx_source | Exact decimal text, valid covered date, known CBA source identifier, complete USD evidence | URI is not proof it was fetched/authenticated; fixtures use invented rate 400 only |
| source_provenance | Schema/batch/row identity, explicit synthetic label, coordinate and ownership/availability status | Ownership/availability flags false; no real permission claimed |
| authorization_reference | Null in fixture contract; **future operational reference must be authenticated/resolved server-side** | Caller-provided opaque metadata cannot confer authorization |

The proposal safely represents missing optional values but does not relax existing
technical verification or analytical eligibility. Old complete-number rules may reject
an incomplete row even when the proposal can represent it. There is no backfilling
with invented attributes. Source URL/condition remain deliberately null, not silently
claimed extracted. Precision beyond safely representable normalized arithmetic is
refused rather than silently changed; original decimal text is preserved where mapped.

## 5. Quality, quarantine and deterministic previews

The preview reuses `process_properties`/`normalize_record`, including duplicate and
plausibility rules; it does not create a competing importer. Every row receives a
source-row index, outcome and explicit reasons, including scope exclusions. Invalid
numbers/missing required fields can yield rejected receipts; unsupported scope,
unknown currency/FX, missing term/period, duplicate IDs, possible property duplicates,
unverified optional text and coordinates remain review/quarantine reasons. None becomes
fraud, a fair-price assessment or an accepted authorized observation.

Unknown/private source columns are removed without retaining **or hashing their
values**. Raw rows/descriptions/contact values are not returned. Mutable inputs are
not modified. Report hashes bind only safe mapped content and diagnostics. Same
fixture → same report/hash. This is deterministic **preview**, not implemented import
idempotency. No import state, transaction, rollback or ledger is exercised by preview.

Safe command, only built-in invented scenarios (no file/URL/DB parameter):

```sh
backend/venv/bin/python -B scripts/preview_wse_readiness.py --scenario all
backend/venv/bin/python -B -m unittest backend.tests.test_wse_import_readiness
```

Actual scenario outcomes (no accepted/imported records):

| Scenario | Quarantined | Rejected | Excluded |
| --- | ---: | ---: | ---: |
| valid-amd | 1 | 0 | 0 |
| usd-conversion | 1 | 0 | 0 |
| missing-data | 1 | 2 | 0 |
| duplicates | 4 | 0 | 0 |
| scope-privacy | 3 | 0 | 1 |

Even structurally well-mapped coordinates are unverified, so all current positive
mapping examples remain quarantined. Global flags keep completeness, live parser
verification, operational authorization, real eligibility and import execution false.
The USD example is **500 fictitious USD × 400 invented AMD/USD = 200000 AMD**, with
an explicitly synthetic rate-evidence label; it is not a historical CBA quotation.

## 6. Future authorized import architecture — DESIGN ONLY

`assess_import_intent(request, loader)` currently checks only intent metadata, evaluates
existing operational storage/transformation purposes and **always denies before the
loader is called**. No positive provider argument, evidence resolver, DB writer,
callback execution or operational import branch exists. Missing/ref-like/unsupported
permissions do not authorize a real read. A collector's authorization alone would be
insufficient for an already-produced export: reading/storing/processing also needs rights.

Once separately authorized and reviewed, the future design must:

1. Resolve current authenticated source/use-specific authority and exact requested
   batch scope **before** opening any real file/network body. Never accept caller
   self-attestation, a synthetic grant, arbitrary provider import or a permission flag.
2. Validate collection/storage/retention/transformation separately; recheck ML, display,
   inference, redistribution and recurring use only when those uses are requested.
   Apply expiry, withdrawal, supersession/ambiguity and current revocation evidence.
3. Bind immutable batch ID, capture/collection/evaluation times, source/schema version,
   safe payload hash, provenance, rights decision IDs and completeness evidence. A
   source-approved export must exclude personal fields upfront; do not log raw bodies.
4. Run the same versioned quality mapping in report-only mode; publish per-row reason
   counts, duplicates/conflicts/quarantine and safe nulls. Verify actual source field
   semantics/URLs/terms/currency units and independently assess coordinate provenance.
5. After explicit write approval, use fresh isolated staging, protected-path/schema
   checks and one `BEGIN IMMEDIATE` for batch receipt, run, canonical rows, provenance
   and quarantine metadata. No production/original staging/replay/synthetic-demo target.
6. Enforce `(source,batch_id)` uniqueness and content/decision hash identity. Exact retry
   returns its receipt without new events; same ID changed payload conflicts. Serialize
   concurrent writes, reject stale observations, and test injected rollback, FK/schema
   integrity, crash/retry and append-only history using temporary DBs before real use.
7. Explicitly capture immutable run-linked observations, separate technical verification,
   purpose-specific exact feature authorization and freshness/revocation invalidation.
   A completed ingestion run does not automatically verify/authorize listings.
8. Do not send real rows to synthetic inventory/review/model stores or force them through
   Phase 4's synthetic-only selectors. A separately approved real analytical adapter,
   validated cohort/grouping/geography/model and serving policy would still be required.
9. Record attempted/failed import metadata without raw content; define retention and
   rights-withdrawal handling for source records, quarantine, backups, derived cohorts
   and models. Append-only audit metadata must not become unlawful permanent raw retention.
10. Treat absence from one snapshot or any failed/partial capture as insufficient removal
    evidence. No live schedule/cleanup may start without separately approved coverage policy.

**Not implemented here:** real transactional import, operational receipt/idempotency,
real rollback/reconciliation, positive authorization integration, real data/model refresh,
retention deletion/unlearning or scheduled execution. Existing temporary Phase 1 transaction
regressions remain intact, but do not prove this proposed future boundary is enabled.

## 7. Alternative-source strategy (offline, conditional)

No dataset was searched, downloaded, purchased or imported. The classes below are
fallback **procurement/review options**, not claims of available licensed Yerevan data.
All current availability/coverage/age/fields/license rights are UNVERIFIED until the
owner supplies a specific candidate's terms and data dictionary.

| Candidate class | Availability / Yerevan coverage / age / fields | License, storage, training, redistribution | Suitability and next evidence |
| --- | --- | --- | --- |
| Commercially licensed rental dataset/export | UNVERIFIED; require active long-term Yerevan apartments, dates, stable IDs, currency and property fields | Contract must expressly cover local storage, retention, analysis, ML/inference; resale/redistribution may be excluded | Potentially suitable only after sample/schema/rights review; no purchase/download authorized |
| Permissioned university/research dataset | UNVERIFIED; check actual rental rather than sales scope and representativeness | Research agreement may restrict users, dates, publication and downstream models; do not infer training/serving rights | Useful if specifically permissioned and current enough; obtain institutional data-use terms |
| Open-data rental source, **if one exists** with compatible license | Existence and local coverage not established; municipal sale/cadaster data would not automatically be comparable rents | Verify exact license version, database/third-party rights, attribution, share-alike and privacy; “public” is not “open licensed” | Evaluate candidate provenance/age/fields before any download; no claim that such a Yerevan dataset exists |
| Owner-provided listing export with documented rights | UNVERIFIED; need lawful source/owner authority, dates, field dictionary and non-personal scope | Possession of a CSV or ownership of one apartment does not license others' listings, photos, contacts, training or redistribution | Possible small pilot after written rights and bias/coverage review; separate namespace/source contract required |

Do not rename another source WSE, or mark real rows synthetic to satisfy current ML
contracts. If no rights-compatible source is available before December 1, retain the
synthetic demonstration and disclose the blocked real-data requirement/instructor scope.

## 8. Verification and remaining gates

New targeted tests cover strict local JSON/MIME/duplicate members/nonfinite values,
approved local fixture compatibility, schema mapping, exact monetary provenance,
FX dates/conversion, missing/invalid attributes, duplicates, explicit scope, privacy,
determinism, unsupported/missing permission metadata, pre-read denial, CLI allowlisting
and forbidden network/SQLite/model/file I/O. They never contact an external source.

Final executed verification:

| Command (repository root unless noted) | Result |
| --- | --- |
| `backend/venv/bin/python -B -m unittest backend.tests.test_wse_import_readiness` | **23/23 passed**, exit 0 |
| `backend/venv/bin/python -B scripts/preview_wse_readiness.py --scenario all` | **5 deterministic scenarios**, exit 0; no import |
| `backend/venv/bin/python -B scripts/run_offline_tests.py --suite all` | **893/893 passed**, zero failures/errors/skips; exit 0 |
| `npm test` in `frontend/` | **248/248 passed**, zero failed/skipped/cancelled; exit 0 |
| `backend/venv/bin/python -B -m unittest backend.tests.test_operational_authorization backend.tests.test_acquisition_authorization backend.tests.test_permission_enforcement` | **86/86 passed**, exit 0 |
| `npm run build -- --outDir /tmp/rentwise-step13-build` in `frontend/` | passed, exit 0 |
| `npm run lint` in `frontend/` | exit 0; **10 pre-existing warnings**, no new warnings/errors |

Unique backend/frontend total: **1,141**. Targeted/security counts overlap full suites;
no claim of 86 additional new tests. All 23 new tests and the unchanged existing WSE
regressions run offline. No test failure was hidden or assertion weakened. Shared-state
mutation/concurrency implementation was not added; existing concurrency cases remain
inside the complete suite. Logs and previews: `step13_evidence/`.

The complete safe runner redirects the protected ingestion regression path to a
synthetic temporary stand-in rather than reading the project DB; other stateful
regressions use temporary fixtures. Existing approved geographic-reference regression
reads and existing ephemeral synthetic ML fits remain unchanged. No new real-data
training, external source access or model artifact read occurred.

Created source/test/CLI files: `backend/app/ingestion/wse_import_readiness.py`,
`scripts/preview_wse_readiness.py`, `backend/tests/test_wse_import_readiness.py`.
Created documents: this report and `wse_permission_request.md`, plus normalized evidence.
Modified only `backend/app/ingestion/wse_client.py` for the narrow strict-decoding fix
and unverified-contract comment. No frontend, authorization, storage schema, runtime
DB, source artifact, model, scheduler, dependency or deployment configuration changed.
The roadmap was deliberately left unchanged because no requirement status was justified
for promotion. Pre-existing unrelated working-tree edits were preserved; no commit
or staging operation was performed.

No real-data import success, WSE legal permission, current upstream schema accuracy,
coordinate verification or market accuracy is claimed. All 37 assignment statuses
remain unchanged: R01/R03/R14/R27 still partial, R02/R20/R24/R26 still blocked. Preparation
and a deny-only contract are not evidence that those operational gaps are closed.

## 9. Exact actions before any authorized real import

- Owner obtains a purpose-specific written decision through a verified WSE channel,
  using the unsent draft and supplying their own identity/contact details.
- Review representative capacity, approved fields/scope/method/rate/frequency/retention,
  permitted derived uses, attribution, expiry and withdrawal instructions. Resolve
  unsupported rights explicitly; keep prohibited/ambiguous uses denied.
- Separately approve trusted authority integration and the real import design above,
  implement/test positive gating without weakening current guards, and approve the
  exact source/export and fresh isolated destination. None is activated by a reply alone.
- Only then, under explicit execution approval, validate the authorized limited batch
  in dry-run, review quarantine/quality and run a separately authorized transaction.
  Verify observations/eligibility before analysis; approve real ML/serving independently.

Exactly one recommended next step: **the project owner sends the reviewed permission
request through a verified channel and obtains an explicit written scope decision**.
The agent has not sent it. No live acquisition, real import, scheduling or deployment
was started; stop after Step 13.
