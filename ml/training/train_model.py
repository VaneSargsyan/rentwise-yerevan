
from pathlib import Path
import pandas as pd
import joblib

from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.model_selection import train_test_split

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_PATH = BASE_DIR / "data/processed/yerevan_rentals_clean.csv"
MODEL_DIR = BASE_DIR / "ml/models"

MODEL_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(DATA_PATH)

features = [
    "district",
    "area_sqm",
    "rooms",
    "floor",
    "total_floors",
    "condition"
]

target = "monthly_rent_amd"

df = df.dropna(subset=[target])

X = df[features]
y = df[target]

if len(df) < 8:
    raise ValueError("At least 8 apartments are required for this experiment.")

numeric_features = [
    "area_sqm",
    "rooms",
    "floor",
    "total_floors"
]

categorical_features = [
    "district",
    "condition"
]

numeric_transformer = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler())
])

categorical_transformer = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OneHotEncoder(handle_unknown="ignore"))
])

preprocessor = ColumnTransformer([
    ("numeric", numeric_transformer, numeric_features),
    ("categorical", categorical_transformer, categorical_features)
])

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.3,
    random_state=42
)

models = {
    "Linear Regression": LinearRegression(),
    "Random Forest": RandomForestRegressor(
        n_estimators=100,
        random_state=42
    )
}

results = []

for name, estimator in models.items():
    pipeline = Pipeline([
        ("preprocessor", preprocessor),
        ("model", estimator)
    ])

    pipeline.fit(X_train, y_train)

    predictions = pipeline.predict(X_test)

    mae = mean_absolute_error(y_test, predictions)
    rmse = mean_squared_error(y_test, predictions) ** 0.5

    results.append((name, mae, rmse, pipeline))

    print(f"\n{name}")
    print(f"MAE: {mae:,.2f} AMD")
    print(f"RMSE: {rmse:,.2f} AMD")

best_name, best_mae, best_rmse, best_pipeline = min(
    results,
    key=lambda result: result[1]
)

joblib.dump(best_pipeline, MODEL_DIR / "rent_price_model.pkl")

print(f"\nBest experimental model: {best_name}")
print("Model saved to: ml/models/rent_price_model.pkl")
print("Warning: Dataset is too small for reliable price estimation.")
