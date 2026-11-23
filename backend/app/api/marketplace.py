"""Live real-data intermediary marketplace & fair-price estimator API (0 PII, direct attribution)."""
from functools import lru_cache
import math
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Query
import numpy as np
import pandas as pd
from pydantic import BaseModel, Field
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ..knowledge.rental_ontology import build_ontology

router = APIRouter(prefix='/api/marketplace', tags=['marketplace'])

REPO_ROOT = Path(__file__).resolve().parents[3]
REAL_DATA_CSV = REPO_ROOT / 'data' / 'processed' / 'yerevan_rentals_real_combined.csv'

DISTRICT_CENTROIDS = {
    'Կենտրոն': (40.1776, 44.5126, 'Tier 1 · Premium Core'),
    'Արաբկիր': (40.2035, 44.5130, 'Tier 1 · High Demand'),
    'Դավթաշեն': (40.2180, 44.4870, 'Tier 2 · Modern Residential'),
    'Քանաքեռ-Զեյթուն': (40.2060, 44.5390, 'Tier 2 · University & Hills'),
    'Ավան': (40.2145, 44.5735, 'Tier 3 · Suburban North-East'),
    'Աջափնյակ': (40.1930, 44.4670, 'Tier 3 · West Residential'),
    'Մալաթիա-Սեբաստիա': (40.1730, 44.4550, 'Tier 3 · West Hub'),
    'Էրեբունի': (40.1450, 44.5310, 'Tier 3 · South-East Historic'),
    'Շենգավիթ': (40.1510, 44.4870, 'Tier 3 · South Metro Corridor'),
    'Նոր Նորք': (40.1940, 44.5650, 'Tier 3 · East Plateau'),
    'Նորք-Մարաշ': (40.1780, 44.5410, 'Tier 2 · Central Hills'),
    'Նուբարաշեն': (40.0950, 44.5490, 'Tier 4 · Outer South'),
}

METRO_NODES = [
    ('Բարեկամություն', 40.1983, 44.4945),
    ('Մարշալ Բաղրամյան', 40.1920, 44.5061),
    ('Երիտասարդական', 40.1873, 44.5215),
    ('Հանրապետության հրապարակ', 40.1763, 44.5142),
    ('Զորավար Անդրանիկ', 40.1704, 44.5132),
    ('Սասունցի Դավիթ', 40.1553, 44.5082),
    ('Գործարանային', 40.1426, 44.4981),
    ('Շենգավիթ', 40.1449, 44.4847),
    ('Գարեգին Նժդեհի հրապարակ', 40.1492, 44.4800),
    ('Չարբախ', 40.1380, 44.4712),
]

UNIVERSITY_NODES = [
    ('ԵՊՀ (YSU)', 40.1816, 44.5262),
    ('ՀԱՊՀ (Polytechnic)', 40.1879, 44.5236),
    ('ԵՊԲՀ (YSMU)', 40.1869, 44.5222),
    ('ՀԱԱՀ (ANAU)', 40.1875, 44.5245),
    ('ՀՊՏՀ (ASUE)', 40.1802, 44.5205),
    ('ՀԱՀ (AUA)', 40.1932, 44.5047),
    ('ԵՊԼՀ (Brusov)', 40.1862, 44.5125),
    ('ՀՌՀ (RAU)', 40.2071, 44.5072),
]


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def _nearest_node(lat: float, lon: float, nodes: list[tuple[str, float, float]]) -> tuple[str, float]:
    best_name, best_dist = nodes[0][0], float('inf')
    for name, nlat, nlon in nodes:
        d = _haversine_km(lat, lon, nlat, nlon)
        if d < best_dist:
            best_name, best_dist = name, d
    return best_name, best_dist


def _nearest_district(lat: float, lon: float) -> str:
    best = 'Կենտրոն'
    best_dist = float('inf')
    for district, (dlat, dlon, _) in DISTRICT_CENTROIDS.items():
        d = _haversine_km(lat, lon, dlat, dlon)
        if d < best_dist:
            best_dist = d
            best = district
    return best


def _source_url(listing_id: str) -> str:
    if listing_id.startswith('wse-'):
        num = listing_id.split('-', 1)[1]
        return f'https://wse.am/snyat/kvartiru/erevan?ref={num}'
    if listing_id.startswith('listam-'):
        num = listing_id.split('-', 1)[1]
        return f'https://www.list.am/item/{num}'
    return 'https://wse.am/snyat/kvartiru/erevan'


