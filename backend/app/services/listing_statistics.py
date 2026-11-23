"""Legacy descriptive CSV statistics; separate from published market indexes.

Explicit caller-owned input only; no default dataset, API or authorization claim.
This utility does not make a dataset eligible for research or real-data use.
"""
import math
from pathlib import Path
import pandas as pd

def calculate_listing_statistics(data_path):
    df = pd.read_csv(Path(data_path))

    required = ["district", "area_sqm", "monthly_rent_amd"]

    missing = set(required) - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    df = df[required].copy()
    df["district"] = df["district"].astype("string").str.strip()

    for column in ["area_sqm", "monthly_rent_amd"]:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df = df.replace([float("inf"), float("-inf")], float("nan"))
    df = df.dropna(subset=required)
    df = df[
        (df["district"] != "")
        & (df["area_sqm"] > 0)
        & (df["monthly_rent_amd"] > 0)
    ].copy()

    if df.empty:
        return []

    df["rent_per_sqm"] = df["monthly_rent_amd"] / df["area_sqm"]

    df = df[df["rent_per_sqm"].map(math.isfinite)]
    if df.empty:
        return []

    result = df.groupby("district").agg(
        listing_count=("monthly_rent_amd", "size"),
        average_rent_amd=("monthly_rent_amd", "mean"),
        median_rent_amd=("monthly_rent_amd", "median"),
        median_rent_per_sqm_amd=("rent_per_sqm", "median"),
        rent_std_amd=("monthly_rent_amd", "std")
    ).reset_index()

    result["rent_std_amd"] = result["rent_std_amd"].where(
        result["listing_count"] >= 2
    )

    result["reliable_market_index"] = False

    for column in [
        "average_rent_amd",
        "median_rent_amd",
        "median_rent_per_sqm_amd",
        "rent_std_amd"
    ]:
        result[column] = result[column].round(2)

    result = result.astype(object).where(pd.notna(result), None)

    return result.to_dict(orient="records")
