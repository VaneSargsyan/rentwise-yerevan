# Step 19 clean bootstrap and startup

Verified November 21, 2026 (Asia/Yerevan), on **macOS arm64**, Python **3.9.6**, Node **20.20.0**, npm **9.9.4**. The portable bash/source commands target macOS/Linux; Linux execution and other Python minors were **not tested**. Vite, plugin-react and oxlint require Node `^20.19.0 || >=22.12.0`; this is now declared in package.json and the lockfile. Bootstrap intentionally requires Python 3.9 for this pinned handoff. Python 3.9 is an old baseline; migration/security maintenance remains future work.

## Archive installation

The archive is generated under `/tmp/rentwise-step19-handoff/rentwise-yerevan-source.tar.gz`; accompanying archive_receipt.json gives its SHA-256. It contains source, not a venv or node_modules. Extract into a fresh directory:

```sh
mkdir /tmp/rentwise-review
# Choose a new directory if it already exists; do not overwrite an unrelated tree.
tar -xzf /tmp/rentwise-step19-handoff/rentwise-yerevan-source.tar.gz -C /tmp/rentwise-review
cd /tmp/rentwise-review/rentwise-yerevan
bash scripts/bootstrap_submission.sh
backend/venv/bin/python -m pip check
backend/venv/bin/python -B scripts/run_offline_tests.py --suite all
npm --prefix frontend test
npm --prefix frontend run build
```

Bootstrap creates backend/venv, installs the pinned requirements from public PyPI, and runs `npm --prefix frontend ci --ignore-scripts --no-audit --no-fund`. It refuses pre-existing dependency directories. It installs dependencies only: no journals, servers, dataset retrieval, models or migrations. Source tar members are regular files; the builder checks membership and per-file hashes. Review HANDOFF_FILES.json and archive_receipt.json before use.

A full one-command bootstrap was executed successfully in a second newly extracted tree, independently of the working repository's dependencies. In the first extracted tree, sandbox DNS prevented pip; the same install command succeeded with approved package-network access. npm ci also succeeded offline from the existing package cache. No venv or node_modules was copied from the original project. Dependency network access is separate from operational source acquisition, which remains DENY.

For an incomplete install caused by network failure, review its log and resume explicitly with `backend/venv/bin/python -m pip install --index-url https://pypi.org/simple -r backend/requirements.txt`, then `npm --prefix frontend ci --ignore-scripts --no-audit --no-fund`. The script deliberately refuses an existing venv instead of silently replacing it. For fully offline installation, provision and approve a complete platform-specific wheelhouse and npm cache first; an independently distributable offline dependency bundle was not created.

## Isolated startup

Use [demo_scenarios.md](demo_scenarios.md) for explicit initialization/seeding of fresh temporary synthetic journals and the eight-panel demonstration. A pure estimate/statistics/risk/ontology startup needs no database initialization:

```sh
export RENTWISE_DEMO_DIR="$(mktemp -d /tmp/rentwise-clean-demo.XXXXXX)"
export RENTWISE_SYNTHETIC_REVIEW_DB="$RENTWISE_DEMO_DIR/synthetic-review-demo.sqlite3"
export RENTWISE_SYNTHETIC_INVENTORY_DB="$RENTWISE_DEMO_DIR/synthetic-inventory-demo.sqlite3"
export RENTWISE_SYNTHETIC_WORKFLOW_DB="$RENTWISE_DEMO_DIR/synthetic-workflow-demo.sqlite3"
PYTHONPATH=backend backend/venv/bin/python -B -m uvicorn app.research:create_research_app --factory --host 127.0.0.1 --port 8001
```

In a second shell, from the extracted repository root:

```sh
RENTWISE_RESEARCH_TARGET=http://127.0.0.1:8001 npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open `http://127.0.0.1:5173/research-demo/`; backend docs are at `http://127.0.0.1:8001/docs`. Missing journal panels correctly return 503 until their explicit synthetic initialization. Do not select the legacy main application to work around that. Research transport is development-only; a production build does not activate production serving. Stop servers with Ctrl-C.

The actual startup test used ports 18191/18192 to avoid conflicts; it verified backend/frontend HTTP and proxy responses, not a mounted browser or visual accessibility. The synthetic estimate for Avan, 65 m², rooms 2, floor 0/9 was 228546.91 AMD, with synthetic-only provenance and fair-market verification false. No real data or model artifact is required.

## Limits

The three owner-approved reference assets remain explicitly unverified and are used only for documented ontology/reference tests. No real rental dataset, WSE CSV, credential, local approval JSON, SQLite file, dependency directory or serialized model is bundled. The LibreSSL-linked macOS Python emits urllib3's existing NotOpenSSLWarning; RDFLib/Pyparsing emits existing deprecation warnings. Tests pass, but these are maintenance concerns. Dependency package installation worked for this host; no Linux, x86 or fully offline cache guarantee is claimed.
