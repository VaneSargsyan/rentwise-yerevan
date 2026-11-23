# Step 19 verification — clean source-only handoff

Assessment November 21, 2026, Asia/Yerevan. Operational acquisition **DENY**. The real WSE CSV was not read, hashed, parsed, copied or imported. No application redesign, real training or geographic verification occurred.

## Installation and dependency audit

- Python 3.9.6 / Node 20.20.0 / npm 9.9.4 on macOS arm64. Node engine bound from Vite/plugin/oxlint manifests is recorded in package.json and package-lock.json. backend requirements now also pin the previously transitive `httpcore==1.0.9`.
- New isolated source extraction, new venv, successful pinned pip installation and `pip check` (no broken requirements); npm ci from the lockfile installed 28 active packages. No original dependency tree was copied or symlinked into the handoff.
- Full `bash scripts/bootstrap_submission.sh` subsequently passed in a second empty extracted directory. Dependency repositories/cache were permitted; no operational data network request was made.
- Initial sandbox DNS and loopback-bind restrictions were resolved through explicit tool approvals, not application changes. Initial package exclusion incorrectly omitted frontend/src/research; the builder's exclusion was corrected and packaging tests added. Clean frontend tests/build passed after correction.

## Commands and results

Commands below ran from the extracted source root using its newly installed dependencies, not the working repository environment:

| Command/check | Result |
| --- | --- |
| `backend/venv/bin/python -B scripts/run_offline_tests.py --suite all` | 983/983 passed; 0 failures/errors/skips |
| `npm --prefix frontend test` | 248/248 passed; zero failures/skips |
| `npm --prefix frontend run build` | Passed; both entry points compiled |
| `backend/venv/bin/python -m pip check` | No broken requirements |
| Packaging unit tests | 3/3 passed; included in the final full suite |
| Actual loopback backend OpenAPI | HTTP 200 |
| Actual Vite /research-demo/ | HTTP 200 |
| Estimate via Vite proxy | HTTP 200; 228546.91 AMD, synthetic provenance, verified_fair_market_rent=false |
| Statistics, risk, ontology via proxy | HTTP 200 each |
| Automatic runtime DB creation at startup | None; temporary state directory stayed empty |

Backend and Vite were explicitly bound to 127.0.0.1:18191/18192, tested and terminated in a finally block. No public server or deployment was created. These are actual socket/HTTP startup tests, not mocks; mounted browser/keyboard/screen-reader behavior remains unverified.

The final backend runner uses its temporary protected-ingestion stand-in and includes ingestion, authorization, security, synthetic ML and RDF regressions. The separately targeted security/concurrency commands from Step 18 were not repeated as separate Step 19 runs; their cases remain covered by the full backend suite. No claims of additive unique test counts. Linux installation was not executed.

## Package/security checks

The allowlist selects only source, synthetic fixtures, dependency/configuration files, submission Markdown, presentation assets and the three explicitly owner-approved reference/ontology assets. All other data trees are excluded without traversal. No incoming CSV is touched. The archive includes HANDOFF_FILES.json with source hashes; the separate archive_receipt.json records the final artifact checksum. Source symlinks and high-confidence private-key/AWS/GitHub-token patterns are rejected. Members/content hashes and forbidden path/suffix absence are independently checked. Pattern checks do not prove absence of every possible secret; owner review is still required before sharing.

The source archive excludes .env secrets, runtime SQLite/WAL/SHM, serialized models, venv/node_modules, caches/logs, build output, historical approval drafts/correspondence/evidence and all unapproved datasets. Original working-tree changes are neither reset nor committed. No automatic upload, Git release or university submission occurred.

## Remaining blockers

Real publication evidence, listing rights/real ML and verified geography remain blocked; packaging cannot satisfy them. Python baseline/security maintenance and Linux portability need later verification. Browser/accessibility and instructor acceptance of the synthetic scope remain open. R36 remains PARTIAL until owner review and final submission acceptance; this archive establishes reproducible local handoff evidence, not full real-market assignment completion.

Exactly one next step: perform the mounted-browser multilingual/accessibility acceptance checklist on this reviewed package, recording actual viewport, keyboard/focus and screen-reader results. Stop after Step 19; no automatic Step 20.
