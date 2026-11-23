# Step 21 — main website and research integration

The [production integration guide](production_integration.md) is the current startup
reference. The production-mode submission now uses one ASGI origin for the built
site and APIs. The Step 21 development procedure and evidence below are historical.

November 21, 2026 (Asia/Yerevan). The main landing entry now contains the existing research dashboard; `/research-demo/` remains independent and supported. No real rental dataset was opened, hashed, imported or trained on. Operational acquisition remains DENY.

## Implementation and diagnosed errors

The old App estimate form posted directly to `http://127.0.0.1:8000/api/predict` or `/api/analyze-price`. Those legacy routes depend on a separate serialized model and different request/response schemas; starting the synthetic app on another port could not satisfy them. The old published statistics and map components also hardcoded port 8000.

The main page now reuses `SyntheticResearch` in embedded mode instead of maintaining an incompatible second estimate form. Existing research controllers, strict clients, nullable features/floor zero, provenance, intervals, statistics, risk, geometry, ontology, review, inventory and workflow components remain in use. Unsupported condition/asking-price controls from the legacy estimate form are not silently sent to the synthetic estimator. No fair-market accuracy or predatory/fraud verdict is introduced.

Main landing hero, brand, existing CSS and Leaflet map are retained. Hero language now explicitly describes synthetic analysis rather than verified real value. Section links navigate within one page, preserving panel state; one HY/EN/RU language owner feeds both map and embedded research. Fresh profiles default to Armenian; the existing saved-language preference still works. Embedded research avoids duplicate main/header/language controls and h1. Its standalone behavior remains unchanged. Scoped integration styles retain cards, wrapping, responsive navigation and focus access.

`RENTWISE_RESEARCH_TARGET` and `RENTWISE_LEGACY_TARGET` are separate explicit numeric-loopback origins. The research proxy matches only research routes; the legacy proxy matches only location/amenity paths. No fallback port, credentials, redirect following, public target or production activation is added. Research Host/Origin/peer and journal security checks remain intact; proxies do not rewrite Host to bypass them.

Published WSE/YerevanEstate statistics on the main page are explicitly blocked with a translated source/provenance status. They make no CSV endpoint request and do not borrow synthetic values. The existing PriceIndex component retains its nonembedded historical behavior, but is not a permission mechanism and must not be used on unapproved real files.

The separate `app.map_context:create_map_app` reuses the legacy static location router only. It has no model, CSV, database, acquisition or amenity-cache routes; a relative import makes that existing router compatible with either app package entry. Its metro/center coordinates and heuristic scores remain unverified reference context, not geographic valuation or travel distance. The original `app.main` is unchanged in behavior and is not required for the integrated demo. Legacy amenity datasets are not loaded; amenity requests against the restricted context service return 404 and existing map error states remain truthful. Leaflet pan/zoom/click handling and tiles are retained. Tiles and existing web fonts require external connectivity in an actual browser; no tile/font download occurred in verification.

## Exact macOS startup

From repository root, with the previously verified dependencies. Terminal 1:

```sh
cd /Users/vanesargsyan/Desktop/rentwise-yerevan
export RENTWISE_DEMO_DIR="$(mktemp -d /tmp/rentwise-defense.XXXXXX)"
export RENTWISE_SYNTHETIC_REVIEW_DB="$RENTWISE_DEMO_DIR/synthetic-review-demo.sqlite3"
export RENTWISE_SYNTHETIC_INVENTORY_DB="$RENTWISE_DEMO_DIR/synthetic-inventory-demo.sqlite3"
export RENTWISE_SYNTHETIC_WORKFLOW_DB="$RENTWISE_DEMO_DIR/synthetic-workflow-demo.sqlite3"
backend/venv/bin/python -B scripts/manage_synthetic_reviews.py --db "$RENTWISE_SYNTHETIC_REVIEW_DB" init
backend/venv/bin/python -B scripts/manage_synthetic_reviews.py --db "$RENTWISE_SYNTHETIC_REVIEW_DB" seed
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db "$RENTWISE_SYNTHETIC_INVENTORY_DB" init
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db "$RENTWISE_SYNTHETIC_INVENTORY_DB" seed
backend/venv/bin/python -B scripts/manage_synthetic_workflow.py init-journal --journal "$RENTWISE_SYNTHETIC_WORKFLOW_DB" --inventory-db "$RENTWISE_SYNTHETIC_INVENTORY_DB"
backend/venv/bin/python -B scripts/manage_synthetic_workflow.py run --journal "$RENTWISE_SYNTHETIC_WORKFLOW_DB" --inventory-db "$RENTWISE_SYNTHETIC_INVENTORY_DB" --period 2026-W45 --fixture positive --attempt-id synthetic-attempt-defense-45 --at 2026-12-10T12:00:00Z
PYTHONPATH=backend backend/venv/bin/python -B -m uvicorn app.research:create_research_app --factory --host 127.0.0.1 --port 8001
```

The December clock is explicitly synthetic. No scheduler is activated. Terminal 2:

```sh
cd /Users/vanesargsyan/Desktop/rentwise-yerevan
PYTHONPATH=backend backend/venv/bin/python -B -m uvicorn app.map_context:create_map_app --factory --host 127.0.0.1 --port 8002
```

Terminal 3:

```sh
cd /Users/vanesargsyan/Desktop/rentwise-yerevan
RENTWISE_RESEARCH_TARGET=http://127.0.0.1:8001 RENTWISE_LEGACY_TARGET=http://127.0.0.1:8002 npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open **http://127.0.0.1:5173/**. The isolated page is **http://127.0.0.1:5173/research-demo/**. No public server, model artifact or real CSV is needed. Stop each foreground process with Ctrl-C. If a port is occupied, change the matching explicit target deliberately; never point at an arbitrary service. Never enable the full legacy data endpoints to hide missing-data status.

## Verification scope

New frontend checks cover separate proxy origins, denied unsafe/default/production targets, map-client allowlisting, embedded multilingual markup, navigation targets, preserved standalone HY UI, compiled main map/research inclusion and compiled isolated research exclusion. Existing core workflow/controller tests remain intact. New backend tests cover the restricted map router's no-dataset I/O, missing forbidden routes and numeric validation. The handoff builder includes legacyProxy.js so future source archives keep the new config dependency.

Actual loopback HTTP checks used three separate services (18291 research, 18292 map context, 18293 Vite): root/transformed App and isolated entry 200; synthetic estimate, statistics, risk, ontology and persistent lists 200; invalid estimate 422; cross-origin journal read 403; map context 200; unavailable amenities 404. They used new temporary synthetic journals. All processes were stopped. This verifies routing, not mounted React interaction, tiles, translation glyphs, visual layout, keyboard or screen-reader acceptance. No manual browser acceptance is claimed.

The Step 19 archive is a historical artifact and was not overwritten. Rebuild/review a new source-only handoff before distributing these changes. Public deployment, production research serving, real-data permissions, verified geographic accuracy, live scheduling and real-world model validity remain outside scope.

Final verification: **986/986 backend tests**, **262/262 frontend tests** (14 new
integration checks), production build passed. Three new map-context backend cases
pass, and existing research/journal/security tests remain included. Lint exits 0 with
10 existing map/index warnings. No test was skipped. Evidence and exact file hashes
are recorded in `evidence/step21/`. Remaining defense action: run mounted-browser
HY/EN/RU, map and keyboard/responsive acceptance when a browser connection is available.
