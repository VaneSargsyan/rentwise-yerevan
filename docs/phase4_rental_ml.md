# Phase 4 Step 4: synthetic-only rental ML research

This is an isolated in-memory research pipeline. It never trains on real WSE,
previously collected data, or production/staging/replay databases. It has no model
file reader/writer, network fetch, governance mutation, deployment, REST, frontend
or scheduled-ingestion integration. Synthetic success does not establish real-
world accuracy, property authenticity, or verified fair-market rent.

## Architecture and compatibility

The project architecture, Phase 2 cleaning/authorized extraction and governance
contracts, Phase 4 analytics and fixtures, existing prediction API, and legacy
`ml/training/train_model.py`/`ml/predict.py` were inspected as source code only.
The legacy trainer reads a processed CSV, chooses by test MAE and saves a pickle;
those behaviors are not appropriate for this step. Neither legacy script nor its
model artifact was executed, imported, read or changed. The new code does not
connect to the existing production prediction service.

The implementation reuses existing synthetic observation constructors, context
constants, district aliases and canonical identifiers, QualityPolicy bounds and
Phase 4 identity/duplicate selection. It follows the existing scikit-learn
Pipeline/ColumnTransformer approach with fresh independent preprocessing for each
fit. Pandas, NumPy, SciPy and scikit-learn are already installed dependencies; no
dependency files or unrelated environments were changed.

`train_research` accepts generator settings only, not external DataFrames, database
paths, source files or serialized models. The underscore-prefixed training seam
exists for controlled synthetic edge-case tests, not as an authorized data API.
Synthetic markers and assigned groups are not proof of real permission or real
physical-property identity. Any future real-data adapter requires independent
approval, renewed source permission and exact observation/verification/feature-
authorization membership checks. Legacy approval strings are never sufficient.

## Dataset v1.0.0

`synthetic_ml.generate_dataset` uses NumPy default_rng with default seed 42,
12 assigned property groups per district and two synthetic listing observations
per group. All 12 canonical districts are covered; group identities explicitly
represent a known common physical-property/related-example grouping **within this
invented fixture only**. Both observations share apartment features but have
separate source/listing/observation IDs and slightly different prices.

Areas vary from 28 to 130 sqm, rooms from 1 to 4 and total floors from 5 to 20.
Floor zero is generated intentionally; missing rooms, floors and total floors
are assigned to controlled groups. No condition field is generated: it has no
defined semantics for this schema and is explicitly unsupported.

The invented base rent formula is:

    60,000 + 2,200*area + 12,000*rooms + 2,500*district_ordinal + 500*floor

Add fixed-seed normal noise (standard deviation 8,000) and an arbitrary 1,000 AMD
repeat offset. These coefficients and ordinal district offsets are **not market
measurements or neighborhood rankings**. The simple formula intentionally makes
linear recovery straightforward; evaluation against it is not external evidence.
Target currency is AMD, with original AMD amount retained by the generator; no FX
conversion occurs anywhere in this pipeline.

Default controlled quality cases add one identical duplicate, zero/missing area,
missing target and inconsistent floors. Both copies of duplicate identities are
excluded, not assigned to different partitions or selected arbitrarily. Existing
fixed quality bounds exclude implausible target, area and per-sqm amounts before
splitting. Features and synthetic original-AMD provenance are validated too.
These fixed filters define the admissible synthetic population and can bias
metrics; they are never estimated/tuned using test data. Missing targets are not
imputed. Default input has 293 rows and 287 eligible observations in 144 groups.

The generator supports zero groups (empty) and up to 100 groups per district.
Public training with fewer than six eligible property groups returns an explicit
insufficient-data report and no model. Invalid generator parameters are refused.

## Feature schema v1.0.0

| Feature | Meaning and handling |
|---|---|
| district | Required known canonical district; existing aliases normalize; unknown/missing values rejected |
| area_sqm | Required finite numeric area, inclusive existing policy range 15–350 sqm |
| rooms | Optional integer 1–10; missing retained for imputation |
| floor | Optional integer 0–40; zero is ground floor, missing remains distinct |
| total_floors | Optional integer 1–40; missing retained for imputation |

Known floor cannot exceed known total floors. Booleans, complex/nonfinite values,
invalid ranges and nested values are rejected. Numeric strings are normalized.
Identifiers, source/authorization metadata, condition, target, rent per sqm,
indexes, outlier labels, risk outcomes and arbitrary personal/contact columns are
never permitted prediction features. Only the five explicit feature columns are
passed to model fitting. Unrecognized columns are rejected by training validation.

