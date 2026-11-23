# Operational authorization provider and pre-fetch integration — 1.0.0

## Result and trust boundary

External acquisition is **disabled**. A typed operational provider interface and a
closed deny-only resolver now protect the known WSE, CBA and Overpass acquisition
entry points. There is no real authority verifier, registered evidence, configurable
allow mode or operational positive result. All implementation/testing was offline.
Research APIs, models, geographic calculations, analytics and frontend are unchanged.

The preceding offline contract/readiness review, acquisition models/evaluator,
source-permission policy, exact-membership contracts, ingestion scripts, retry
helpers, weekly simulation and governance tests were inspected. Source scans covered
Python in `backend/app`, `scripts`, `ml` and `automation`; no operational browser
driver or live scheduler was found. Local CSV/PBF tools were inspected as source,
not executed. No project dataset/database/model or private evidence was opened.

This is application-level protection, not an OS/network sandbox. Arbitrary Python
code, direct network-library calls outside these entry points, malicious monkeypatches
or an already running old process are outside this guarantee. Restart old processes
before relying on changed code. No deployment occurred.

## Acquisition entry-point inventory

| File/function | Invocation/source | Former dependency and initialization | Previous check | Current guard / residual risk |
|---|---|---|---|---|
| `scripts/ingest_wse.py:main`, live branch | CLI or import; WSE listings | `fetch_properties`, then optional CBA; initialized session before source permission | None before fetch | Explicit WSE pre-fetch requirement before even calling imported collector; status 1 on denial |
| `ingestion/wse_client.py:fetch_properties` | Direct call or imported alias; WSE | Own or caller-supplied Requests session; GET, timeouts/retries | None | Guard before any session access/truthiness/construction; supplied session cannot bypass; HTTP execution removed |
| `ingestion/wse_client.py:make_session` | Public helper/direct call | Requests Session, HTTPAdapter, Retry | None | Guarded deny-only constructor; no Requests/urllib3 imports or construction |
| `ingestion/wse_client.py:_require_wse` | Internal helper | None | New | Converts typed operational denial to sanitized existing SourceError; no acquisition fallback |
| `ingestion/exchange_rates.py:fetch_rate` | Direct CBA call or indirect CLI USD branch | Session POST/SOAP | None | Independent CBA source/scope guard before touching `as_of`/session; external execution removed |
| `scripts/fetch_universities.py` import / `main` | Former import-time Overpass call | Requests POST followed by output-file write | None | Import has no acquisition; explicit CLI main denies before network import or output write |
| WSE retry workflow | Former HTTP adapter plus caller retry | Retry/session configuration | No fresh gate | No transport/retry loop can run; every repeated fetch invokes denial afresh. `retry_configuration` is offline metadata only |
| `datasets/weekly_schedule.py`, `WeeklyEngine.run` | Explicit offline synthetic simulation | In-memory synthetic provider/callback; no real worker | Existing synthetic enforcement | Preserved; no live scheduler activated. Any attempted operational recurring call is denied by new provider boundary |
| `read_fixture`, `parse_property_response`, `read_rate_fixture`, `parse_cba_xml`, `cba_request_body`, `process_properties` | Caller-supplied local fixtures/bytes | File read or pure parse/serialization only | Structural validation | Preserved offline; parsing is not permission for external collection or downstream storage |
| `ingestion_repository.commit_ingestion` | Explicit persistence | SQLite transaction | Protected-path/timestamp checks | Not a collector; unchanged. It does not authenticate collection/storage rights |
| `api/amenities.py`, `services/amenities_analyzer.py` | Legacy location APIs | Current services load local JSON; API imports Requests exception types | No geographic approval gate | No external acquisition call found in current services; not promoted to validated geographic/valuation functionality |
| `automation/*.py`, CSV import scripts, legacy training scripts | Manual local file tooling | CSV/PBF parsing, file/database/model operations | Existing limited checks | No external acquisition calls found; not executed, not made safe for real-data storage/training by this change |

The source scan searched HTTP/session constructors, `urlopen`, httpx, browser calls,
collector helper calls and URLs, and inspected local automation import/call ASTs
without printing listing contents. Known Python acquisition paths in this inventory
are blocked; this is not a guarantee about arbitrary plugins, external commands,
notebooks, historical binaries, old imported function objects or future code.

## Provider architecture

New module: `backend/app/governance/operational_authorization.py`.

- `AuthorizationProvider` is a narrow typed Protocol: `decide(AcquisitionRequest,
  evaluated_at=...) -> OperationalDecision`.
