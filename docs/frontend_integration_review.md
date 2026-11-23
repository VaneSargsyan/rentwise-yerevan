# Frontend Step 6 — integration, accessibility and UI review

## Initial findings (recorded before code changes)

Inspected the four research components, strict adapters, shared client, controllers,
translations, scoped CSS, dedicated Vite entry/proxy, existing tests, backend
contracts and Step 2–5 implementation documentation.

1. Independent component controllers and fixed request allowlists already exist.
   No observed coupling requires a dataset/model refactor. Strict response and
   operational-safety checks must remain unchanged.
2. Estimate/coordinate inputs identify invalid values but do not associate them
   with the corresponding error message. Validation focus is not managed.
3. An unsuccessful form request clears its price but leaves the initial empty
   prompt in the result area; a clearer failure state is needed.
4. The long page lacks a skip-to-main link and an explicitly named estimator
   region. Heading order is otherwise largely consistent.
5. Long district options, Armenian/Russian labels and evidence values need
   intrinsic-width/wrapping safeguards. Some language/reload controls are below
   a comfortable 44px touch target. Input borders merit contrast improvement.
6. Existing tests exercise individual controllers, adapters and server-rendered
   components. They do not fully exercise four concurrent controllers through
   the same real frontend API adapter or inspect whole-page accessibility IDs.
7. A client/context change can retain old report state when the replacement
   transport is disabled. The normal fixed client does not trigger this, but
   lifecycle hardening should clear it and hide unavailable results.
8. Translation keys have parity, but coordinate validation copy omits the
   floor-versus-total-floor constraint. Technical metadata and synthetic
   disclaimers must retain their meaning.
9. Browser bootstrap/selection reported “No browser is available”; supported
   troubleshooting then returned an empty browser list. No browser installation
   or download was attempted. Live viewport, keyboard and screen-reader checks
   are unavailable in this session.
10. Backend discovery includes legacy price-index tests beyond the established
    565-test baseline. Their fixtures target calculated listing statistics while
    the legacy service now reads a published-index schema. Verify and report this
    separately; do not modify unrelated backend code.

Implementation and final verification results follow below when complete.

## Implemented changes

Changed only these Step 6 files (the workspace contains other pre-existing,
partially untracked work):

- `frontend/src/components/SyntheticResearch.jsx`
- `frontend/src/components/SyntheticDistrictStatistics.jsx`
- `frontend/src/components/SyntheticRiskIndicators.jsx`
- `frontend/src/components/SyntheticCoordinateValuation.jsx`
- `frontend/src/research/translations.js`
- `frontend/src/research/research.css`
- Created `frontend/src/research/formAccessibility.js`
- Created `frontend/tests/integration.test.mjs`
- Created this document.

No backend contracts, API adapters, proxy rules, legacy modules, models or
geographic presets were changed. No dependencies were installed.

### Integration and isolation

All four controllers now have shared-client integration coverage using a
mocked HTTP transport and the real strict request/response adapters. Tests cover
independent concurrent success, one malformed response with isolated recovery,
editing cancellation, disposal with late responses, and all eight coordinate
presets. Existing tests retain per-controller stale-response checks and
four-false-flag enforcement. Estimate, statistics, risk and coordinate cohorts
remain separate; there is no cross-panel calculation or selection sharing.

Client replacement disposes the captured controller, resets form request state,
and clears reports when transport is unavailable. Unavailable transport hides
previous results. Form failures now describe the absence of a current result.
No adapter acceptance criteria or backend safety flags were relaxed.

Existing compiled-bundle tests inspect the Vite research dependency graph and
its four fixed synthetic endpoint strings. Legacy routes, maps, external fonts
and tile services remain absent from that graph. Transport remains explicit,
same-origin, credential-free, no-store and redirect-refusing. No live HTTP
requests were made during frontend testing.

### Accessibility, layout and localization

Added a keyboard skip link, named estimator form/region, associated error/hint
IDs, `aria-invalid` for affected fields, and validation focus to the first
available supported control. Required area and optional fields are identified
in text; floor zero remains a valid value. Reduced whole-report live regions to
short selection announcements for statistics/risk; loading and errors retain
status/alert semantics. Existing charts retain textual values and explanations.
No result or warning depends on color alone.

Scoped CSS adds intrinsic-width-safe grid tracks, wrapping for long text,
minimum-width guards for inputs/selects/forms and 44px language/retry/chart
controls. Strengthened input borders. Numeric contrast tests check primary
muted text, primary action text, input borders and focus outlines against their
specified backgrounds; this is not a complete rendered contrast audit.

