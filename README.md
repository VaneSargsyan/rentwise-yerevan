# RentWise Yerevan

### Algorithmic Rental Housing Market Fair-Price Estimator

University Research Project | Assignment 18 | 2026

## 1. Project Overview

RentWise Yerevan is an intelligent rental housing market analysis
platform that combines real-world rental observations, machine learning,
statistical analysis, geographic information systems, semantic web
technologies, and automated data management.

The project focuses on the rental apartment market in Yerevan, Armenia.

Its main objective is to improve rental market transparency and provide
experimental, data-driven rental price estimates.

## 2. Project Objectives

- Collect and process real rental housing listings.
- Analyze rental prices across Yerevan's administrative districts.
- Calculate neighborhood rental price indexes.
- Estimate monthly rental prices using machine learning.
- Identify potentially abnormal and excessive rental prices.
- Flag suspicious pricing patterns for manual review.
- Analyze geographic accessibility.
- Develop a municipal RDF/OWL ontology.
- Implement automated data processing and model retraining.
- Provide a multilingual, interactive web platform.

## 3. Main Features

### Rental Marketplace

- Real WSE.AM rental observations.
- Apartment photographs and image galleries.
- Original listing links.
- District, room count and budget filters.
- Detailed apartment information.
- Monthly rental prices.
- Price per square meter.
- Experimental ML price estimates.
- Pricing risk indicators.

### Intelligent Price Estimator

Two estimation modes are available:

1. Administrative district-based estimation.
2. Geographic coordinate-based estimation.

Input features:

- Administrative district.
- Apartment area.
- Number of rooms.
- Apartment floor.
- Total building floors.
- Geographic coordinates in location-based mode.

Estimation outputs include:

- Estimated monthly rent.
- Estimated price per square meter.
- District average rental price.
- District median rental price.
- District standard deviation.
- Descriptive price range.
- Nearest metro station.
- Nearest university.
- Distance from the city center.

District statistics and geographic context are currently provided
through the coordinate-based estimation mode.

### Interactive Maps

- Interactive 2D maps using Leaflet.
- 3D building visualization using MapLibre GL.
- Geographic location selection.
- Automatic coordinate input.
- Coordinate transfer to the price estimator.
- Metro proximity analysis.
- University reference points.
- Schools and kindergartens.
- Pharmacy reference points.
- Geographic accessibility indicators.

Property coordinates are not fabricated when unavailable.

### Market Analytics

- Average monthly rental prices.
- Median rental prices.
- Standard deviation.
- Rental price distribution.
- Price per square meter.
- District-level comparisons.
- Neighborhood price indexes.
- Machine learning performance comparison.
- Pricing risk distribution.

## 4. Data Collection

Primary data source: WSE.AM.

The project uses rental observations for local, educational,
non-commercial research.

Current dataset snapshot:

| Metric | Value |
|---|---:|
| Collected observations | 28 |
| AMD-priced analytical observations | 25 |
| Excluded non-AMD observations | 3 |
| Listings with associated photographs | 25 |
| Associated historical photograph links | 289 |
| Represented administrative districts | 7 |

Dataset features:

- Listing identifier.
- Administrative district.
- Apartment area.
- Number of rooms.
- Floor.
- Total building floors.
- Displayed monthly rental price.
- Collection date.
- Data source.

Data processing includes validation, duplicate observation checks,
currency filtering, feature preparation and dataset versioning.

Listing availability and physical property identity are not
independently verified.

## 5. Statistical Analysis

Current analytical snapshot:

| Indicator | Value |
|---|---:|
| Mean monthly rent | 467,200 AMD |
| Median monthly rent | 390,000 AMD |
| Minimum monthly rent | 180,000 AMD |
| Maximum monthly rent | 1,400,000 AMD |
| Standard deviation | 258,175 AMD |

District-level statistics:

| District | Observations | Mean rent (AMD) |
|---|---:|---:|
| Kentron | 6 | 811,667 |
| Arabkir | 6 | 341,667 |
| Davtashen | 4 | 425,000 |
| Ajapnyak | 2 | 350,000 |
| Avan | 3 | 323,333 |
| Kanaker-Zeytun | 3 | 380,000 |
| Erebuni | 1 | 250,000 |