- Existing strict `AcquisitionRequest`, `SourceRecord`, `Purpose`, `Operation`,
  UTC/opaque/hash utilities are reused. Source vocabulary adds `cba` and `overpass`
  for the inspected external dependencies. Existing synthetic request behavior is
  preserved; these source labels never create grants or an allowlist bypass.
- `OperationalDecision` binds canonical source/opaque identity, purpose, operation,
  scope, full request fingerprint, explicit authority identity, checked time,
  evidence reference/status, validity bounds, revocation and typed reason codes.
- `DenyOnlyProvider` identifies its missing trust root explicitly as
  `operational-authority-unavailable`. This is an unavailable-authority marker,
  not an assertion of an external service or verified source identity.
- `resolve_operational_provider()` is closed: no env/file/SQL/CLI/credential/import
  registry can install another provider. Evaluation accepts only the exact deny-only
  type; subclasses, arbitrary callbacks and the synthetic test provider are rejected.
- `evaluate_operational_authorization` validates input before resolution, catches
  provider/resolver failures and checks returned request/source/purpose/operation/
  scope/authority/time bindings, evidence status, expiry and revocation.
- A final hard stop denies **even a forged locally matching `allow` decision**.
  There is no live callback dispatcher and no operational positive result type.
  `OperationalOutcome.decision` is literally `deny`, with false operational,
  callback and real-data flags. Unknown/raw provider fields cannot enter output.
- `require_operational_acquisition` builds a fixed caller-source acquisition request
  and raises `AcquisitionDenied`. `unissued-planned-run` is an explicit unissued
  placeholder used only for denial, not a fabricated registered ingestion run.

This is a provider **interface and denial boundary**, not a second permission
system. Existing source-permission/readiness evaluation remains authoritative for
its supported workflows. The new provider cannot authenticate grants and therefore
never interprets local manifests or database rows as real authorization.

## Execution order and CLI behavior

1. Validate the typed proposed acquisition and canonicalize its source.
2. Resolve only the internal deny-only provider, with no network activity.
3. Obtain its typed decision and validate all bindings/current evidence fields.
4. Deny when authority/evidence/validity is unavailable, mismatched or revoked.
5. Deny any purported operational allow because no trustworthy verifier exists.
6. Raise a sanitized denial before collector/client initialization. There is no
   executable live HTTP/retry/browser branch after this gate in this version.

The default uses UTC system time; tests can supply an explicit clock. System time
is not claimed to be an authenticated operational clock. A future provider needs
trusted freshness, revocation/rollback and time semantics before any positive use.

WSE/Overpass CLI denial returns status **1** and fixed reason codes, with no
credential/evidence/body/private-identifier echo. Help returns **0** and does not
resolve providers. Malformed/unknown CLI arguments return **2** through a parser
that does not echo potentially secret argument values. No bypass flags were added.
Local `--fixture` parsing keeps its existing behavior and never fetches a CBA rate;
explicit local XML evidence remains supported. Fixture processing is not real-source
permission and cannot select an operational positive provider.

## Intentional compatibility change

Live `fetch_properties`, `fetch_rate` and `make_session` now deny, even when supplied
mock/client objects. This is the requested security boundary, not a preservation
of their earlier live-fetch success behavior. Network execution code was removed
rather than retaining a private unguarded transport as a bypass. A future live
adapter requires separate review/implementation, not a config flip.

`parse_property_response` retains JSON content/schema checks for existing local
bytes/text. `cba_request_body` retains pure SOAP serialization; XML rate validation
and conversion are unchanged. Retry/timeout values remain inspectable as offline
configuration metadata, not an active retry engine.

Four existing ingestion tests were adapted to the intentional change: mocked
transport cases now assert pre-fetch denial and no session use, while JSON/XML,
SOAP payload, timeout/retry metadata and error validation coverage is retained via
pure offline functions. No test was skipped or removed; no production acquisition
was enabled to keep an old mocked success test passing. All other ingestion,
provenance, privacy, rollback and fixture database tests remain in the inventory.

The university collector no longer executes or writes at module import. Its old
live fetch/output loop is removed; constants are inert historical query/output
metadata. It has no separate existing offline parsing API to preserve. No reference
file or geometry was changed and no coordinate verification status was upgraded.

## Positive-path isolation and security tests

Operational resolution rejects `SyntheticDecisionProvider` regardless of source
labels. Existing positive tests use only the separate offline acquisition guard,
invented source/evidence fixtures and exact `InMemoryCollector`; it cannot wrap a
real collector/factory. That path and all 31 prior contract tests remain unchanged.
Callback failures cannot trigger fallback to operational fetching.

New tests cover:

