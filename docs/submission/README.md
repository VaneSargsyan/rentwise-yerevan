# RentWise Yerevan — university submission candidate

**Current submission entry** — use the [production integration guide](production_integration.md)
to build and serve the main website at `/` through one loopback ASGI application.
The isolated `/research-demo/` remains available on that origin. The guide also
documents the development services on ports 5173, 8001, and 8002.

**Step 19 update:** a source-only archive, clean dependency installation and loopback startup are now verified on macOS. See [clean_install.md](clean_install.md), [handoff_manifest.md](handoff_manifest.md) and [step19_verification.md](step19_verification.md). Earlier Step 18 statements below about no clean install/archive describe that historical checkpoint and are superseded by Step 19 evidence; real-market and browser limits remain.

Assignment 18 (S5): Algorithmic Rental Housing Market Fair-Price Estimator.
Assessment November 21, 2026, Asia/Yerevan; target **December 1, 2026**.
Methodology: Hybrid Project Management — staged evidence/approval gates with small tested increments and a risk-prioritized backlog. This is the implemented workflow interpretation, not proof of external university process approval.

The problem is to examine long-term apartment rental asking prices, neighborhood differences and explainable review signals while preserving provenance and distinguishing research estimates from fair-market valuations. The implemented safe demonstration uses invented data. **The full real-market assignment is not complete and the project is not an approved production valuation service.**

Start with [requirements_traceability.md](requirements_traceability.md), [architecture.md](architecture.md), [testing_report.md](testing_report.md), [data_sources_and_permissions.md](data_sources_and_permissions.md), [limitations.md](limitations.md), [demo_scenarios.md](demo_scenarios.md) and [december_1_action_plan.md](december_1_action_plan.md).

## Installation boundary

Run commands from the repository root. Current verification uses the existing backend virtual environment and frontend dependencies; **no clean install or network dependency acquisition was performed**. Tested versions are recorded in evidence/environment.json. Python requirements are pinned in backend/requirements.txt; frontend/package-lock.json controls Node dependencies. Avoid resolving the venv Python symlink into a system interpreter, which loses venv packages.

A new authorized environment needs Python compatible with the pinned stack, Node compatible with the checked-in Vite release, and npm. Proposed clean install (requires approved package access; NOT rehearsed here):

```sh
python3 -m venv backend/venv
backend/venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
```

For offline installation, pre-provision an approved complete wheelhouse and npm cache; their existence/completeness is not established. Do not copy a venv between machines, install untrusted model artifacts, use real datasets to fill missing demo dependencies, or run legacy import/setup commands against project DBs.

## Installed-environment verification

```sh
backend/venv/bin/python -B scripts/run_offline_tests.py --suite all
npm --prefix frontend test
```

See [demo_scenarios.md](demo_scenarios.md) for explicit temporary-store initialization and loopback startup. The startup does not connect to the legacy main app or real listings. Backend model initialization is cached per research lifecycle; no per-request training or serialized-model load.

## Handoff scope

These source documents and hashed evidence form a **submission candidate**, not a packaged release. No ZIP, commit, deployment or source publication was created. Review the large pre-existing dirty/untracked tree before selecting files. Exclude venv/node_modules, credentials, personal correspondence, data/incoming, real raw/processed data, runtime SQLite journals, serialized models and build outputs. Include only explicitly reviewed synthetic fixtures, ontology/reference code and necessary checked-in references with their unverified labels. Filename-based exclusions alone are not a rights/privacy review.

R36 is PARTIAL, not COMPLETE. Instructor acceptance of the restricted synthetic scope, clean-room installation, mounted-browser demonstration and real-data prerequisites remain open.