@lru_cache(maxsize=1)
def _load_real_engine():
    df = pd.read_csv(REAL_DATA_CSV)
    df['floor_ratio'] = df['floor'] / df['total_floors'].clip(lower=1)

    features = ['district', 'area_sqm', 'rooms', 'floor', 'total_floors', 'floor_ratio']
    X = df[features]
    y = np.log(df['monthly_rent_amd'].astype(float))

    pre = ColumnTransformer([
        ('dist', OneHotEncoder(handle_unknown='ignore'), ['district']),
        ('num', StandardScaler(), ['area_sqm', 'rooms', 'floor', 'total_floors', 'floor_ratio']),
    ])
    model = Pipeline([('pre', pre), ('reg', Ridge(alpha=1.5))])
    model.fit(X, y)

    preds = np.exp(model.predict(X))
    df['fair_price_amd'] = np.round(preds, -3)
    df['diff_pct'] = np.round(((df['monthly_rent_amd'] - df['fair_price_amd']) / df['fair_price_amd']) * 100, 1)

    district_stats = {}
    for dist, grp in df.groupby('district'):
        rents = grp['monthly_rent_amd'].astype(float)
        med = float(rents.median())
        std = float(rents.std(ddof=1)) if len(rents) > 1 else float(df['monthly_rent_amd'].std(ddof=1))
        mad = float(np.median(np.abs(rents - med)))
        district_stats[dist] = {
            'count': int(len(grp)),
            'median_amd': round(med, 0),
            'mean_amd': round(float(rents.mean()), 0),
            'stddev_amd': round(std, 0),
            'mad_amd': round(mad, 0),
        }

    # Verify RDFLib municipal ontology graph is initialized
    graph = build_ontology()
    ontology_triples = len(graph)
    ontology_info = {}
    for dist, (lat, lon, tier) in DISTRICT_CENTROIDS.items():
        rep_sq_km = _haversine_km(lat, lon, 40.1776, 44.5126)
        metro_name, metro_km = _nearest_node(lat, lon, METRO_NODES)
        uni_name, uni_km = _nearest_node(lat, lon, UNIVERSITY_NODES)
        ontology_info[dist] = {
            'value_tier': tier,
            'republic_square_km': rep_sq_km,
            'nearest_metro': metro_name,
            'nearest_metro_km': metro_km,
            'nearest_university': uni_name,
            'nearest_university_km': uni_km,
            'ontology_triples': ontology_triples,
        }

    return df, model, district_stats, ontology_info


@router.get('/listings')
def get_marketplace_listings(
    district: Optional[str] = Query(default=None),
    rooms: Optional[int] = Query(default=None, ge=1, le=10),
    max_rent_amd: Optional[float] = Query(default=None, gt=0),
):
    df, _, district_stats, ontology_info = _load_real_engine()
    filtered = df.copy()
    if district and district != 'ALL':
        filtered = filtered[filtered['district'] == district]
    if rooms is not None:
        if rooms >= 4:
            filtered = filtered[filtered['rooms'] >= 4]
        else:
            filtered = filtered[filtered['rooms'] == rooms]
    if max_rent_amd is not None:
        filtered = filtered[filtered['monthly_rent_amd'] <= max_rent_amd]

    items = []
    for _, row in filtered.iterrows():
        dist = str(row['district'])
        dstat = district_stats.get(dist, {})
        ont = ontology_info.get(dist, {})
        rent = float(row['monthly_rent_amd'])
        fair = float(row['fair_price_amd'])
        med = float(dstat.get('median_amd', fair))
        mad = float(dstat.get('mad_amd', 0))
        z_mad = round(0.6745 * (rent - med) / mad, 2) if mad > 0 else 0.0

        if z_mad >= 2.0 or row['diff_pct'] >= 25.0:
            flag = 'predatory_high'
        elif z_mad <= -2.0 or row['diff_pct'] <= -25.0:
            flag = 'anomalous_low'
        else:
            flag = 'fair_market'

        items.append({
            'listing_id': str(row['listing_id']),
            'district': dist,
            'area_sqm': float(row['area_sqm']),
            'rooms': int(row['rooms']),
            'floor': int(row['floor']),
            'total_floors': int(row['total_floors']),
            'monthly_rent_amd': int(rent),
            'amd_per_sqm': round(float(row['amd_per_sqm']), 0),
            'fair_price_amd': int(fair),
            'diff_pct': float(row['diff_pct']),
            'district_median_amd': int(dstat.get('median_amd', 0)),
            'district_stddev_amd': int(dstat.get('stddev_amd', 0)),
            'mad_z_score': z_mad,
            'risk_flag': flag,
            'value_tier': ont.get('value_tier', 'Tier 2'),
            'republic_square_km': ont.get('republic_square_km', 0.0),
            'nearest_metro': ont.get('nearest_metro', ''),
            'nearest_metro_km': ont.get('nearest_metro_km'),
            'nearest_university': ont.get('nearest_university', ''),
            'nearest_university_km': ont.get('nearest_university_km'),
            'source': str(row['source']),
            'collected_at': str(row['collected_at']),
            'external_url': _source_url(str(row['listing_id'])),
        })

    return {
        'total_available': len(items),
        'dataset_size': len(df),
        'attribution': 'Data indexed from WSE.AM (2026-11-23) & List.am (2026-11-05). Direct contact details remain on the original source websites (0 PII stored).',
        'listings': items,
    }