These values describe the collected sample rather than the entire
Yerevan rental housing market.

## 6. Machine Learning

The project evaluates three regression approaches:

- Median Baseline.
- Linear Regression.
- Random Forest Regression.

Evaluation methodology:

- Feature preprocessing.
- Categorical encoding.
- Numerical feature transformation.
- Five-fold grouped cross-validation.
- Mean Absolute Error (MAE).
- Root Mean Squared Error (RMSE).
- Coefficient of determination (R2).

### Model Performance

| Model | MAE (AMD) | RMSE (AMD) | R2 |
|---|---:|---:|---:|
| Median Baseline | 173,000 | 268,732 | -0.129 |
| Linear Regression | 180,594 | 269,150 | -0.132 |
| Random Forest | 111,362 | 179,616 | 0.496 |

Selected experimental model: Random Forest.

The selected model achieved the lowest cross-validation MAE
among the evaluated approaches.

The model is stored using versioned machine learning artifacts
with dataset fingerprints and integrity verification.

### Machine Learning Pipeline

Data Collection
    -> Data Validation
    -> Data Cleaning
    -> Feature Preparation
    -> Grouped Cross-Validation
    -> Model Evaluation
    -> Model Selection
    -> Model Versioning
    -> REST API
    -> Frontend Estimation

The model is experimental. Independent holdout validation
and broader market validation have not yet been completed.

## 7. Pricing Risk Analysis

The platform combines statistical and machine learning techniques
to identify rental observations requiring further investigation.

Methods include:

- Machine learning price deviations.
- Median Absolute Deviation (MAD).
- Modified Z-score.
- District-level peer comparisons.
- Out-of-fold predictions.

Risk categories:

- Normal Price.
- Needs Review.
- Insufficient Data.
- Potentially Excessive Price.
- Anomalously Low Price.

Current analytical snapshot:

| Risk category | Observations |
|---|---:|
| Normal Price | 8 |
| Needs Review | 4 |
| Insufficient Data | 13 |
| Potentially Excessive Price | 0 |
| Anomalously Low Price | 0 |

Nine observations were recommended for manual review,
including observations with insufficient peer evidence.

Risk indicators are not proof of fraud.

## 8. Municipal RDF/OWL Ontology

The semantic web component represents relationships between
rental properties and municipal geographic resources.

Main ontology classes:

- RentalListing.
- Apartment.
- AdministrativeDistrict.
- GeographicLocation.
- MetroStation.
- University.
- CityCenter.
- ValueTier.
- ProximityObservation.
- ReferenceSnapshot.
- CoordinateEvidence.

Technologies:

- RDF.
- OWL.
- RDFLib.
- SPARQL.
- Turtle (.ttl).

The ontology supports structured geographic knowledge,
reference provenance and semantic relationships.

A versioned RDF/OWL schema and geographic reference graph
have been implemented.

Integration of the active real rental dataset into the ontology
is currently in progress.

Value tiers represent experimental research categories rather
than empirically validated market price classifications.

## 9. Administrative Dashboard

RentWise Admin provides a separate management interface.

Main modules:

- Rental Listings.
- Market Analytics.
- Risk Review Queue.
- Inventory Management.
- Automation Monitoring.
- Authentication.
- Administrative Settings.

The administrative interface supports monitoring rental observations,
statistical indicators and potential pricing risks.

## 10. Automated Data Processing

The weekly automation infrastructure includes:

- Scheduled collection.
- Bounded WSE.AM HTML catalog ingestion.
- Data validation.
- Snapshot storage.
- Inventory synchronization.
- Obsolete inventory cleanup rules.
- Statistical analysis.
- Machine learning retraining.
- Model version management.
- Review queue updates.
- Workflow execution history.

Workflow:

WSE.AM
    -> Collection
    -> Validation
    -> Snapshot Storage
    -> Inventory Update
    -> Cleanup
    -> Statistical Analysis
    -> Model Retraining
    -> Review Queue
    -> Active Model

The automation infrastructure has been implemented.

Recurring real-world execution and complete end-to-end
validation are still pending.

The current collection transport uses bounded HTML catalog
ingestion rather than a verified public JSON API.

## 11. System Architecture

### Presentation Layer

- React.
- JavaScript.
- Vite.
- CSS.
- Leaflet.
- MapLibre GL.