- Default/missing authority, unknown provider and resolver/provider exceptions;
- Missing/invalid evidence, revoked/expired decisions and invalid validity bounds;
- Source/identity, purpose, operation, scope, hash, authority and time mismatch;
- Malformed requests, unknown fields and safe reason-code-only errors;
- Forged allows and local/env assertions never enabling an operational positive;
- WSE/CBA/direct session helper denial before client, session access, DNS or sockets;
- CLI pre-fetch denial even with its imported collector replaced by a mock;
- Commit-mode denial before SQLite, sanitized invalid arguments and inert help;
- Overpass denial before POST or output writing;
- Repeated/retry and operational recurring acquisition denial;
- Separate synthetic success, real-source refusal and no fallback after callback failure;
- Fresh-process import checks that reject Requests/urllib3/Selenium/Playwright
  imports and forbid DNS/socket connections while importing acquisition modules
  and invoking the denied WSE CLI.

No browser-driver acquisition code was found; the fresh-process check rejects
browser-library imports rather than claiming to test a nonexistent driver.
Constructor/DNS/socket mocks and import guards establish offline behavior of these
paths; they are not a network sandbox for arbitrary code or the entire test process.

## Files changed

Created:

- `backend/app/governance/operational_authorization.py`
- `backend/tests/test_operational_authorization.py`
- `docs/operational_authorization_prefetch_integration.md`

Modified:

- `backend/app/governance/acquisition_contracts.py` (external dependency labels)
- `backend/app/ingestion/wse_client.py`
- `backend/app/ingestion/exchange_rates.py`
- `scripts/ingest_wse.py`
- `scripts/fetch_universities.py`
- `backend/tests/test_wse_ingestion.py`
- `docs/wse_ingestion.md` (current-behavior notice)
- `docs/offline_acquisition_authorization_contract.md` (current integration notice)

Pre-existing unrelated workspace changes were preserved. No dependencies were added.

## Verification

Commands executed from repository root:

```sh
backend/venv/bin/python -B -m unittest backend.tests.test_operational_authorization
backend/venv/bin/python -B -m unittest backend.tests.test_acquisition_authorization backend.tests.test_synthetic_research_api backend.tests.test_coordinate_valuation
backend/venv/bin/python -B /tmp/rentwise_operational_tests.py backend.tests.test_operational_authorization backend.tests.test_acquisition_authorization backend.tests.test_wse_ingestion
backend/venv/bin/python -B /tmp/rentwise_operational_tests.py
git diff --check
```

The temporary full runner uses the explicit-file-inventory harness documented in
`backend_legacy_errors_and_real_data_readiness.md`, accepting optional module names.
It replaces both the ingestion test's protected DB_PATH and the repository's
protected DB_PATH with the same initialized temporary synthetic SQLite file.
This preserves the ingestion dry-run byte/protection tests without opening a project
database. Existing tests may read approved checked-in geographic references; the
new acquisition code, CLI denial and new tests do not read those datasets.

| Run | Passed | Assertion failures | Errors | Skips |
|---|---:|---:|---:|---:|
| New provider/pre-fetch security tests | 26 | 0 | 0 | 0 |
| Provider + existing acquisition + ingestion (temporary DB runner) | 78 | 0 | 0 | 0 |
| Existing acquisition + research API/coordinate tests | 92 | 0 | 0 | 0 |
| Complete backend inventory, 31 modules | **637** | **0** | **0** | **0** |

The complete inventory includes the previous 611 tests (four transport tests
adapted as described above) plus 26 new tests, and ran in 91.348 seconds. Focused
counts overlap the full suite, not additional unique tests. `git diff --check`
passed. No tests were skipped. Fresh-process import/denial checks passed.

No frontend tests/build/lint were rerun because frontend files and contracts were
unchanged. No manual/live WSE, CBA, Overpass or browser acquisition verification
was performed.

## Remaining blockers and next step

No operational positive authorization is possible. The missing dependency is an
authenticated, current authority mechanism with reviewed source-specific permission
interpretation, independently verified evidence, purpose/scope binding, expiry,
revocation, anti-rollback/freshness and trusted time. Retention, downstream storage,
training and public-serving rights remain separate. No source rights were granted.

The full known acquisition inventory above is blocked or offline-only; arbitrary
network calls outside it and legacy local storage/training utilities remain outside
this guard. Neither a mock provider nor a local assertion may be promoted to a live
trust root. The historical default CSV trainer and local importer are still not a
governed real-data pipeline. No real scheduler, worker or retry job was activated.

Recommended next step: review the evidence/authority onboarding specification and
revocation/freshness threat model using synthetic provider conformance tests. Keep
all real sources denied until private evidence review and a separately approved,
trusted adapter exist. Do not deploy, scrape, train real data or enable collection
based on these offline tests.
