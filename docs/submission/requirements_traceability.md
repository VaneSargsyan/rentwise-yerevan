# Assignment 18 requirements traceability

Target presentation: December 1, 2026. Statuses describe the supported unified
submission. The synthetic paths exercise the actual implementation with invented
records and fixtures.

| Requirement | Status | Implemented and demonstrated | Remaining gap |
| --- | --- | --- | --- |
| 1. Rental listing ingestion pipeline | **Missing or blocked** | WSE HTML fixture parsing, validation, deduplication, staging and an analytics adapter. Catalog, authority and staging-adapter tests cover bounded collection and denial. | Explicit WSE permission for the automated method and limits, then genuine records fetched and persisted in a bounded pilot. |
| 2. Neighborhood price indexes | **Synthetic-demo implemented** | District/city median AMD/m² index, sample counts and missing-data handling. Browser charts use the district-statistics API. | Authorized, representative listing cohort with coverage and currency provenance. |
| 3. Predatory-pricing and fraud-risk detection | **Partially implemented** | Unusually high/low rent relative to synthetic district peers, data-quality flags and a human review queue. Outlier and risk tests cover insufficient peers and zero MAD. | Validated predatory-pricing criteria and verified fraud-specific evidence. An anomaly alone cannot establish either. |
| 4. Municipal RDF/OWL ontology | **Fully implemented** | Versioned ontology schema, Turtle serialization, prepared SPARQL queries and RDF-backed explorer. Tests validate graph serialization and query semantics. | Real-world assertions still require verified source observations. |
| 5. Metro, city-center and university proximity | **Synthetic-demo implemented** | Explicit synthetic property-to-landmark relationships in RDF. Leaflet also offers a separate metro lookup from static reference points. | Verified real property and landmark locations, boundary definitions and source coverage. |
| 6. Weekly ingestion orchestration | **Synthetic-demo implemented** | Replay-safe weekly runner, history and an uninstalled fixture-only cron example. Tests cover overlap, retry, recovery and coverage. | Operational cron and recurring collection authority for a real source. |
| 7. Obsolete inventory cleanup | **Synthetic-demo implemented** | Repeated complete absence, soft archive, restoration and partial-coverage protection. Changes are visible in inventory history. | Real-source completeness and an approved retention decision. |
| 8. Outlier review queues | **Synthetic-demo implemented** | Persisted filters, actions, notes, optimistic revision checks and audit history. Browser acceptance writes to a temporary synthetic journal. | Authorized routing and authenticated reviewers for real cases. |
| 9. Coordinate-based REST valuation | **Synthetic-demo implemented** | `POST /api/research/synthetic/coordinate-valuation` assesses supported synthetic coordinates and explains unsupported or ambiguous cases. | Verified real coordinates, spatial coverage and an eligible training cohort. |
| 10. Price standard deviations and valuation assessments | **Synthetic-demo implemented** | `GET /api/research/synthetic/district-statistics` reports sample standard deviations with `ddof=1`; the estimate, interval and coordinate endpoints return contract-validated synthetic assessments. | Real-market statistical and model validation. |

The unified app uses Pandas for analytics and scikit-learn for the synthetic ML
experiments. The [cron example](../../scripts/synthetic-weekly.crontab.example)
is optional and uninstalled. The presentation uses a manual fixture run. The
existing private WSE authorization record requires explicit scope evidence for
a live pilot. The general educational-use correspondence leaves HTML automation
limits and weekly recurrence open.

## Synthetic evaluation procedure

Run from the repository root with the pinned environment.

```sh
backend/venv/bin/python -B scripts/preview_rental_ml.py --seed 42 --groups-per-district 12
backend/venv/bin/python -B scripts/preview_rental_intervals.py
backend/venv/bin/python -B scripts/verify_rental_ontology.py
backend/venv/bin/python -B scripts/query_rental_ontology.py demo
```

The point experiment keeps assigned groups intact across its 215 training and
72 holdout records. Model selection uses
training-only GroupKFold MAE. Median imputation, missingness indicators, and scaling
are fitted inside each fold, with fixed district categories. The training partition contains 108 groups and the holdout contains
36 groups. The interval experiment uses one observation chosen by ID per group and
has 172 proper-training, 58 calibration, and 58 holdout groups. The interval baseline
uses the same partitions and finite-sample calibration rule. Coverage is empirical
on a single synthetic holdout. The generator's coefficients and assigned groups
provide no evidence of real-world property identity, representativeness or coverage.

| Experiment and model | Holdout MAE (AMD) | Holdout RMSE (AMD) | R² | Held-out interval coverage | Mean width (AMD) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Point · linear regression (selected) | 6,919.50 | 8,873.82 | 0.987628 | — | — |
| Point · median baseline | 67,208.41 | 80,188.56 | −0.010252 | — | — |
| Point · random forest | 10,404.61 | 12,635.27 | 0.974917 | — | — |
| Interval · linear regression (selected) | 6,748.92 | 8,268.15 | 0.989150 | 54/58 (93.10%) | 30,967.32 |
| Interval · median baseline | 68,728.34 | 80,011.51 | −0.016099 | 52/58 (89.66%) | 253,571.58 |
| Interval experiment · random forest point candidate | 8,741.62 | 11,371.97 | 0.979474 | — | — |

Both interval methods target 90% nominal marginal coverage. Their order statistic
uses rank 54 of 58 calibration residuals. Both reports identify generator, model,
feature schema, dataset SHA-256 and dependency versions. The interval report also
records split membership and a report SHA-256. Inference uses in-memory synthetic
models.

The neighborhood index uses one observation per source listing in the selected
synthetic snapshot and divides the district median monthly AMD/m² by the city
median, then multiplies by 100. Each input to that calculation needs at least
three observations by default. Sample standard deviation requires two. Synthetic
records may omit original currency metadata because their input is explicitly
normalized AMD. Explicit unsupported original currency is excluded, and USD
metadata does not trigger a conversion or confer validated FX lineage.

Risk rules v2 retain stale listings and incomplete currency evidence as review
items or evidence gaps and exclude them from price comparisons. The price signal
compares same-district AMD/m² peers using leave-one-out median absolute deviation.
A low or high asking price alone cannot establish fraud, predatory conduct or a
fair market rent.
