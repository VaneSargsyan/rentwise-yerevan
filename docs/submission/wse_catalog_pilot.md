# WSE.AM listing catalog pilot

The public Russian catalog exposes detail links ending in numeric identifiers and
a numbered pagination link to the same route with `?page=2`. The sampled public
detail view labels a monthly asking price, area, rooms and floor. Its approximate
currency conversions are shown separately. The published district aggregate is
a separate source product. Public page-reader inspection confirmed the rendered
evidence and URLs. Raw production markup, structured offer behavior, and the
publisher's definition of the underlying original currency remain unverified.
The checked-in HTML fixtures are invented examples reflecting the observed shape.

- Catalog: https://wse.am/snyat/kvartiru/erevan
- Published aggregate: https://wse.am/indeks-arendy-erevana

## Authorization behavior

The [Telegram evidence review](../acceptance/wse_permission_evidence_review.md)
records general educational permission. The reply leaves HTML automation,
request limits and recurrence unresolved. The resolver denies the pilot until
the operator records explicit source authorization for each required purpose.

### Configure the private operator record

Ask the published WSE contact to confirm sequential automated HTTP collection in
one operator-started run, capped at two catalog attempts and 30 detail attempts
including retries, with at least two seconds between requests. Also confirm
local SQLite staging and cleaning/validation, and obtain a validity window.
Exclude contact collection, redistribution and unattended scheduling. Record
statistical analysis, ML training and recurring collection separately only if
the source explicitly authorizes them. Those downstream purposes still require
their existing governance paths and cannot be activated by this pilot record.

After confirmation, export the actual correspondence. Retain the original
privately and use the following shell commands to create the directory and
install the exact evidence bytes. Set `WSE_EVIDENCE_EXPORT` to the new export's
absolute path before running them.

```sh
umask 077
export RENTWISE_WSE_AUTHORITY_DIR="$HOME/Documents/RentWise-Private/WSE-Pilot-Authority"
mkdir -p "$RENTWISE_WSE_AUTHORITY_DIR"
digest=$(shasum -a 256 "$WSE_EVIDENCE_EXPORT" | cut -d ' ' -f 1)
install -m 600 "$WSE_EVIDENCE_EXPORT" "$RENTWISE_WSE_AUTHORITY_DIR/evidence-$digest.bin"
```

Create `operator-authorization.json` in that directory with mode 0600. Use the
[`OperatorRecord` and `ScopeDecision` schemas](../../backend/app/governance/wse_pilot_authority.py).
Use a unique decision ID, the accountable operator ID, the fixed project and
catalog fields in the schema, and run ID `wse-yerevan-initial-pilot`. The
`decisions` object must contain independent entries for `public_api_collection`,
`local_analytical_storage` and `cleaning_transformation`. For each entry record
`basis: "explicit_scope"`, the corresponding evidence digest, source message
reference, issuer ID and timezone-aware timestamps. Use the actual correspondence
and recording times. Keep the validity window within the approved scope.
One source message can support multiple entries when it explicitly covers them.
Keep each superseded record and its evidence in a private archive. Set an entry's
`revoked_at` to revoke its purpose or create the `revoked` marker in the directory
to stop the entire pilot.

The resolver binds the operator's attestation to exact evidence bytes. The
operator is responsible for establishing the issuer's authority and interpreting
the source message before recording the decision. The existing educational-use
exports cannot authorize this pilot. The legacy signed record is no longer read.

Once the record is complete, check all three authorizations from the repository
root. This check makes no HTTP requests and opens no staging database.

```sh
backend/venv/bin/python -B -c 'from backend.app.ingestion.wse_catalog import authorize_catalog; print({p: d.model_dump() for p, d in authorize_catalog("wse-yerevan-initial-pilot").items()})'
```

If all three decisions are `allow`, start the bounded pilot with a private,
out-of-repository staging path. The report's evidence reference identifies the
operator decision record.

```sh
mkdir -p "$HOME/Documents/RentWise-Private/WSE-Stage"
backend/venv/bin/python -B scripts/collect_wse_catalog.py \
  --run-id wse-yerevan-initial-pilot \
  --staging-db "$HOME/Documents/RentWise-Private/WSE-Stage/rentwise-wse-stage-initial.sqlite3"
```

When the verified authority path permits the pilot, the supplied stage must be an
explicit absolute path outside the repository, in a private directory, with a
separate staging filename and schema. The illustrated path was used for the
denied preflight only. A source run is sequential with an identifying user agent.
The hard caps count HTTP attempts, including retries, at two catalog requests and
30 detail requests. Requests are spaced at least two seconds apart. Redirects,
login/access failures and detected CAPTCHA interstitials stop the run. A bounded
retry respects Retry-After or stops rather than retrying early. Bodies are bounded
and no raw HTML, contact fields, addresses, images or descriptions are persisted.
Coarse district is the stored location. Property condition and underlying
original currency remain null until explicit source evidence is mapped.
`asking_currency` and `asking_amount` are the exact primary advertised quote,
with price evidence. Foreign-currency rows remain pending approved FX evidence.
No rate is guessed and no current exchange-rate service is called. A listed status
represents catalog publication, with availability and lease duration unverified.