All numeric learned transformations are inside a Pipeline: median imputation,
missing indicators and StandardScaler. Optional columns entirely missing in the
fit population are retained with explicit zero imputation; this is a computational
fallback, not a claim about actual rooms/floors. Imputer indicators follow training
missingness; prediction responses also explicitly list missing input features.
Floor zero is never changed into missing data. Categorical encoding uses a fixed,
known 12-district schema (not frequencies learned from test data), one-hot with
the first district dropped, and errors on unknown values. The combined design is
sparse. Each candidate/fold gets a fresh preprocessor and estimator.

## Separation, model selection and evaluation

Canonical row ordering makes results independent of input order. GroupShuffleSplit
reserves 25% of **property groups**, default random_state 42. Repeated listing
observations, duplicate observations and related property groups cannot span
partitions. A group may contribute two retained observations, so observations
are dependent within groups; reported group counts make this explicit.

Only training groups enter GroupKFold (up to three folds). Each fold fits its own
imputer, scaler, encoder and estimator from its fitting rows. Candidate validation
scores are the arithmetic mean of fold MAEs; selection uses the lowest unrounded
score, with model-name tie-breaking. All candidates, including the baseline, are
eligible for selection. No hyperparameter search or test-based tuning occurs.

Candidates are:

- Median DummyRegressor baseline, learned from fitting targets only.
- LinearRegression: intercept, copy_X true, n_jobs 1, positive false.
- RandomForestRegressor: 64 trees, max depth 10, minimum leaf 2, minimum split 2,
  squared-error criterion, max_features 1.0, bootstrap true, fixed random_state,
  n_jobs 1.

Other library defaults are fixed by installed versions, recorded in the report.
After training-only selection is locked, fresh candidates are fit on all training
rows and evaluated once on the same held-out test groups. The returned selected
model remains fitted only on the training partition; test data is not included
in a later refit. The report shows the baseline and both candidates, even if a
candidate loses validation selection. Users must not use these test comparisons
to iteratively tune without reserving a new external test population.

Report MAE (AMD), RMSE (AMD) and descriptive R². R² is null with an explicit reason
for fewer than three records/independent groups, empty data or constant targets.
MAE/RMSE remain defined for any nonempty sample. Per-district test metrics are
suppressed unless there are at least five test records and three groups; these
are reporting guards, not evidence of statistical validity. Every district is
listed, including those without reportable samples. No confidence intervals,
p-values or representative-population claims are produced. Metrics are weighted
by observations, not by equal district/property weights.

Reports record generator/model/schema versions, seed, row/group counts, exclusion
reasons, canonical dataset SHA-256, split observation IDs, hyperparameters and
Pandas/NumPy/SciPy/scikit-learn versions. Display metrics round to six decimals;
selection uses full precision. Reproducibility is verified across input order and
process hash seeds in the installed environment; floating-point/platform/library
changes may alter last digits. Synthetic CV/holdout results cannot validate a
real-market sampling process or resolve real-world property identity leakage.

## Prediction and safety

`predict_rent(model, feature_dict)` accepts only an in-memory ResearchModel returned
by the training path and validated features. It returns an AMD estimate, selected
model name, model/schema versions, generator seed/version and dataset fingerprint.
Unknown district/condition/extra fields and invalid structural inputs raise a
safe ValueError. Nonpositive or nonfinite model outputs produce a null estimate
and `invalid_model_output`, without clipping or substituting invented prices.

No confidence interval is fabricated: uncertainty_available is false with reason
not_estimated. Every estimate states synthetic training and that it is not
verified fair-market rent. The small in-memory model wrapper is not a security
sandbox against malicious Python code; no serialized input/load API exists.
No model artifacts are written, so no artifact directory is needed or created.

## Verification and remaining work

Safe synthetic-only preview, from repository root:

    backend/venv/bin/python -B scripts/preview_rental_ml.py --seed 42

The CLI prints validation, held-out metrics and ground/missing-floor example
predictions. It accepts only generator seed and group-count settings; no external
data or export paths. `--groups-per-district 0` previews empty handling.

Focused tests:

    backend/venv/bin/python -B -m unittest backend.tests.test_rental_ml -v

Regression tests use synthetic temporary databases only. The legacy ingestion
production-byte-check target and protected path constant are replaced at runtime
with a temporary synthetic SQLite stand-in; no existing test is skipped/edited
and no project database is opened.

Future real-data research requires approved data rights and exact membership,
reliable physical-property grouping, a temporally appropriate external evaluation,
coverage/bias assessment, real target-currency audit, uncertainty calibration and
independent reproducibility/accuracy checks. None is supplied by synthetic tests.
Phase 4 Step 5 and production integration remain deferred pending approval.
