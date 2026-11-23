# Step 17 — WSE published CSV validation preparation

**Approval pending; no real CSV content read or dry run executed.**
Assessment: November 21, 2026, Asia/Yerevan; deadline December 1.

## File evidence and gate outcome

Owner supplied `data/incoming/wse-am-rent-index-2026-11.csv`, downloaded from
`https://wse.am/indeks-arendy-erevana/2026-11.csv`, and SHA-256:

`a35c8f6af094038f41c6c020f6e72501887c1e7c3fb4d036201ffd091456045c`

The path is bound as an absolute path in the draft package below. Filesystem `lstat`
confirmed it exists, is regular, is not a symlink, and is **2,666 bytes**. No file
contents were opened to calculate a hash, sniff a type or inspect rows. The hash is
**owner-reported, not independently verified**. Acquisition provenance is the owner's
Step 17 download statement; no download date, headers, sender identity or independent
receipt was invented. The `.csv` suffix is not independent content-type verification.

The owner's general WSE educational permission remains meaningful as described in
[the evidence review](wse_permission_evidence_review.md). The [Step 14 license register](real_dataset_license_evidence.md)
records published aggregate CC BY 4.0 terms. Those records were reviewed offline;
no network request or fresh license verification occurred. Neither is a substitute
for the exact-file owner approval required by this step and the existing resolver.

**Owner consent received; resolver approval not accepted.** The owner's follow-up
explicitly approves a single read-only inspection of this exact path/hash, subject
to all existing resolver requirements, and confirms publication date is unverified.
The conditional consent was recorded at **2026-11-21T12:09:29Z** using the UTC clock;
this is a recording time, not a fabricated timestamp of when the owner sent approval.
No final approval time or expiry was issued. Source, path, hash and pasted rows do
not fill the required publication date, supporting reference or final validity. The observation text
`данные на 01.11.2026` does not establish publication on November 1.
No deadline pressure or metadata-row parser change weakens those checks.

## Concrete approval package for owner review

- [Approval draft](wse_step17_approval_DRAFT.json): exact absolute path, source/hash,
  aggregate type, proposed internal dataset identifier, purpose, read-only operation,
  attribution/license evidence and owner-reported acquisition reference are filled.
- [Metadata draft](wse_step17_metadata_DRAFT.json): matching source/version/hash,
  observation date, license scope and change statement.

These are **drafts, deliberately invalid under the strict resolver**. `owner_approved`
is now true solely for the owner's explicit conditional local-read instruction;
publication date/evidence, approval time/expiry and evaluation date remain null.
The approval reference points to that owner instruction, not publisher authority;
the internal dataset label is not
publisher-issued authorization or version identifiers. No signature, authenticated
authority or operational allow has been manufactured.

Exact outstanding owner action: supply the real publication date and supporting
publisher evidence tied to this specific November issue/file, such as a dated release
notice or WSE confirmation explicitly stating its publication date and source URL.
A download time, HTTP Last-Modified value without publication semantics, or the
November 1 observation date is insufficient. Existing local evidence was searched
and contains no such publication date. No network verification was attempted.
Once verified, prepare the final package for the owner's requested review, recording
the actual approval event and a clearly proposed expiry; do not backdate it. The
matching evaluation date is set to the actual execution date. No repeat grant of
the already expressed scope is being presumed necessary; final review is the owner's
explicit instruction.
No network download, SQLite write, ML training, listing collection, weekly acquisition
or deployment is included. Once complete, the unchanged approval checks must accept
the documents before the file reader is called. If publication evidence is unavailable,
the current resolver remains blocked; this step does not waive or fabricate it.

## Schema evidence: owner-pasted, not independently file-verified

The supplied excerpt specifies this exact semicolon structure:

```text
"Индекс аренды и покупки Еревана WSE.AM";"ноябрь 2026";"данные на 01.11.2026"
район;квартира;аренда_usd_мес;аренда_amd_мес
```

