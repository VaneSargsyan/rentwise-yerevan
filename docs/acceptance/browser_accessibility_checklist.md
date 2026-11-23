# Browser and accessibility acceptance

## Remediation Step 5 — supported unified submission

Use a fresh temporary synthetic review, inventory, and workflow journal for every
browser run. Follow the [submission startup guide](../submission/production_integration.md)
to seed the journals and build the frontend. Populate workflow history with one
manual `positive` weekly fixture. Start the unified app on numeric loopback using
`--no-proxy-headers`. The browser suite updates one synthetic review, so do not run
it against a journal you intend to preserve.

Run the acceptance harness with a locally installed Playwright package and Chromium:

```sh
RENTWISE_BROWSER_ORIGIN=http://127.0.0.1:8080 \
RENTWISE_BROWSER_OUTPUT=/tmp/rentwise-browser-evidence \
node frontend/tests/browser-acceptance.mjs
```

Set `RENTWISE_PLAYWRIGHT_MODULE` to the browser test runtime's absolute JavaScript
entry if the package is installed outside the project. Set
`RENTWISE_CHROMIUM_EXECUTABLE` if the installed Chromium differs from Playwright's
default. These overrides were used for the local Step 5 run. The harness blocks
external requests, delays responses from the local estimate endpoint for the
loading check, and stalls one local amenity request for the timeout check. It uses
the actual backend for successful inference, map data and review writes. The
harness emits a machine-readable result matrix plus homepage and map PNGs for
desktop, tablet and mobile.

Browser checks cover mounted locales, keyboard focus and tab navigation, labelled
coordinate controls, live status markup, measured text contrast and reduced-motion
behavior. Actual assistive-technology output, online basemap tiles and external
fonts still need separate verification. Verified amenity coverage is unavailable
in the current submission.

## Historical browser availability check

The following section records the earlier checkpoint before the Step 5 Chromium
run.

## Actual availability check

The Browser skill was read and its supported connection path attempted for the local
research page. Result: **“No browser is available.”** Supported troubleshooting was
read; one discovery call returned **`[]`**. No browser was installed/downloaded,
no unrelated browser-control workaround was used, and no local public server was
started. Evidence: `evidence/browser_availability.txt`.

Therefore actual 375/768/1440px layout, mounted HY/EN/RU switching, keyboard traversal,
focus visibility, browser error states, screen-reader output and browser screenshots
are **NOT VERIFIED**. No screenshot is supplied. Screen-reader testing is independently
unavailable and remains NOT VERIFIED even if a future browser test passes.

## Evidence that does exist

- `frontend/tests/acceptance.test.mjs` renders all eight panels together with Armenian
  defaults and checks unique IDs/label/ARIA references. Controllers exercise mocked
  response transports; this is not a mounted browser.
- Existing per-panel tests render HY/EN/RU labels and actual React element callbacks;
  integration tests cover invalid forms, loading/errors/cancellation and strict
  response adapters. Build isolation excludes legacy maps/fonts/external routes.
- `frontend/src/research/research.css` contains responsive grids, skip-link/focus
  styles, overflow wrapping and native-control sizes. Source presence is not proof
  of rendered layout, contrast or keyboard/screen-reader usability.
- The page is one stacked research page with eight named panels, not a tab/navigation
  application. Panel selection controls affect only their own dataset/result.

## Safe manual setup (operator only, no runtime DB reuse)

From repository root, create a fresh temporary directory and explicitly configure
**all three** research stores. Do not use existing project runtime databases.

