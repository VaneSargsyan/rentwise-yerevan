"""Shared model construction for rental research."""

from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ..ingestion.districts import DISTRICTS

NUMERIC = ("area_sqm", "rooms", "floor", "total_floors")
FEATURES = ("district",) + NUMERIC

def build_model(name, seed=42):
    numeric=Pipeline([('imputer',SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True)),
                      ('scaler',StandardScaler())])
    categorical=OneHotEncoder(categories=[sorted(DISTRICTS.values())],handle_unknown='error',drop='first',sparse_output=True)
    preprocessor=ColumnTransformer([('numeric',numeric,list(NUMERIC)),('district',categorical,['district'])],remainder='drop',sparse_threshold=1.0)
    if name=='median_baseline':
        estimator=DummyRegressor(strategy='median')
    elif name=='linear_regression':
        estimator=LinearRegression(fit_intercept=True,copy_X=True,n_jobs=1,positive=False)
    elif name=='random_forest':
        estimator=RandomForestRegressor(n_estimators=64,max_depth=10,min_samples_leaf=2,criterion='squared_error',min_samples_split=2,
                                       max_features=1.0,bootstrap=True,random_state=seed,n_jobs=1)
    else:
        raise ValueError('Unknown research model')
    return Pipeline([('preprocessor',preprocessor),('model',estimator)])
