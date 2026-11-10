
from pathlib import Path
import joblib
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]
MODEL_PATH = BASE_DIR / "ml/models/rent_price_model.pkl"

model = joblib.load(MODEL_PATH)

apartment = pd.DataFrame([{
    "district": "Arabkir",
    "area_sqm": 75,
    "rooms": 3,
    "floor": 5,
    "total_floors": 12,
    "condition": "designer_renovated"
}])

prediction = model.predict(apartment)[0]

print(f"Predicted monthly rent: {prediction:,.0f} AMD")
