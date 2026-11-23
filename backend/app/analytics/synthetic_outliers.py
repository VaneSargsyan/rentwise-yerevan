"""Invented examples spanning all five price anomaly classifications."""
import pandas as pd
from .synthetic_rentals import record
from .rental_statistics import REQUIRED


def fixture(name='demonstration'):
    if name == 'empty':
        return pd.DataFrame(columns=REQUIRED)
    if name != 'demonstration':
        raise ValueError('Unknown built-in synthetic fixture')
    # Six central peers, two contrasting targets; all within existing quality bounds.
    rows = [record(i+1,rent=price*50) for i,price in enumerate((3800,3900,4000,4100,4200,4300,12000,1000))]
    rows += [record(9,'Կենտրոն'),record(10,area=0)]
    return pd.DataFrame(rows,columns=REQUIRED)
