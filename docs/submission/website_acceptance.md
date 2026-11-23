# Step 20 — website and accessibility acceptance

Assessment date: November 21, 2026 (Asia/Yerevan). Written university report and live defense website are distinct deliverables. **Mounted-browser acceptance is NOT VERIFIED; no visual/accessibility completion claim is made.**

## Environment and browser availability

Verified Step 19 isolated macOS arm64 source tree/dependencies were used: Python 3.9.6, Node 20.20.0, Vite 8.3.6. Fresh temporary synthetic review, inventory and workflow journals were explicitly initialized/seeded, with one week-45 simulated workflow. December 10 is an injected synthetic clock, not actual ingestion time.

Backend: `http://127.0.0.1:18191`; frontend: `http://127.0.0.1:18192/research-demo/`. Both were bound only to numeric loopback. Browser skill connection failed with **No browser is available**; supported troubleshooting returned an empty browser list. The owner indicated an intention to connect a browser; a subsequent connection retry also failed. No browser name/version or screenshots can be truthfully recorded. No browser was installed or downloaded, and no unrelated automation workaround was used.

The following results separate real local HTTP, automated component/controller/source checks, and missing manual/visual checks. HTTP success is not proof of mounted rendering, navigation, focus, screen-reader output or layout.

## Languages

| Check | Existing automated evidence | Mounted result |
| --- | --- | --- |
| Armenian default | React SSR acceptance renders all eight panel headings from HY; page state initializes hy | NOT VERIFIED in browser |
| English/Russian/Armenian labels and results | Per-panel tests and integration tests exercise translated markup/messages and language dictionaries | NOT VERIFIED in browser |
| Language switching and consistent selection while interacting | Shared page language state, document lang/title effect; controller/component evidence | NOT VERIFIED interactively |
| Missing keys and character integrity | Translation parity/render tests pass; UTF-8 Armenian/Russian source strings exist | Font rendering, clipped text and missing runtime labels NOT VERIFIED visually |

No mounted language, persistence or typography PASS is inferred from these tests.

## Core workflows

All actions below use owned synthetic fixtures only. The HTTP checks ran through Vite's proxy; UI interactions remain unperformed.

| Required workflow | Actual evidence in Step 20 | Actual UI status |
| --- | --- | --- |
| Rental estimation | HTTP 200, deterministic repeat; floor zero present versus null floor reported missing; zero area, inconsistent floor, unknown district, extra condition/coordinates return sanitized 422 | NOT VERIFIED |
| Neighborhood statistics | HTTP 200; existing component/controller tests cover counts, metrics, selection and insufficiency | NOT VERIFIED |
| Predatory-pricing indicators | Existing district/MAD anomaly tests pass; no validated predatory-pricing classifier exists | NOT VERIFIED UI; semantic requirement remains unvalidated |
| Potential fraud-risk explanations | Risk endpoint HTTP 200; typed review evidence and no fraud probability/verdict | NOT VERIFIED |
| Geographic map / metro context | Invented coordinate-valuation endpoint HTTP 200; explorer/context contracts pass | No interactive map in research entry. Legacy map not opened because it depends on external tiles/services and unverified real references |
| RDF/OWL explorer | HTTP 200; arbitrary query parameter rejected 422; existing label/relationship/controller tests pass | NOT VERIFIED |
| Outlier review queue | HTTP list/detail 200; explicit PATCH under_review in new temporary synthetic journal 200; history 200 | NOT VERIFIED; no real listing review |
| Inventory lifecycle | HTTP list 200; full regression covers synthetic archive/restoration and history | NOT VERIFIED visually |
| Weekly ingestion simulation | Explicit offline CLI simulation succeeded; HTTP attempt list/summary 200 | History UI NOT VERIFIED; no run/schedule HTTP control exists |
| Provenance / authorization | Synthetic provenance and fair-market flag false; cross-origin persistent read returns 403; operational acquisition remains DENY | Visibility/comprehension of warnings NOT VERIFIED |

