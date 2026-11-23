# RentWise public product and Assignment 18 audit

Target: December 1, 2026. **IMPLEMENTED** refers to the stated scope. Synthetic
execution establishes a demonstration path. Real market or public deployment
claims require independent evidence.

| Requirement | Status | Current evidence and boundary |
| --- | --- | --- |
| Real listing parsing and ingestion | BLOCKED | An earlier bounded WSE pilot produced a sealed private receipt. Denomination, address-bearing URLs and downstream permissions block activation. The existing parser runs on invented HTML in the Lab. |
| Neighborhood price indexes | PARTIAL | Synthetic district comparisons, counts, sample SD and methodology run through the statistics API. Published benchmark import and public presentation remain gated. |
| Predatory-pricing indicators | PARTIAL | Supported synthetic rent anomalies and peer evidence. A price anomaly alone cannot establish predatory conduct. |
| Potential rental-fraud indicators | PARTIAL | Synthetic quality and evidence-gap flags. No verified fraud determination or real fraud classifier. |
| Municipal RDF/OWL ontology | IMPLEMENTED | Versioned RDF/OWL, SPARQL and interactive synthetic RDF explorer. |
| Metro, city center and university proximity | PARTIAL | Synthetic relationships and applicable fixture distances. Public map metro lookup uses static, unverified reference data. Verified real coverage is blocked. |
| Baseline property value tiers | PARTIAL | RDF tier examples and hypothesis labeling. Real-market calibration is unavailable. |
| Weekly scheduled ingestion | PARTIAL | Fixture-only cron example, replay-safe manual runs and journal. Installation status and next run are unknown. No operational scheduler is enabled by the app. |
| Obsolete inventory cleanup | IMPLEMENTED for synthetic workflow | Repeated complete absences, stale flags, soft archive, restoration and partial-coverage protection. No real deletion. |
| Outlier review queues | IMPLEMENTED for loopback synthetic Lab | Browser review transitions and durable history, protected by peer/Host/Origin and write checks. Shared-user authentication is a release prerequisite. |
| Pandas data processing | IMPLEMENTED for synthetic Lab | Cleaning, analytics and training cohort diagnostics are visible through the pipeline and statistics APIs. |
| scikit-learn valuation | PARTIAL | Synthetic grouped model evaluation and live synthetic inference, with separate interval calibration. Real-market validation remains blocked. |
| Coordinate-based REST valuation | PARTIAL | Supported fixture coordinates return estimates and district summaries; unsupported results explain the refusal. Verified real coordinate valuation is blocked. |
| Price standard deviation and uncertainty | PARTIAL | Sample SD is descriptive. A separate synthetic model reports an interval. Real-market intervals and publisher dispersion are unavailable. |
| WSE published CSV integration | BLOCKED | Existing parser and exact-file controls. Publisher permission is separate from private pilot evidence. No approved public benchmark payload was enabled. |
| Public frontend usability and localization | PARTIAL | Local platform preview, HY/EN/RU, separated Lab, existing map/estimator, WSE catalog link. District/room/budget benchmark comparison awaits an approved published payload. |
| Production deployment | BLOCKED | Existing unified app is loopback-only. Unverified marketplace router is detached. Separate public API, deployment controls and public-only end-to-end checks are pending. |

## Assignment 18 demonstration checklist

Start the unified app with seeded **temporary synthetic journals** using the
[startup guide](../submission/production_integration.md). Open **RentWise Lab**
in the platform navigation. The routes below use the prefix
`/api/research/synthetic`, except the separately identified map API.

| Lecturer module and UI | Endpoint | Source and status | Exact demonstration | Automated evidence |
| --- | --- | --- | --- | --- |
| A · Listing parsing | `GET /lab/parsing` | Invented HTML · read-only preview | Click **Load evidence**, open **Technical details**, inspect the accepted monthly rental and missing-area quarantine. Preview imports zero; actual synthetic persistence is shown under F/G. | `test_lab_evidence.py`, `test_wse_catalog.py` |
| B · District statistics | `GET /district-statistics` | Synthetic observations · available. Published CSV separately unavailable | Select Kentron; switch index, median and sample SD; expand methodology for baseline, count and timestamp. Visit platform **Explore rental market** for publisher status. | `test_rental_statistics.py`, `statistics.test.mjs` |
| C · Risk indicators | `GET /risk-indicators` | Synthetic examples · available | Select high and low anomalies and an evidence-gap example. Expand signal evidence; explain why signals call for review. | `test_rental_risk.py`, `risk.test.mjs` |
| D · Ontology | `GET /ontology/explore` | Synthetic RDF · available | Select an apartment; follow a district or landmark relationship; switch category to inspect metro, centers, universities and value tiers. Open provenance. | `test_ontology_explorer.py`, `test_rental_queries.py`, `ontology.test.mjs` |
| E · Geographic proximity | `POST /coordinate-valuation`; platform `POST /api/location/analyze` | Synthetic geometry plus separate static references · verified real coverage blocked | Run Interior in the Lab; inspect fixture coordinates, available distances and context limits. Enter 40.18 / 44.51 on the platform map for the separately labeled reference lookup. | `test_coordinate_valuation.py`, `test_map_context.py` |
| F · Weekly scheduling and history | `GET /lab/schedule`, `GET /workflow/attempts`, `GET /workflow/summary` | Synthetic cron example and actual synthetic journal · scheduler unverified | Load scheduling evidence. Show example, last recorded success, blank next run, and disabled live collection. In history filter attempts and inspect outcomes; show an error only when recorded. | `test_synthetic_acceptance.py`, `test_weekly_runner.py` |
| G · Inventory | `GET /inventory` and listing history | Synthetic journal · available after seeding | Run the [optional cleanup rehearsal](../submission/demo_scenarios.md#optional-cleanup-rehearsal), then filter Archived and open the listing and event history in the browser. | `test_synthetic_inventory.py`, `test_weekly_orchestration.py` |
| H · Outlier review | `GET /outlier-reviews`, `PATCH /outlier-reviews/{id}` | Synthetic journal · loopback only | Filter Pending, inspect evidence, select Under review, submit a synthetic note and reopen review history. | `test_synthetic_reviews.py`, `reviews.test.mjs`, browser harness |
| I · Pandas and scikit-learn | `GET /lab/pipeline` | Actual synthetic model evaluation · available | Load evidence; inspect winner, versions and held-out MAE/RMSE/R². Expand preprocessing, split and limitations. | `test_lab_evidence.py`, `test_rental_ml.py` |
| J · Coordinate valuation | `POST /coordinate-valuation` | Synthetic presets · available | Submit Interior; inspect estimate, district sample SD and provenance. Submit Outside coverage to show the refusal. Open the ordinary estimator to demonstrate its separate synthetic interval. | `test_coordinate_valuation.py`, `coordinate.test.mjs`, browser harness |