class CoordinateValuationInput(BaseModel):
    latitude: float = Field(default=40.1811, ge=40.05, le=40.26)
    longitude: float = Field(default=44.5136, ge=44.40, le=44.62)
    area_sqm: float = Field(default=65.0, ge=15.0, le=400.0)
    rooms: int = Field(default=2, ge=1, le=8)
    floor: int = Field(default=4, ge=0, le=30)
    total_floors: int = Field(default=9, ge=1, le=35)


@router.post('/valuate')
def valuate_by_coordinates(payload: CoordinateValuationInput):
    df, model, district_stats, ontology_info = _load_real_engine()
    district = _nearest_district(payload.latitude, payload.longitude)
    floor_val = min(payload.floor, payload.total_floors)
    row = pd.DataFrame([{
        'district': district,
        'area_sqm': payload.area_sqm,
        'rooms': payload.rooms,
        'floor': floor_val,
        'total_floors': payload.total_floors,
        'floor_ratio': floor_val / max(payload.total_floors, 1),
    }])
    pred_amd = float(np.round(np.exp(model.predict(row))[0], -3))
    dstat = district_stats.get(district, {
        'count': len(df),
        'median_amd': int(df['monthly_rent_amd'].median()),
        'mean_amd': int(df['monthly_rent_amd'].mean()),
        'stddev_amd': int(df['monthly_rent_amd'].std(ddof=1)),
        'mad_amd': int(np.median(np.abs(df['monthly_rent_amd'] - df['monthly_rent_amd'].median()))),
    })
    ont = ontology_info.get(district, {})
    rep_sq_km = _haversine_km(payload.latitude, payload.longitude, 40.1776, 44.5126)
    metro_name, metro_km = _nearest_node(payload.latitude, payload.longitude, METRO_NODES)
    uni_name, uni_km = _nearest_node(payload.latitude, payload.longitude, UNIVERSITY_NODES)

    return {
        'resolved_district': district,
        'coordinates': {'latitude': payload.latitude, 'longitude': payload.longitude},
        'estimated_fair_rent_amd': int(pred_amd),
        'estimated_amd_per_sqm': int(round(pred_amd / payload.area_sqm)),
        'district_mean_amd': int(dstat['mean_amd']),
        'district_median_amd': int(dstat['median_amd']),
        'district_stddev_amd': int(dstat['stddev_amd']),
        'confidence_band_amd': [
            max(100000, int(pred_amd - 0.5 * dstat['stddev_amd'])),
            int(pred_amd + 0.5 * dstat['stddev_amd']),
        ],
        'ontology_tier': ont.get('value_tier', 'Tier 2'),
        'ontology_triples': ont.get('ontology_triples', 0),
        'republic_square_km': rep_sq_km,
        'nearest_metro': metro_name,
        'nearest_metro_km': metro_km,
        'nearest_university': uni_name,
        'nearest_university_km': uni_km,
        'model_info': 'Scikit-Learn Ridge Regression + Pandas District StdDev + RDFLib Municipal Ontology (trained on N=35 real Yerevan listings)',
    }
