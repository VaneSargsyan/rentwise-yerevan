# Step 16 — first authorized WSE aggregate CSV read: awaiting exact file approval

Assessment date: **2026-11-21**, Asia/Yerevan. Deadline: December 1, 2026.
**Resolver implemented; actual real-data read NOT EXECUTED.** No actual CSV headers,
district values, prices, source schema or publication date were verified in this step.
No download, ingestion, database write, ML training, schedule or deployment occurred.

## Evidence and scope reviewed

- [Owner-provided correspondence review](wse_permission_evidence_review.md): the
  owner reports an affirmative reply to a request covering collection, SQLite
  storage, analysis/ML and attributed educational presentation. General educational
  use is explicit; the four requested uses have meaningful contextual support.
  Exact sender/capacity/date, technical endpoint, limits, recurrence, retention,
  redistribution and public serving terms remain unverified or unresolved.
- [License evidence register](real_dataset_license_evidence.md): Step 14 observed
  CC BY 4.0 beside the published aggregate CSV link. This is scoped public aggregate
  evidence, not a license to scrape individual listings. No new external request
  was made; this is not a fresh independent revalidation of the webpage.
- [Import plan](real_data_import_plan.md), [source comparison](real_dataset_source_comparison.md),
  [Step 15 adapter](wse_aggregate_csv_adapter.md), current operational denial guards
  and December 1 plan were reviewed. Legacy importer assumptions were not promoted
  to verified upstream schema.

Exact previously identified source:

`https://wse.am/indeks-arendy-erevana/2026-11.csv`

Publisher index / license evidence:

`https://wse.am/en/indeks-arendy-erevana/2026-11`

Attribution: **WSE.AM Yerevan Rent and Sale Index, November 2026**, linked to the index,
with [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), retained notices and
an explicit change statement. The original correspondence was not opened, fabricated,
authenticated or converted into a broad operational grant.

## Exact approval status

**MISSING — no real-file-specific owner approval supplied.** The request authorizes
implementing this mechanism and conditionally inspecting an approved file; it does
not identify the exact file. Reviewed documentation/approval-related metadata names
provided no real file-specific approval. No dataset directory or CSV was opened to
discover a candidate and no global claim is made that a file cannot exist locally.

| Required real evidence | Current status |
| --- | --- |
| Exact source URL / aggregate type / attribution | Known from prior public documentation |
| Exact local absolute CSV path | Not supplied |
| SHA-256 of that acquired file | Not supplied; no dataset read to calculate it |
| Lawful acquisition receipt/reference | Not supplied |
| Publication date and supporting evidence | Not supplied; November 1 observation date is not a publication timestamp |
| Dataset version and explicit owner local-read approval | Not supplied |
| Approval time, expiry, withdrawal state, evidence reference | Not supplied; none invented |
| Actual CSV layout, delimiter and field semantics | Not inspected; Step 15 canonical layout remains proposed |

Therefore there is **no real dry-run dataset result**, no imported rows and no
requirement-status promotion. R02 remains BLOCKED; R01/R06 remain PARTIAL.

## Implemented file-specific resolver

`backend/app/ingestion/wse_file_approval.py`, version
`wse-local-file-approval-1.0.0`, provides `FileApproval`, the pure `resolve_approval`
and the read-only `inspect_approved_file`. It is separate from the deny-only network
provider; no global allow registration, environment override or synthetic provider
substitution exists.

Approval fields are mandatory except a withdrawal flag that defaults false:

- `approval_reference`, `owner_approved=true`,
  `approval_basis=explicit_owner_local_read_instruction`.
- Exact pinned CSV `source_url`, publisher `index_url`, canonical absolute
  `local_path`, exact `file_sha256`, `dataset_type=aggregate`, `dataset_version`.
- `publication_date`, `publication_date_evidence`, `acquisition_receipt_reference`.
- Exact CC BY 4.0 `license_id`, `license_url`, `license_evidence_url` and attribution.
- `purpose=aggregate_schema_validation`,
  `operation=local_csv_read_only_dry_run`, `read_only=true`.
- Actual owner `approved_at`, exclusive `valid_until`, current `withdrawn` state.

These are a schema description, **not a filled or issued approval**. An owner or
trusted local reviewer must explicitly supply real values and current evidence.
No signed permission, authenticated sender or cryptographic identity is claimed.
This is a local trusted-operator boundary, not an HTTP authorization service: arbitrary
caller JSON, a hash or a confirmation flag does not establish publisher authority.
Do not expose it to untrusted users or self-issue the owner's instruction.

