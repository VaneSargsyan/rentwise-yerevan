"""Invented rental generator. Prices have no empirical Yerevan market meaning."""
import numpy as np
import pandas as pd

from .synthetic_rentals import record
from .rental_statistics import REQUIRED, OPTIONAL
from ..ingestion.districts import DISTRICTS

GENERATOR_VERSION = '1.0.0'
ML_EXTRA = ('rooms','floor','total_floors','property_group_id')
COLUMNS = REQUIRED + OPTIONAL + ML_EXTRA


def generate_dataset(*, seed=42, groups_per_district=12, include_edge_cases=True):
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError('Invalid synthetic seed')
    if type(groups_per_district) is not int or not 0 <= groups_per_district <= 100:
        raise ValueError('Synthetic groups per district must be between zero and 100')
    if type(include_edge_cases) is not bool:
        raise ValueError('Edge-case flag must be boolean')
    rng = np.random.default_rng(seed)
    rows=[]
    identity=0
    for d,district in enumerate(sorted(DISTRICTS.values())):
        for g in range(groups_per_district):
            area=float(rng.integers(28,131))
            rooms=int(min(5,max(1,round(area/30))))
            total=int(rng.integers(5,21))
            floor=0 if g==0 else int(rng.integers(0,total+1))
            group=f'synthetic-property-{d:02d}-{g:03d}'
            # Arbitrary generator coefficients, deliberately NOT market-derived.
            base=60000+area*2200+rooms*12000+d*2500+floor*500
            for repeat in range(2):
                identity+=1
                rent=float(round(base+float(rng.normal(0,8000))+repeat*1000,2))
                row=record(identity,district,rent,area)
                row.update(rooms=None if g%7==3 else rooms, floor=None if g%6==2 else floor,
                    total_floors=None if g%8==4 else total, property_group_id=group,
                    original_currency='AMD', original_price=str(rent))
                rows.append(row)
    if rows and include_edge_cases:
        rows.append(dict(rows[0]))  # All copies must be excluded, never split.
        for changes in (dict(area_sqm=0),dict(floor=8,total_floors=4),dict(monthly_rent_amd=None),dict(area_sqm=None)):
            identity+=1
            row=dict(rows[1],observation_id=f'synthetic-observation-{identity}',listing_id=f'synthetic:{identity}',
                     source_id=str(identity),property_group_id=f'synthetic-invalid-{identity}')
            row.update(changes)
            rows.append(row)
    return pd.DataFrame(rows,columns=COLUMNS)
