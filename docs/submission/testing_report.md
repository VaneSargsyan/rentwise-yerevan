# Step 18 reproducible verification

November 21, 2026, Asia/Yerevan. Tests use the installed environment; fresh installation is NOT VERIFIED. Full logs, environment and file hashes are in evidence/. Counts below overlap: targeted/concurrency/RDF runs are not additional unique backend cases.

| Exact command (repository root) | Result |
| --- | --- |
| `backend/venv/bin/python -B scripts/run_offline_tests.py --suite all` | 980 tests, 0 failures/errors/skips |
| `npm --prefix frontend test` | 248 tests, 0 failed/cancelled/skipped |
| `backend/venv/bin/python -B -m unittest backend.tests.test_operational_authorization backend.tests.test_acquisition_authorization backend.tests.test_permission_enforcement` | 86 tests passed |
| `backend/venv/bin/python -B scripts/run_offline_tests.py --suite concurrency` | 40 executions: two existing concurrency cases repeated 20 times; 0 failures/errors/skips |
| `backend/venv/bin/python -B -m unittest backend.tests.test_rental_ontology backend.tests.test_rental_queries` | 32 tests passed; RDFLib/Pyparsing deprecation warnings |
| `npm --prefix frontend run build -- --outDir /tmp/rentwise-step18-build` | Passed; both legacy and research entries compiled; out-of-root output notice |
| `npm --prefix frontend run lint` | Exit 0; 10 existing warnings in ApartmentMap.jsx and PriceIndex.jsx |

Full backend discovery includes ML/grouped evaluation/conformal intervals, ingestion/authorization, preparation/privacy, geographic geometry/evidence, RDF/authorized SPARQL, statistics/outliers/risk, real-format CSV fixtures, review/inventory/weekly workflow and five ASGI/CLI acceptance cases. No test was skipped to obtain a passing result. Protected ingestion DB paths are redirected by run_offline_tests.py to a fresh temporary synthetic stand-in. Existing reference-reading regression tests retain earlier authorization; the real incoming WSE CSV is never used.

## Runbook smoke and failures investigated

Seven explicit CLI operations from demo_scenarios.md were executed in a fresh temporary directory: review init/seed, inventory init/seed, workflow journal init, week-45 positive preview/run. All exited 0; the directory was removed. No server, browser, scheduler or project DB was started/opened.

Two rehearsal command errors were corrected without application changes: resolving the venv interpreter symlink selected system Python and failed to find Pydantic; use backend/venv/bin/python directly. Week 44's capture predates the inventory seed and is safely refused (exit 2); week 45 is valid and documented. Neither is a newly introduced product regression. The rejected week-44 run is retained in evidence/demo-rejected.log. No application code fixes were needed.

RDF standalone verifier CLI was not separately run; existing ontology/query tests perform artifact/structure/serialization checks under the already approved reference-read test scope. ML evaluations were executed by full regression on generated data only. No real-data performance metrics are inferred.

## Explicitly not run

Fresh dependency install/clean checkout, mounted-browser/viewport/keyboard/screen-reader acceptance, public server/deployment, external metadata requests, real WSE content/hash/schema validation, real model training or project DB migrations/access. Their nonexecution is a limitation, not a passing test. No executable approval package was created or filled with publication dates.