The matching Step 15 metadata must declare `real_aggregate` and bind the same
source/version/hash/publication date/evidence/license/attribution, with an explicit
evaluation date. Every execution reparses both records, checks current withdrawal,
the supplied trusted evaluation time and validity, and matches the requested path
and operation before any CSV filesystem access. Evaluation time must be the actual
inspection time, never backdated to revive an expired approval. No eligibility cache
or persisted approval registry exists; callers must supply current owner instructions.

Missing, expired, future, withdrawn, mismatched or malformed approvals deny before
read. Wildcards, relative/normalized aliases, non-CSV/protected production/staging/
replay paths and all path-component symlinks are rejected. The file is opened
read-only through no-follow directory descriptors, must be regular and at most 1 MB,
and is checked for concurrent metadata change. Its bytes must match the approved
SHA-256 **before decoding or parsing**. A byte mismatch necessarily requires reading
bytes, but authorizes no parsing and produces only sanitized failure diagnostics.

## Controlled inspection behavior once actually approved

1. Reevaluate exact owner instruction and metadata; deny unauthorized operations
   such as download/import/training/weekly acquisition/public presentation.
2. Read only the identified file and validate raw-byte hash. No network or database
   calls and no automatic receipt/output writes.
3. Inspect a semicolon CSV header, the proposed adapter's documented delimiter.
   Recognized canonical or legacy aggregate column names may be reported; unknown
   column text is redacted and a header hash retained. This bounds privacy exposure.
   A comma/mixed/unknown layout fails source mapping; it is not silently reinterpreted.
4. Only an exact Step 15 canonical header enters the existing row validator. District,
   monthly-rent units, explicit AMD/USD, positive exact decimal prices and duplicates
   are checked; malformed rows are quarantined with reasons. Unsupported schemas
   return no mapped rows and `unsupported_source_schema`, requiring reviewed mapping.
5. Preserve attribution, metadata, approval hash/reference, byte/header/material/report
   hashes and evaluation time in the in-memory report. Publication date is checked for
   metadata consistency/chronology, not independently proved from arbitrary CSV bytes.
   Source date evidence still requires human review. No real FX conversion is done.

`actual_headers_verified=true` means headers were observed in hash-matched authorized
bytes; it is not publisher certification or a claim that rows are accurate. The report
keeps `upstream_csv_schema_verified=false`, network acquisition DENY, import false
and real-training eligibility false. Unknown-layout inspection is not import success.

## Operator entry point — do not run until approval exists

`scripts/inspect_approved_wse_csv.py` requires explicit `--input`, `--approval`,
`--metadata`, `--evaluated-at` and `--confirm-owner-approval`. Approval/metadata are
explicit bounded local JSON documents. It does not generate those documents, discover
datasets, download files, alter the fixture-only CLI or modify existing APIs.
Without owner confirmation it opens neither JSON documents nor the CSV. JSON duplicate
members and invalid documents are rejected; CLI errors are sanitized. Successful exit
requires the proposed header match; denied/unsupported inspection exits nonzero.

Safe verification without any real file:

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_wse_file_approval
```

Verification completed: **24/24 focused tests**, **966/966 backend tests**,
**248/248 frontend tests**, **86/86 security regressions**; zero failures/skips.
Production build passed. Lint passed with ten existing warnings. Backend regression
used `scripts/run_offline_tests.py` with protected ingestion database paths redirected
to its temporary synthetic stand-in; existing reference-reading regression tests retain
their earlier approval. New inspection/resolver tests access only their temporary files.

All targeted fixtures and approvals are invented in temporary directories and labeled
as tests. They exercise the future real-input contract; they are **not evidence of a
successful real-data read or an actual owner approval**. Test/evidence results are
recorded under `step16_evidence/`.

## Remaining blockers and next operation

No downloader, real CSV mapping, operational grant or writer has been enabled.
An approved file may reveal a different schema; mapping changes require separate
review and tests before row validation can claim compatibility. Aggregate medians
must never become listing-level apartment ML examples or imply real-market accuracy.

**Exactly one next step:** the owner supplies a lawfully obtained November aggregate
CSV and a reviewed, explicit approval package binding its exact local path, SHA-256,
publication-date evidence, acquisition provenance, purpose and validity. The next
permitted operation is only the matching no-write local inspection, conditional on
that package passing this resolver. No automatic download or Step 17 was initiated.
