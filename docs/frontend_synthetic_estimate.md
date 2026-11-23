# Frontend Step 2 — isolated synthetic estimation

The opt-in entry is **`/research-demo/`**. It has its own HTML, React entry,
component, system-font stylesheet, translations and research client. The existing
`/` application, `App.jsx`, map, published indexes and legacy APIs are unchanged.
No new dependencies were installed. No development or HTTP server was started.

## Manual development (explicit local actions)

From the repository root, start only the isolated research factory in one terminal:

```sh
backend/venv/bin/python -B -m uvicorn backend.app.research:create_research_app --factory --host 127.0.0.1 --port 8001 --no-access-log
```

In another terminal:

```sh
RENTWISE_RESEARCH_TARGET=http://127.0.0.1:8001 npm --prefix frontend run dev -- --port 5173 --strictPort
```

Then manually open `http://127.0.0.1:5173/research-demo/`. Do not open the legacy
root page as part of synthetic-only verification: it deliberately retains its old
map and published-data integrations. The commands above are instructions only;
implementation/test verification did not start these servers.

The target is mandatory and has no default. `researchProxy.js` accepts only HTTP
origins with an explicit port and literal loopback IP (`127.0.0.1` or `[::1]`). It
rejects DNS aliases, credentials, paths, queries and fragments. Only the anchored
`/api/research/synthetic/` prefix is proxied. WebSockets and upstream redirect
following are disabled. The client requests only `/estimate`, refuses redirects,
omits credentials/referrers, and never falls back to a legacy endpoint.

Research proxy configuration is ignored during builds and in production mode.
The built demo is disabled and cannot submit, even if a target was supplied during
the build. No production transport, hosting or CORS change was added. The frontend
never receives the configured server origin in its client environment. Existing
research-app CORS is unchanged; the development proxy provides same-origin access.

## Form and request contract

The selector displays HY/EN/RU names and submits canonical Armenian identifiers
for all 12 districts. Backend normalization accepts Armenian/Russian district
values, not the old form's English values. The request adapter allowlists exactly:

```json
{
  "district": "Արաբկիր",
  "area_sqm": 60,
  "rooms": 2,
  "floor": 0,
  "total_floors": 9
}
```

Area must be finite and 15–350 sqm. Optional rooms are integer 1–10; floor is
integer 0–40; total floors are integer 1–40. Floor cannot exceed total floors when
both are present. Empty optional values become explicit nulls, never zero. Floor
0 remains valid. No condition, asking rent, coordinates, observation IDs or
invented authorization metadata are submitted. Unsupported form properties never
enter the request body. Custom validation avoids untranslated browser messages.

Every submission has an AbortController and generation number. Editing a field,
a subsequent request or unmount cancels obsolete work. Generation checks prevent
late responses/errors from replacing newer state even if a transport ignores the
abort signal. Existing results clear when inputs change. Language switching only
changes presentation and does not issue an API request.

## Response safety and localization

The adapter checks the full expected response structure. It rejects missing or
extra fields, legacy prediction shapes, unsupported model/schema/generator
versions, wrong provenance, nonpositive/nonfinite prices, wrong currency,
verified-market/uncertainty claims and missing-feature metadata inconsistent with
submitted nulls. Supported versions are the inspected backend's model
`synthetic-research-1.0.0`, feature schema `1.0.0`, generator `1.0.0`; future contract
changes require an explicit adapter review. No raw server response is rendered.
HTTP 422, 503, other HTTP failures, malformed responses and network failures map
to translated categories without echoing body values or server exceptions.

Results display localized AMD monthly rent, selected model, model/schema versions,
missing features, unavailable uncertainty and synthetic provenance. They omit
observation/authorization IDs and evaluation metrics. Model names are translated;
version identifiers stay literal technical metadata. All new translation keys
have HY/EN/RU parity. Armenian is the initial language in HTML and React; switching
updates document language/title. New localization is isolated from legacy resources.

The endpoint actually returns `verified_fair_market_rent=false`,
`coordinate_based_valuation_supported=false`, `uncertainty_available=false`, and
synthetic input/training provenance. These are validated. It does **not** return:

- `operational_authorization`
- `real_data_eligible`
- `coordinate_valuation_enabled`

No values for those absent keys are fabricated or attached to a backend response.
The persistent translated safety panel states the frontend demonstration policy:
operational authorization, real-data eligibility and coordinate valuation remain
disabled. The panel explicitly distinguishes this policy from server-returned
flags. It does not claim to verify real permission. There is no feature allowing
those restrictions to be enabled.

An in-process request with the example payload returned **220,017.95 AMD**, linear
regression, no missing features, and unavailable uncertainty. This is an invented
research estimate, not verified rent or a measure of real-world accuracy. Different
supported numerical library versions may change predictions.

## Verification results and limitations

- **30/30 frontend tests passed** using Node's built-in runner and existing React,
  ReactDOM and Vite tooling; no test dependency installation was needed.
- Tests cover request/response contracts, floors/nulls, bounds, districts,
  unsupported fields, safe error mapping, cancellation, stale responses,
  disposal, translations, rendered markup and safety labels.
- An in-memory Vite build test traverses the compiled research entry's imported
  chunks: no legacy app/map/index modules or other API routes. Its HTML/CSS contain
  no external fonts, tile URLs or remote resources. Mock fetch tests admit only
  the relative synthetic estimate URL.
- Frontend build passed, emitting separate main/research entries. The default
  application is still built as before; its legacy dependencies are not loaded
  by the research entry.
- Frontend lint exited successfully with **10 existing warnings** in untouched
  `ApartmentMap.jsx` and `PriceIndex.jsx`; none in the new code.
- **20/20 existing synthetic research API tests passed**, plus an in-process actual
  payload probe with database, dataset-file, network and serialized-model access
  blocked. No project databases or real datasets were accessed.

Tests exercise pure request lifecycle logic and React server-rendered markup; they
are not a real-browser DOM, keyboard or visual-layout verification. Responsive CSS
is implemented at 800px and 480px breakpoints, but a manual browser/responsive
acceptance pass remains for an explicitly started local session. No HTTP server,
real browser or production deployment was used in this step. The full 565-test
backend suite was not rerun: relevant unchanged API contract tests were selected.

Safe offline verification from repository root:

```sh
npm --prefix frontend test
```

Other checks:

```sh
npm --prefix frontend run lint
npm --prefix frontend run build
backend/venv/bin/python -B -m unittest backend.tests.test_synthetic_research_api -q
```

No statistics, risk indicators, asking-price comparison, geographic valuation,
real-data integration, backend production change or next frontend phase is added.
Real-data authorization and verified geography remain external blockers.