## Staging and integration

One transaction records the import report, accepted observations, and quarantine
reason codes. Observation identity is source listing suffix within a run, and
distinct runs can preserve history. An identical validated batch replays without
additional writes. Changed material under the same run ID conflicts. Even
successful pilots are explicitly partial samples and cannot trigger retirement.
The preview index includes AMD asking quotes only, reports coverage dates and
counts, and withholds district estimates below five records. The city-relative
baseline is the AMD portion of the pilot sample. The output carries WSE attribution
and keeps the publisher aggregate URL as a reference.

The unified UI identifies the unavailable real-listing mode separately from
synthetic research and published aggregates. Before connecting real training and
review, establish technical verification, authorized downstream purposes, dated
FX provenance, physical-property grouping across duplicate ads, and disjoint
grouped forward-time validation. Keep real risk rules and real reviewer access
separate from the synthetic journal. The weekly workflow can use the pilot receipt
format as input after an authorized source and completeness contract exist.
Partial pilot coverage cannot establish absence. No scheduler, real model,
dashboard serving path for staged values, or real review mutation is enabled.

## Governed staging analytics preview

The read-only adapter joins one pilot run to the existing canonical observation
and feature-authorization store. Use the same ingestion run ID in both stores.
It checks origin, current purpose, verification and material identity, validates
the stage receipt and matches the observed listing identity, timestamp, quote and
property attributes. An unverified or incomplete row does not enter the cohort.

```sh
backend/venv/bin/python -B scripts/preview_wse_staging_analytics.py \
  --mode fixture_only --staging-db /absolute/private/rentwise-wse-stage-fixture.sqlite3 \
  --governance-db /absolute/private/governance-fixture.sqlite3 \
  --run-id fixture-run --authorization-id fixture-statistics
```

The output contains district indexes and sample standard deviations, plus a
separate pending price-anomaly queue for review. It leaves both databases
unchanged and does not write into the synthetic review journal. Real mode
requires a live-origin governance run with the same ID, current staging and
transformation authority, and a current exact statistical-analysis authorization. The collector's manual grant does not grant
that purpose. The district-only registration below supports the dedicated aggregate presentation route. The existing review-queue preview does not accept this profile. Serving or persisting real review decisions remains separate.
The training preparation entry point requires a distinct ML authorization. The fixture path produces a grouped
temporal split and validated features without fitting a model. Real preparation
refuses to proceed until property-group evidence is bound by trusted governance.
A single observation timestamp cannot support a temporal split.

## Local aggregate presentation

The unified submission serves the separate read-only endpoint
`GET /api/research/wse/pilot-statistics`. Its typed `unavailable` response is
the default. It is scoped to the November 23, 2026 Yerevan-time pilot and uses
the existing operator checks and exact cohort verification for both statistical
analysis and attributed educational presentation. It returns aggregate-only
AMD results with no listing URLs, identifiers, row timestamps, raw rows, or
evidence paths. Non-AMD quotes are excluded. For presentation, means and
medians are withheld under three observations, alongside the existing index
minimum of three. Sample standard deviation retains its two-observation minimum.
The index uses only the eligible pilot as the baseline.

### Verify and register the district-only cohort

Run from the repository root. Substitute your private paths. The preview validates
the sealed receipt with current pilot storage and cleaning authority and prints
only counts and the receipt SHA-256. It does not write a database.

```sh
umask 077
export RENTWISE_WSE_AUTHORITY_DIR=/absolute/private/wse-pilot-authority
export RENTWISE_WSE_STATISTICS_STAGE_DB=/absolute/private/rentwise-wse-stage-initial.sqlite3
export RENTWISE_WSE_STATISTICS_GOVERNANCE_DB=/absolute/private/wse-governance.sqlite3
backend/venv/bin/python -B scripts/register_wse_pilot.py \
  --stage-db "$RENTWISE_WSE_STATISTICS_STAGE_DB"
```

Keep the destination in an existing private directory with mode 0700 and choose
a new governance filename. An authorized operator must establish which direct
AMD quotes have independently supported underlying denomination. Prepare private
JSON at `WSE_AMD_METADATA` containing exactly `receipt_sha256` from the preview,
`evidence_sha256` from `shasum -a 256 "$WSE_AMD_EVIDENCE"`, and
`confirmed_amd_source_ids`, an array of the evidenced source IDs as strings.
Set `WSE_AMD_EVIDENCE` to the absolute path of existing private evidence and
`WSE_OPERATOR_ID` to the accountable operator's opaque ID. The hash binds the
evidence bytes. The operator verifies what those bytes actually substantiate.
A direct AMD title alone does not establish the underlying denomination.

Preview and then commit only after confirming the selected cohort:

```sh
backend/venv/bin/python -B scripts/register_wse_pilot.py \
  --stage-db "$RENTWISE_WSE_STATISTICS_STAGE_DB" --governance-db "$RENTWISE_WSE_STATISTICS_GOVERNANCE_DB" \
  --denomination-metadata "$WSE_AMD_METADATA" --denomination-evidence "$WSE_AMD_EVIDENCE" \
  --operator "$WSE_OPERATOR_ID"
backend/venv/bin/python -B scripts/register_wse_pilot.py \
  --stage-db "$RENTWISE_WSE_STATISTICS_STAGE_DB" --governance-db "$RENTWISE_WSE_STATISTICS_GOVERNANCE_DB" \
  --denomination-metadata "$WSE_AMD_METADATA" --denomination-evidence "$WSE_AMD_EVIDENCE" \
  --operator "$WSE_OPERATOR_ID" --commit
```

Registration uses the fixed live run `wse-yerevan-initial-pilot`, keeps each
observation's timestamp and district, and leaves coordinates null. URLs and
other private source text remain only in the original staging evidence.
The dedicated profile supports statistical analysis and attributed educational
presentation; ordinary extraction and ML cannot consume it. Registration
records technical verification and does not grant use.

### Record confirmed permissions and exact cohort decisions

After verifying source scope, prepare private evidence and grant metadata JSON.
Evidence fields are `id`, `evidence_reference` (an opaque
`private-evidence:...` reference), `evidence_sha256`, `recorded_at` and
`recorded_by`. Grant fields are `id`, `evidence_id`, `permitted_uses`,
`coverage_start`, `effective_at`, `decided_at` and `decided_by`, with
optional `coverage_end` and `expires_at` where supported by the source evidence. Use actual
timezone-aware dates and only documented purposes. The intended purposes are
`statistical_analysis` and `educational_presentation`.

Set `WSE_PERMISSION_EVIDENCE_JSON` and `WSE_PERMISSION_GRANT_JSON` to those
private metadata files. Use the same commands without `--commit` to preview
before recording. Then create and verify the two exact cohort authorizations:

```sh
backend/venv/bin/python -B scripts/manage_source_permission.py \
  --db "$RENTWISE_WSE_STATISTICS_GOVERNANCE_DB" evidence --metadata "$WSE_PERMISSION_EVIDENCE_JSON" --commit
backend/venv/bin/python -B scripts/manage_source_permission.py \
  --db "$RENTWISE_WSE_STATISTICS_GOVERNANCE_DB" grant --metadata "$WSE_PERMISSION_GRANT_JSON" --commit

export RENTWISE_WSE_STATISTICS_ANALYSIS_ID=wse-pilot-analysis
export RENTWISE_WSE_STATISTICS_PRESENTATION_ID=wse-pilot-presentation
WSE_REQUEST_DIR="$(mktemp -d /tmp/rentwise-wse-requests.XXXXXX)"
backend/venv/bin/python -B - "$WSE_REQUEST_DIR" <<'PYTHON'
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import sys

root = Path(sys.argv[1])
for purpose, key in (("statistical_analysis", "ANALYSIS"), ("educational_presentation", "PRESENTATION")):
    request = dict(id=os.environ["RENTWISE_WSE_STATISTICS_" + key + "_ID"],
                   ingestion_run_id="wse-yerevan-initial-pilot", purpose=purpose,
                   evaluated_at=datetime.now(timezone.utc).isoformat(),
                   noncommercial=True, excludes_personal_data=True, attribution=True)
    (root / (purpose + ".json")).write_text(json.dumps(request))
PYTHON
for purpose in statistical_analysis educational_presentation; do
  backend/venv/bin/python -B scripts/authorize_features.py \
    --db "$RENTWISE_WSE_STATISTICS_GOVERNANCE_DB" --metadata "$WSE_REQUEST_DIR/$purpose.json"
done
```

Inspect both decisions for `outcome: allowed` and the same member set. Only if
both match, repeat the last loop with `--commit` appended to the command.
A command exit code alone does not establish an allowed decision.

After those prerequisites pass, configure only the local unified server:

```sh
export RENTWISE_WSE_AUTHORITY_DIR=/absolute/private/wse-pilot-authority
export RENTWISE_WSE_STATISTICS_STAGE_DB=/absolute/private/rentwise-wse-stage-initial.sqlite3
export RENTWISE_WSE_STATISTICS_GOVERNANCE_DB=/absolute/private/wse-governance.sqlite3
export RENTWISE_WSE_STATISTICS_ANALYSIS_ID='<verified-statistical-analysis-id>'
export RENTWISE_WSE_STATISTICS_PRESENTATION_ID='<verified-educational-presentation-id>'
```

Start the unified app following the [startup guide](production_integration.md).
Check `/api/research/wse/pilot-statistics` over numeric loopback. Load the WSE
pilot card only after the route returns `available`. The pilot card is separate
from the synthetic dashboard and WSE's publisher aggregate.
