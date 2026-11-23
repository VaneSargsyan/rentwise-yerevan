# Step 11 verification results

Audit date: 20 November 2026. Historical baseline 848 backend / 235 frontend was
rechecked; it was not assumed current. New acceptance coverage adds 5 backend and
4 frontend tests. No product logic or existing regression tests were changed.

## Actual executed commands and final results

Commands below are relative to repository root unless a working directory is named.
Output paths under `/tmp` are disposable non-project artifacts, not runtime databases.
Normalized copies of actual stdout/stderr are retained under `evidence/`.

| Command / working directory | Exit | Observed result | Evidence |
| --- | ---: | --- | --- |
| `backend/venv/bin/python -B scripts/run_offline_tests.py --suite acceptance` | 0 | 5/5 passed; 0 failures/errors/skips | `evidence/acceptance.log` |
| `node --test frontend/tests/acceptance.test.mjs` | 0 | 4/4 passed; no failures/skips | `evidence/frontend_acceptance.log` |
| `backend/venv/bin/python -B scripts/run_offline_tests.py --suite all` | 0 | **853/853 passed**, 0 failures/errors/skips; 38 modules | `evidence/backend_full.log` |
| `npm test` in `frontend/` | 0 | **239/239 passed**, 0 failed/skipped/cancelled | `evidence/frontend_full.log` |
| `backend/venv/bin/python -B scripts/run_offline_tests.py --suite concurrency` | 0 | 40/40 executions passed, 0 failures/errors/skips | `evidence/concurrency.log` |
| `npm run build -- --outDir /tmp/rentwise-step11-build-final` in `frontend/` | 0 | Production build passed; both entries compile | `evidence/build.log` |
| `npm run lint` in `frontend/` | 0 | 10 pre-existing warnings; no new warnings/errors | `evidence/lint.log` |
| `git diff --check` | 0 | No whitespace errors in tracked working-tree diff | `evidence/final_checks.json` |
| `git ls-files '*.db' '*.sqlite' '*.sqlite3' '*-wal' '*-shm'` | 0 | No tracked runtime database paths | `evidence/final_checks.json` |
| Browser skill supported connection/discovery | unavailable | Selection: “No browser is available”; discovery: `[]` | `evidence/browser_availability.txt` |

**1,092 unique backend/frontend tests passed.** The 5/4 focused tests are already in
full-suite counts. The 40 concurrency executions repeat two existing tests 20 times;
they are stress executions, not 40 newly implemented tests. No checks were silently
skipped. Browser/screen-reader/clean-environment checks were not run and are explicitly
unverified, rather than counted as skipped unit tests or passing checks.

Reproduce full frontend checks from root with `npm --prefix frontend test` and
`npm --prefix frontend run lint`; the table records the commands actually executed
inside `frontend/`. No package install/download occurred. The build's research
transport remains disabled in production mode; compilation is not deployment or
proof of a working production API connection.

## Safe regression harness

`scripts/run_offline_tests.py` versions the previously temporary safe runner. It
loads every `backend/tests/test_*.py` for `--suite all`; no filters/skip directives
remove tests. It creates one temporary synthetic database and redirects BOTH
`backend.tests.test_wse_ingestion.DB_PATH` and
`backend.app.db.ingestion_repository.DB_PATH` to it, so existing production-byte/
protected-path assertions run against a stand-in without opening the project DB.
This preserves the assertions and is disclosed, not presented as actual production
state inspection. Other stateful tests use their existing temporary fixtures.

The new backend acceptance uses actual TestClient requests and existing CLI/service
contracts. Its tripwires block attempted socket DNS/connections, requests sessions/
POST, urllib URL opening and joblib model load/dump. SQLite opens are constrained
to that test's temporary directory (resolved and unresolved macOS spellings) or RAM.
Synthetic model fitting remains the existing behavior; no real/unapproved training
or serialized model access occurred. Existing approved reference-file regression
reads were retained; no new external geography verification was performed.

## Initial failures and corrections — retained evidence

1. First new harness execution: exit **1**, 5 tests run, **4 failures**. A test-only
   SQLite path guard did not recognize macOS's canonical `/private` spelling of its
   own temporary path. Corrected canonical-path handling within the same temporary
   boundary; did not permit project paths. Output: `evidence/acceptance_initial_path_failure.log`.
2. Second harness execution: exit **1**, 5 tests run, **1 failure**. It incorrectly
   expected a Python exception from the workflow CLI; the actual CLI correctly
   sanitized refusal to exit **2**. Acceptance now checks that exact exit/payload
   contract. Output: `evidence/acceptance_initial_cli_assertion_failure.log`.
3. Final acceptance execution and full regressions passed as above. No product defect
   fix or existing-test relaxation was needed. No other failed final check is hidden.

Personal source paths in saved outputs are replaced with repository-relative paths;
random temporary roots and Python installation prefixes are normalized. Test names,
assertion messages, failure counts and actual result values remain intact. The logs
are normalized captures, not byte-identical raw machine transcripts.

## Environment observed

Python 3.9.6; SQLite 3.43.2; FastAPI 0.128.8; HTTPX 0.28.1; Uvicorn 0.39.0;
Pandas 2.3.3; scikit-learn 1.6.1; RDFLib 7.1.4; Node 20.20.0; npm 9.9.4;
Vite 8.3.6. See `evidence/environment.json`. This establishes only installed-environment
compatibility. Fresh dependency installation, clean checkout, CI, deployed runtime,
live source compatibility and real-world prediction accuracy are NOT VERIFIED.

## Scope/change review

Created: `backend/tests/test_synthetic_acceptance.py`,
`frontend/tests/acceptance.test.mjs`, `scripts/run_offline_tests.py`, the six required
Markdown reports under `docs/acceptance/`, and their normalized evidence/manifest.
Modified documentation: `docs/assignment_completion_roadmap.md` to link actual Step 11
results. No product code, existing fixtures/regressions, authority providers, guards,
model/ontology artifacts, scheduler configuration or runtime database was modified.
The pre-existing dirty working tree was preserved; no stage/commit/deployment occurred.

This is a reproducible synthetic acceptance pack with explicit unresolved quality
checks, not proof of full Assignment 18 real-market completion. See the
[traceability matrix](assignment_traceability.md) and [priorities](remaining_gaps_and_priorities.md).