### Application Layer

- Python.
- FastAPI.
- Uvicorn.
- REST API.
- Pydantic.

### Data Science Layer

- Pandas.
- NumPy.
- Scikit-learn.
- Random Forest.
- Linear Regression.
- Joblib.

### Semantic Web Layer

- RDFLib.
- RDF.
- OWL.
- SPARQL.
- Turtle.

### Data Management Layer

- SQLite.
- JSON.
- CSV.
- Versioned datasets.
- Versioned machine learning artifacts.

### Development Tools

- Git.
- GitHub.
- Visual Studio Code.
- Automated testing.

## 12. REST API

Main application endpoints:

| Method | Endpoint | Description |
|---|---|---|
| GET | /api/public/listings | Real rental observations |
| POST | /api/wse/predict | District-based ML estimation |
| POST | /api/public/valuate-coordinates | Coordinate-based estimation |
| POST | /api/location/analyze | Geographic accessibility analysis |
| GET | /api/admin/listings | Administrative listings |

Administrative endpoints require appropriate authentication.

## 13. Security and Data Governance

The project implements:

- Administrative authentication.
- Password hashing.
- Session management.
- Access control.
- Request validation.
- Dataset integrity verification.
- SHA-256 fingerprints.
- Model artifact verification.
- Private data storage.
- Educational data-use restrictions.
- Separation of synthetic and real research data.

Private datasets and authorization evidence must remain outside
the public repository.

No public or commercial deployment of the restricted real
data is intended.

## 14. Multilingual Interface

Supported languages:

- Armenian (default).
- English.
- Russian.

The interface combines responsive layouts, apartment galleries,
interactive maps, statistical dashboards and estimation tools.

## 15. Local Installation and Execution

The following commands assume that project dependencies,
the Python virtual environment and authorized local research
artifacts have already been configured.

### Build the main frontend

```bash
cd frontend
npm run build
cd ..
```

### Configure the local authority directory

```bash
export RENTWISE_WSE_AUTHORITY_DIR="$HOME/Documents/RentWise-Private/WSE-Education-Authority"
```

### Run the main application

```bash
backend/venv/bin/python -B -m uvicorn \
backend.app.submission:create_submission_app \
--factory \
--host 127.0.0.1 \
--port 8000 \
--no-proxy-headers \
--no-access-log
```

Main application:

http://127.0.0.1:8000/

### Build the administrative frontend

```bash
cd frontend
npx vite build --config vite.admin.config.js
cd ..
```

### Run the administrative application

```bash
backend/venv/bin/python -B -m uvicorn \
backend.app.admin.web:create_admin_web_app \
--factory \
--host 127.0.0.1 \
--port 8002 \
--no-proxy-headers \
--no-access-log
```

Administrative application:

http://127.0.0.1:8002/admin/

Local administrator setup and any required private runtime
configuration must be completed before use.

## 16. Verification

```bash
backend/venv/bin/python -B scripts/run_offline_tests.py --suite all

npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

Final integrated system verification is in progress.

## 17. Current Limitations

- Small analytical dataset.
- Limited district-level sample sizes.
- No independent model holdout validation.
- Unverified listing availability.
- Unverified physical property identity.
- Missing exact property coordinates.
- Approximate geographic references.
- Approximate coordinate-based district identification.
- Experimental location-based value tiers.
- Pending real-data ontology integration.
- Pending recurring automation validation.
- No verified public JSON ingestion API.

The system is an academic research prototype rather than
a validated professional real estate appraisal service.

## 18. Future Development

- Expand the real rental dataset.
- Improve geographic data quality.
- Complete real-data RDF/OWL integration.
- Enhance neighborhood price indexes.
- Improve anomaly detection.
- Validate machine learning models on independent datasets.
- Complete recurring automated workflow validation.
- Improve interface performance and accessibility.

## 19. Authors

RentWise Yerevan was jointly developed by:

- **Vane Sargsyan**
- **Knarik Papoyan**

### Academic Information

- **University:** French University in Armenia (UFAR)
- **Faculty:** Computer Science and Applied Mathematics
- **Project:** Semester 5 Academic Research Project
- **Academic Year:** 2026–2027


---

**RentWise Yerevan**

Know the market. Understand the value. Rent smarter.

2026