No actual source row values were copied into automated fixtures. Tests use invented
amounts. `wse-published-russian-1.0.0` is an additive mapping contract for that format;
the existing canonical-layout parser and fixture-only interface retain their behavior.

- Require the exact title/issue/observation metadata row followed by the exact rental
  header, decoded as UTF-8 with optional BOM. No guessed currency, delimiter or date.
- Reuse the existing 12 Russian-to-Armenian district mappings. Whole-city
  `Весь Ереван` has `aggregate_scope=city`, `city=Yerevan`, `district=null`;
  it never becomes a thirteenth district or an apartment observation.
- Preserve the controlled original category (`Все квартиры`, or a positive room-count
  `N-комн.` up to 30). Invalid/free-text categories are quarantined, never echoed.
- Keep separate exact decimal strings for the two published monthly currency values.
  No USD/AMD conversion, inferred rate, fake CBA evidence or ratio-equality test.
  Invalid/nonpositive/nonfinite amounts and suppressed cells have currency-specific
  quarantine codes. Sample counts remain null because these columns do not supply them.
- Detect all duplicate `(scope, district, category)` keys, including collisions with
  bad-price rows. Every occurrence is quarantined; no first-row or last-row winner.
- Report blank rows as excluded. An exact known sale header starts an explicitly
  excluded sale section; sale values are never rental medians. Unknown/malformed
  rental rows are quarantined. This support does **not** claim a sale section actually
  exists in the unread file. Unknown layouts fail or quarantine instead of guessing.
- Preserve source line receipts, raw file and material/report hashes, reason counts,
  explicit attribution and change statement. No descriptions, contacts or raw unknown
  values are emitted. Whole-city and district counts remain distinguishable by scope.

The approved inspection entry point dispatches this format only after owner approval
and hash checks. `actual_headers_verified` can become true only after actual approved
bytes are read; no test success marks the real source verified. The CLI accepts the
new supported mapping without altering its confirmation/approval guards.

## Actual dry-run findings

| Item | Step 17 result |
| --- | --- |
| Exact-file approval accepted | No — conditional owner consent received, publication evidence/final validity incomplete |
| Real CSV opened / hash verified | No / no |
| Actual file headers independently verified | No; only owner-pasted header known |
| Real valid rental rows | **Not measured** |
| Real quarantined / excluded rows | **Not measured** |
| Real district or whole-city coverage | **Not measured** |
| Records persisted / models trained | Zero / zero |

Attribution prepared for an eventual receipt: **WSE.AM Yerevan Rent and Sale Index,
November 2026**, source `https://wse.am/en/indeks-arendy-erevana/2026-11`, CC BY 4.0,
with canonical mapping and separate supplied currencies disclosed. An actual receipt
is generated in memory only after the approved dry run; none is claimed here.

## Verification and remaining scope

Safe focused command:

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_wse_published_csv
```

Tests cover invented source-format metadata/header, semicolons, 12 districts, city
totals, categories, both currencies, duplicates/invalid amounts, hash mismatch,
missing approval, privacy, determinism and no network/database writes. All fixture
files and approvals live in temporary directories. Full-suite evidence is recorded
in `step17_evidence/`; existing regression reference reads retain earlier approval.
No requirement statuses are promoted based on pasted examples or fixture tests.

Completed verification: **14 new format tests**, **62/62 combined focused tests**
(format, adapter and exact-file resolver), **980/980 backend**, **248/248 frontend**,
**86/86 security regressions**, production build passed; zero failures or skips.
Full backend verification used the existing safe offline runner and its temporary
protected-ingestion database stand-in. No real incoming CSV was opened by new tests.

**Exactly one next step:** owner supplies publisher evidence of the actual publication
date for this issue/file, so the final package can be prepared for the requested
review and subsequent resolver-gated read-only dry run. No automatic persistence,
acquisition or Step 18.
