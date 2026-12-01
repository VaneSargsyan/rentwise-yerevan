"""Experimental district price indexes and baseline value tiers."""

import math
from collections import defaultdict
from statistics import median

BASELINE_AMD_PER_SQM = 6000
MIN_OBSERVATIONS = 5


def classify_index(index):

    if index is None:
        return "unassessed"

    if index >= 125:
        return "premium"

    if index >= 100:
        return "standard"

    if index >= 75:
        return "below_baseline"

    return "low_cost"


def calculate_price_indexes(dataset):

    groups = defaultdict(list)

    for item in dataset["listings"]:

        value = float(item["amd_per_sqm"])

        if not math.isfinite(value) or value <= 0:
            raise ValueError("Invalid price per square meter")

        groups[item["district"]].append(value)

    result = {}

    for district, values in groups.items():

        count = len(values)
        median_sqm = median(values)

        index = (
            median_sqm / BASELINE_AMD_PER_SQM * 100
            if count >= MIN_OBSERVATIONS
            else None
        )

        result[district] = {
            "district": district,
            "observations": count,
            "median_per_sqm": round(median_sqm, 2),
            "price_index": round(index, 2)
                if index is not None else None,
            "value_tier": classify_index(index),
            "baseline_amd_per_sqm": BASELINE_AMD_PER_SQM,
            "minimum_observations": MIN_OBSERVATIONS,
            "experimental": True
        }

    return result


def district_value_context(indexes, district):

    return indexes.get(district, {
        "district": district,
        "observations": 0,
        "median_per_sqm": None,
        "price_index": None,
        "value_tier": "unassessed",
        "baseline_amd_per_sqm": BASELINE_AMD_PER_SQM,
        "minimum_observations": MIN_OBSERVATIONS,
        "experimental": True
    })
