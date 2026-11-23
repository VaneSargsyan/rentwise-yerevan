"""Invented structured examples; no source data or unavailable behavioral signals."""
from .synthetic_outliers import fixture as outlier_fixture


def fixture(name='demonstration'):
    if name == 'empty':
        return outlier_fixture('empty')
    if name != 'demonstration':
        raise ValueError('Unknown built-in synthetic fixture')
    frame = outlier_fixture()
    frame['floor'] = 0
    frame['total_floors'] = 9
    frame['latitude'] = 40.18
    frame['longitude'] = 44.51
    frame['original_currency'] = 'AMD'
    frame['original_price'] = frame['monthly_rent_amd'].map(str)
    return frame