```sh
acceptance_tmp=$(mktemp -d /tmp/rentwise-browser-acceptance.XXXXXX)
export RENTWISE_SYNTHETIC_REVIEW_DB="$acceptance_tmp/synthetic-review-browser.sqlite3"
export RENTWISE_SYNTHETIC_INVENTORY_DB="$acceptance_tmp/synthetic-inventory-browser.sqlite3"
export RENTWISE_SYNTHETIC_WORKFLOW_DB="$acceptance_tmp/synthetic-workflow-browser.sqlite3"
backend/venv/bin/python -B scripts/manage_synthetic_reviews.py --db "$RENTWISE_SYNTHETIC_REVIEW_DB" init
backend/venv/bin/python -B scripts/manage_synthetic_reviews.py --db "$RENTWISE_SYNTHETIC_REVIEW_DB" seed
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db "$RENTWISE_SYNTHETIC_INVENTORY_DB" init
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db "$RENTWISE_SYNTHETIC_INVENTORY_DB" seed
backend/venv/bin/python -B scripts/manage_synthetic_workflow.py init-journal --journal "$RENTWISE_SYNTHETIC_WORKFLOW_DB" --inventory-db "$RENTWISE_SYNTHETIC_INVENTORY_DB"
backend/venv/bin/python -B scripts/manage_synthetic_workflow.py run --journal "$RENTWISE_SYNTHETIC_WORKFLOW_DB" --inventory-db "$RENTWISE_SYNTHETIC_INVENTORY_DB" --period 2026-W45 --fixture positive --attempt-id synthetic-attempt-browser --at 2026-12-10T12:00:00Z
backend/venv/bin/python -B -m uvicorn backend.app.research:create_research_app --factory --host 127.0.0.1 --port 8001 --no-access-log
```

The December timestamp is an injected synthetic clock. These instructions were not
executed as a browser/server session during Step 11. In a second terminal:

```sh
cd frontend
RENTWISE_RESEARCH_TARGET=http://127.0.0.1:8001 npm run dev -- --host 127.0.0.1
```

Use the displayed **numeric loopback** URL ending `/research-demo/`. Do not visit the
legacy root page (it can request external tiles/fonts). Do not bind to `0.0.0.0`,
use a public proxy, download dependencies, or enable external data. Stop both foreground
servers when done and retain/remove only the newly created temporary directory through
your normal local process. Do not reset project stores. Review mutations in this
manual session are allowed only in this explicit temporary synthetic store.

## Manual checklist — every item currently NOT VERIFIED

Record tester/date, actual browser/OS version, viewport, language, result, and evidence
filename for each row. Do not replace status with PASS without executing the action.

| Check | Procedure / pass criterion | Current result |
| --- | --- | --- |
| 375px mobile | Test e.g. 375×812 in HY/EN/RU; all eight panels readable; no clipped labels, IDs, notes, history or horizontal overflow | NOT VERIFIED |
| 768px tablet | Test e.g. 768×1024; controls and grids remain operable; no overlapping content | NOT VERIFIED |
| 1440px desktop | Test e.g. 1440×900; all eight panels and provenance/warnings visible and readable | NOT VERIFIED |
| Initial language | Fresh research page is Armenian; browser document language/title match | NOT VERIFIED |
| EN/RU switching | Switch after loading every panel and while editing a demo note; preserve data/selection/note and translate labels without changing IDs | NOT VERIFIED |
| Keyboard entry | Tab to skip link, activate it, traverse language/buttons/forms with visible focus; no trap | NOT VERIFIED |
| Estimate validation | Floor 0 valid; blank floor missing; invalid/zero area gives associated error and sensible focus | NOT VERIFIED |
| Statistics/risk/ontology | Load, select/filter, inspect exclusions/evidence and hypotheses; no fraud/accuracy claim | NOT VERIFIED |
| Review lifecycle | Select, start review, try blank close note, then close with synthetic text; confirmation/history accessible; illegal transition rejected | NOT VERIFIED |
| Inventory | Filter/select; last seen/provenance/history readable; no mutation or cleanup button | NOT VERIFIED |
| Weekly history | Select/filter; period versus observation/attempt time clear; no run/retry/reconcile button | NOT VERIFIED |
| Loading/empty/error | Use an empty temporary store and stop/restart only local API; truthful statuses, recovery, no fabricated records | NOT VERIFIED |
| Responsive focus | Keyboard controls remain visible at zoom and narrow width, including review note validation | NOT VERIFIED |
| Color/contrast | Status text does not rely on color; measure text/focus contrast using available tools | NOT VERIFIED |
| Screen reader | Named browser+screen-reader run: labels, headings, statuses/errors, table/list order and confirmation announcements | NOT VERIFIED |
| Network isolation | Inspect app request log: only explicit loopback assets/APIs; no tiles/fonts/source requests | NOT VERIFIED |

Browser acceptance must remain a separate evidence category from the passing ASGI,
controller, SSR and build tests. No accessibility compliance certification is claimed.
