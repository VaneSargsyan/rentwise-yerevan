# RentWise submission startup

Run the commands from the repository root. The supported submission is the built site
served by `app.submission:create_submission_app` over HTTP on numeric loopback. Open
`/` for the integrated site or `/research-demo/` for the isolated research page.

## Dependencies and synthetic journals

For a clean source handoff, run `bash scripts/bootstrap_submission.sh` using the Python
and Node versions supported by that script. An existing working `backend/venv` and
`frontend/node_modules` can be reused.

Initialize the synthetic stores in the shell that will start the production server
or the development research service:

```sh
export RENTWISE_DEMO_DIR="$(mktemp -d /tmp/rentwise-submission.XXXXXX)"
export RENTWISE_SYNTHETIC_REVIEW_DB="$RENTWISE_DEMO_DIR/synthetic-review-demo.sqlite3"
export RENTWISE_SYNTHETIC_INVENTORY_DB="$RENTWISE_DEMO_DIR/synthetic-inventory-demo.sqlite3"
export RENTWISE_SYNTHETIC_WORKFLOW_DB="$RENTWISE_DEMO_DIR/synthetic-workflow-demo.sqlite3"
backend/venv/bin/python -B scripts/manage_synthetic_reviews.py --db "$RENTWISE_SYNTHETIC_REVIEW_DB" init
backend/venv/bin/python -B scripts/manage_synthetic_reviews.py --db "$RENTWISE_SYNTHETIC_REVIEW_DB" seed
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db "$RENTWISE_SYNTHETIC_INVENTORY_DB" init
backend/venv/bin/python -B scripts/manage_synthetic_inventory.py --db "$RENTWISE_SYNTHETIC_INVENTORY_DB" seed
backend/venv/bin/python -B scripts/manage_synthetic_workflow.py init-journal --journal "$RENTWISE_SYNTHETIC_WORKFLOW_DB" --inventory-db "$RENTWISE_SYNTHETIC_INVENTORY_DB"
```

To populate the dashboard's workflow history, run the existing synthetic fixture once:

```sh
backend/venv/bin/python -B scripts/manage_synthetic_workflow.py run \
  --journal "$RENTWISE_SYNTHETIC_WORKFLOW_DB" --inventory-db "$RENTWISE_SYNTHETIC_INVENTORY_DB" \
  --period 2026-W45 --fixture positive --attempt-id synthetic-attempt-demo \
  --at 2026-12-10T12:00:00Z
```

The December timestamp is the synthetic fixture clock.
The [demo scenarios](demo_scenarios.md) describe additional manual fixture runs. The application does not initialize databases or start
a scheduler. Uninitialized journal endpoints return HTTP 503.

## Production-mode submission

```sh
npm --prefix frontend run build
export RENTWISE_FRONTEND_DIST="$PWD/frontend/dist"
PYTHONPATH=backend backend/venv/bin/python -B -m uvicorn app.submission:create_submission_app --factory --host 127.0.0.1 --port 8080 --no-proxy-headers
```

Open `http://127.0.0.1:8080/`. The port can be changed with Uvicorn's `--port`
option. Set `RENTWISE_FRONTEND_DIST` to the actual Vite output directory if using
`--outDir`. Supply only trusted generated build output in that directory. The server
validates both HTML entry points and the assets directory on startup, and serves
explicit HTML and icon paths plus `/assets/*`.

| Browser route | Server handler |
| --- | --- |
| `/api/research/synthetic/*` | Existing research app with its full lifespan and journal protections |
| `POST /api/location/analyze` | Static reference location router |
| `POST /api/amenities/{schools,kindergartens,pharmacies,universities}` | Typed status for one category |
| `POST /api/amenities/nearby` | One request for all four category statuses |
| Legacy data and model routes | HTTP 404 on the submission server |

Built clients use same-origin relative API URLs. No Vite proxy, separate backend
ports, hostname configuration in the browser, or cross-origin API access is required.
Unknown API URLs return JSON 404. The submission boundary checks the direct peer,
Host, Origin, and forwarded headers, and the existing review write checks still
apply. This is a local university submission with no public or shared-user deployment
configuration. Use the numeric loopback URL and disable Uvicorn proxy headers. OpenStreetMap tiles
require browser connectivity. The coordinate form and reference lookups still
work when basemap tiles fail.

## Development

Keep the synthetic-store exports in terminal 1:

```sh
PYTHONPATH=backend backend/venv/bin/python -B -m uvicorn app.research:create_research_app --factory --host 127.0.0.1 --port 8001
```

Terminal 2:

```sh
PYTHONPATH=backend backend/venv/bin/python -B -m uvicorn app.map_context:create_map_app --factory --host 127.0.0.1 --port 8002
```

Terminal 3:

```sh
RENTWISE_RESEARCH_TARGET=http://127.0.0.1:8001 RENTWISE_LEGACY_TARGET=http://127.0.0.1:8002 npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open `http://127.0.0.1:5173/`. The target variables apply to development and take
explicit numeric loopback HTTP origins. The legacy-named variable targets the
restricted reference-map app on 8002.

## Authorization and legacy boundaries

- The historical `app.main:app` serves only static map context and compatibility
  metadata. The published-index, prediction, and unfair-price routes are unmounted.
  Their historical router modules return HTTP 503 if mounted independently.
- Legacy commands that directly read or write rental CSVs, real-listing review
  files, or model artifacts exit with `DENY`. The direct-file cleaner is retired.
  Low-level aggregate parsing utilities require an explicit input path and are
  outside the serving path. Geographic extraction utilities are also outside
  the submission.
- Serialized models are outside the supported delivery path. The research app uses
  its in-memory synthetic estimators. Existing WSE authorization and exact-file
  controls still apply. Real listing collection and scheduling remain disabled.

## Map data and amenity responses

Both supported entry points use the same map routes. Send finite numeric
`latitude` and `longitude` as JSON. Invalid inputs produce a structured HTTP 422.
Location analysis returns `data_kind: static_reference`; metro and city-center
coordinates are unverified reference points.

Amenity responses use HTTP 200 for a processed lookup, with an independent
status for each category. `unavailable` means no verified coverage for the point
and radius, with `items: null`. `error` also has `items: null`, with a provider
failure or timeout reason. Only a provider-confirmed, fully covered search can
return `empty` with `items: []` or `success` with up to five verified matches
within 2 km, ordered by straight-line distance. These results include the
provider's source label. The map never counts an unavailable category as zero.

No verified amenity provider is configured in the checkout. Both supported
entry points return `unavailable` by default. Legacy OSM extracts, static
university reference points, and synthetic ontology examples are outside the
amenity lookup. Supplying a future provider requires explicit application
wiring, verified coverage, and separate source authorization. The provider
interface does not grant permission and no network collector is configured.