Loading, empty, cancellation, malformed-response and recovery paths have component/controller and ASGI tests. No manual network throttling, stopped-server UI recovery or browser console inspection was performed. HTTP rehearsal advanced one temporary review to under_review; no project store was modified.

## Accessibility

| Area | Source/automated finding | Manual acceptance |
| --- | --- | --- |
| Labels / names / ARIA references | Eight-panel SSR test checks unique IDs and label/ARIA targets; native controls and named language buttons present | NOT VERIFIED with assistive technology |
| Keyboard / visible focus | Skip link, focus-visible styles and validation focus helper tested | Real Tab/Shift-Tab/Enter traversal and focus clipping NOT VERIFIED |
| Headings / status announcements | Named sections, status/alert/live regions and busy states exist in source/tests | Reading order and announcements NOT VERIFIED |
| Contrast | Six selected declared sRGB pairs calculated; all meet selected 4.5:1 text / 3:1 nontext thresholds; see evidence/step20/contrast.json | Computed styles, all states/backgrounds, color perception and zoom NOT VERIFIED |
| Modal focus | No dialog/modal/confirm surface found in the research components; review form is inline | No modal workflow to test; inline focus still NOT VERIFIED manually |
| Screen reader | None available | NOT VERIFIED; no compliance certification |
| Automated mounted accessibility scanner | No mounted browser available | NOT RUN; unit/source checks are not an axe/Lighthouse report |

## Responsive acceptance

| Viewport | Source evidence | Rendered finding |
| --- | --- | --- |
| Desktop 1440×900 | Bounded grids, wrapping and shared research stylesheet | NOT VERIFIED |
| Tablet 768×1024 | Responsive breakpoints at 700/800/900px | NOT VERIFIED |
| Mobile 375×812 | Single-column rules at 480/560px; minmax(0,1fr), min-width:0, wrapping and touch-size rules | NOT VERIFIED |

Charts, tables, long IDs, navigation, forms, text overlap/truncation and glyph rendering require actual screenshots/interaction at each width and language. Source CSS is not visual evidence. No screenshots were fabricated.

## Defects and scope

No reproducible product UI defect was established in the available surfaces. No application, translation or CSS change was made, and no speculative redesign was introduced. Therefore no new fix-specific regression test was added. Browser unavailability is an environment blocker; missing research map and unvalidated predatory-pricing semantics are existing scope limitations, not newly fixed defects.

## Final verification

From the working repository root:

```sh
backend/venv/bin/python -B scripts/run_offline_tests.py --suite all
npm --prefix frontend test
npm --prefix frontend run build -- --outDir /tmp/rentwise-step20-build
```

Results: **983/983 backend tests**, **248/248 frontend tests**, production build passed; zero failures/skips. The backend runner redirects protected ingestion paths to a temporary stand-in; existing permitted reference-reading tests retain that scope. Evidence logs are under evidence/step20/. These passing checks cannot promote browser/accessibility statuses.

The real WSE CSV was not opened, hashed, parsed or imported. Real reference coordinates remain unverified. No source network request, listing scraping, real training, scheduling, production/staging/replay database use or deployment occurred. Package dependency acquisition was not needed in Step 20. Both temporary servers were stopped after verification; use the documented startup commands for the next browser session.

## Reproducible next acceptance session

Use demo_scenarios.md and clean_install.md to start a fresh isolated session. Connect a mounted browser and record browser/OS/version, actual viewport, language, action, expected/observed result and screenshot filename. Exercise all eight panels, interval option, invalid forms, loading/errors, keyboard/zoom/focus and the named screen-reader checklist in ../acceptance/browser_accessibility_checklist.md. Never substitute real data or disable origin/path checks to fill a screen. Correct only reproduced defects, then add targeted tests and rerun affected checks.

**Exactly one next step:** complete the mounted-browser multilingual, responsive and accessibility session once the browser connection is available. Step 20 remains a partial acceptance attempt until that evidence exists; do not present it as a completed defense usability signoff.
