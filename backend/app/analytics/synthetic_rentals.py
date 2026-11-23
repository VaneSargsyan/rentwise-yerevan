"""Small invented fixtures only. No WSE data, files, permissions or databases."""
import pandas as pd
from .rental_statistics import REQUIRED
from ..ingestion.districts import DISTRICTS

RUN_ID='synthetic-run-001'
AUTHORIZATION_ID='synthetic-build-001'
EVALUATED_AT='2026-11-02T12:00:00Z'
OBSERVED_AT='2026-11-01T12:00:00Z'


def record(identity, district='Արաբկիր', rent=200000, area=50):
    return dict(observation_id='synthetic-observation-'+str(identity),listing_id='synthetic:'+str(identity),
        source_id=str(identity),source='synthetic',is_synthetic=True,ingestion_run_id=RUN_ID,
        authorization_id=AUTHORIZATION_ID,observed_at=OBSERVED_AT,district=district,area_sqm=area,monthly_rent_amd=rent)


def fixture(name='basic'):
    if name=='basic':
        rows=[record(1,rent=100000,area=50),record(2,rent=200000,area=50),record(3,rent=300000,area=100),
              record(4,'Կենտրոն',240000,60),record(5,'Կենտրոն',300000,60),record(6,'Կենտրոն',360000,60)]
    elif name=='empty':
        rows=[]
    elif name=='single':
        rows=[record(1)]
    elif name=='all-districts':
        rows=[record(i+1,district) for i,district in enumerate(DISTRICTS.values())]
    else:
        raise ValueError('Unknown built-in synthetic fixture')
    return pd.DataFrame(rows,columns=REQUIRED)
