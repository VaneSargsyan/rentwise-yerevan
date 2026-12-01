"""Shared market statistics for the active educational dataset."""

import pandas as pd

from .wse_price_index import (
    calculate_price_indexes,
    district_value_context,
    BASELINE_AMD_PER_SQM,
    MIN_OBSERVATIONS
)

DISTRICTS = (
    "Կենտրոն",
    "Արաբկիր",
    "Դավթաշեն",
    "Աջափնյակ",
    "Նոր Նորք",
    "Շենգավիթ",
    "Մալաթիա-Սեբաստիա",
    "Էրեբունի",
    "Ավան",
    "Քանաքեռ-Զեյթուն",
    "Նորք-Մարաշ",
    "Նուբարաշեն"
)


def calculate_market_analytics(dataset):

    df = pd.DataFrame(dataset["listings"])

    if df.empty:
        raise ValueError("Empty dataset")

    prices = df["monthly_rent_amd"].astype(float)
    total = len(df)

    if total != dataset["total"]:
        raise ValueError("Dataset count mismatch")

    if not set(df["district"]).issubset(DISTRICTS):
        raise ValueError("Unknown district")

    indexes = calculate_price_indexes(dataset)

    by_district = []

    for district in DISTRICTS:

        group = df[df["district"] == district]

        rents = group["monthly_rent_amd"].astype(float)

        count = len(group)

        value = district_value_context(
            indexes, district
        )

        by_district.append({
            "district": district,
            "count": count,
            "average": round(float(rents.mean()), 2)
                if count else None,
            "median": round(float(rents.median()), 2)
                if count else None,
            "stddev": round(float(rents.std(ddof=1)), 2)
                if count > 1 else None,
            "percentage": round(count / total * 100, 2),
            "median_per_sqm": value["median_per_sqm"],
            "price_index": value["price_index"],
            "value_tier": value["value_tier"]
        })

    by_district.sort(
        key=lambda item: (
            item["average"] is not None,
            item["average"] or 0
        ),
        reverse=True
    )

    by_rooms = [
        {
            "rooms": int(rooms),
            "count": len(group),
            "percentage": round(
                len(group) / total * 100, 2
            )
        }
        for rooms, group in df.groupby("rooms")
    ]

    return {
        "status": "available",
        "source": "WSE.AM",
        "currency": "AMD",
        "dataset_sha256": dataset["dataset_sha256"],
        "total": total,
        "total_observations": dataset["total_observations"],
        "excluded_observations": dataset["excluded_observations"],
        "average": round(float(prices.mean()), 2),
        "median": round(float(prices.median()), 2),
        "minimum": float(prices.min()),
        "maximum": float(prices.max()),
        "stddev": round(float(prices.std(ddof=1)), 2)
            if total > 1 else None,
        "median_per_sqm": round(
            float(df["amd_per_sqm"].median()), 2
        ),
        "byDistrict": by_district,
        "byRooms": by_rooms,
        "districts_covered": int(df["district"].nunique()),
        "indexed_districts": sum(
            item["price_index"] is not None
            for item in by_district
        ),
        "index_baseline_amd_per_sqm": BASELINE_AMD_PER_SQM,
        "minimum_index_observations": MIN_OBSERVATIONS,
        "validated_market_estimation": False,
        "availability_verified": False
    }