HY remains the initial language. Added matching HY/EN/RU keys for navigation,
required fields, selection announcements and failed-result states. Clarified
floor consistency in coordinate validation copy in all three languages. Existing
localized money/number/unit formatting and technical safety text remain intact.
New tests render all four report views in each language using the same data;
no extra requests or data mutation occurs during this rendering. Actual mounted
language-button interaction still requires browser verification.

## Verification results

- Frontend: **148/148 passed**, preserving all 129 existing tests and adding 19.
- Production build: **passed**; both legacy and research entries built.
- Lint: **passed with 10 existing warnings**, confined to `ApartmentMap.jsx`
  and `PriceIndex.jsx`; no new warnings.
- Relevant backend API/coordinate contracts: **61/61 passed**.
- Complete backend inventory: **575 tests executed, 571 passed, 4 errors**,
  no failures or skips. This includes the established 565 regression tests,
  which passed, plus 10 older legacy tests outside that baseline.
- The four errors are `TestPriceIndex.test_empty_dataset`,
  `test_invalid_values`, `test_single_listing`, `test_valid_statistics` in
  `backend/tests/test_price_index.py`. These fixtures use listing-statistic
  columns while the unchanged legacy service requires published-index columns
  (`apartment_type`, `data_type`, `reference_date`, `rent_amd_month`, `source`).
  They are an existing contract mismatch, not repaired in this scoped step.

The full backend runner loaded the 28 `test_*.py` modules explicitly because
`unittest.discover` rejects the namespace test directory. For the ingestion test
that normally snapshots the production path, both its imported `DB_PATH` and the
repository `DB_PATH` were redirected to a temporary synthetic SQLite fixture.
All other fixture databases remained temporary. Existing regression-only reads
of checked-in geographic reference files used the previously approved exception.
No project database, real rental dataset or serialized ML artifact was accessed.

## Browser verification and remaining limitations

Browser skill bootstrap reported **No browser is available**; its supported
troubleshooting returned an empty browser list. No browser was downloaded or
installed. No viewport screenshots, actual keyboard/screen-reader sessions,
mounted DOM interactions or visual checks were performed. The responsive review
is source-level only: all five requested widths **320, 375, 768, 1024, 1440px**
remain pending actual browser verification. CSS and server rendering tests do
not establish actual overflow-free layout or assistive technology compatibility.
No accessibility conformance certification is claimed.

Remaining issues: the four unrelated backend legacy errors above; pending
browser checks; native dropdown behavior and long translated text need visual
review. Synthetic results establish no real-world accuracy, geographic approval
or real-data authorization. This step is suitable for a synthetic demonstration
pending manual UI review, not production or real-data deployment.

## Exact manual verification commands

Run from the repository root in separate terminals:

```sh
backend/venv/bin/python -B -m uvicorn backend.app.research:create_research_app --factory --host 127.0.0.1 --port 8001 --no-access-log
```

```sh
RENTWISE_RESEARCH_TARGET=http://127.0.0.1:8001 npm --prefix frontend run dev -- --port 5173 --strictPort
```

Open `http://127.0.0.1:5173/research-demo/` locally. Do not use the legacy app
or configure a non-loopback backend.

1. At each width 320/375/768/1024/1440px, check all four panels, footer, long
   HY/RU text, evidence cards, native selects, comparison bars and buttons for
   horizontal overflow, clipping and readable alignment. Also test 200% zoom.
2. Tab from the skip link through language controls, form fields, summaries,
   chart buttons, selectors and retries; verify visible focus and no keyboard
   trap. Trigger invalid area/floors and check focus plus error associations.
3. With a screen reader, check headings, form labels, loading status, errors,
   selected district/example announcements and textual chart alternatives.
4. Enter distinct values and selections in all panels. Switch HY/EN/RU and
   confirm values, selections and displayed data persist without new requests.
5. Exercise all eight existing coordinate presets. Boundary/hole/outside/
   missing-provenance outcomes must show no fabricated valuation. Change inputs
   after success and confirm the old price disappears. Inspect all four false
   operational flags in responses; no real authorization is implied.
6. Simulate slow/failed/malformed responses in browser developer tools. Confirm
   independent recovery, stale-response rejection and cancellation. Check the
   Network panel uses only the four fixed research routes with no maps/fonts,
   trackers or other external resources.

Safe offline automated checks:

```sh
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend run lint
backend/venv/bin/python -B -m unittest backend.tests.test_synthetic_research_api backend.tests.test_coordinate_valuation
```

Stop at Frontend Step 6. No next-phase implementation, real-data connection,
map integration or deployment is authorized by these results.
