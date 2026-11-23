"""In-memory synthetic ML research. No file, database, network or service integration."""
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import math

import numpy as np
import pandas as pd
import sklearn
import scipy
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from . import rental_statistics as stats
from .synthetic_ml import generate_dataset,GENERATOR_VERSION,COLUMNS
from .synthetic_rentals import RUN_ID,AUTHORIZATION_ID,EVALUATED_AT
from ..governance.permission_policy import opaque,utc
from ..ingestion.districts import DISTRICTS,normalize_district
from ..ingestion.validation import QualityPolicy

MODEL_VERSION='synthetic-research-1.0.0'
FEATURE_SCHEMA_VERSION='1.0.0'
NUMERIC=('area_sqm','rooms','floor','total_floors')
FEATURES=('district',)+NUMERIC
_SEAL=object()


def validate_features(values):
    """Strict prediction-time schema. Missing optional numerics stay NaN, floor 0 stays 0."""
    if not isinstance(values,dict) or set(values)-set(FEATURES):
        raise ValueError('Unsupported apartment feature schema')
    district=normalize_district(values.get('district'))
    if district is None:
        raise ValueError('A known Yerevan district is required')
    output={'district':district}
    p=QualityPolicy()
    for field in NUMERIC:
        value=values.get(field)
        if not pd.api.types.is_scalar(value):
            raise ValueError('Scalar feature required')
        missing=value is None or value is pd.NA or bool(pd.isna(value))
        if missing:
            if field=='area_sqm':
                raise ValueError('Area is required')
            output[field]=np.nan
            continue
        if isinstance(value,(bool,complex)) or type(value).__name__=='bool_':
            raise ValueError('Invalid numeric feature')
        try:
            number=float(value)
        except (ValueError,TypeError,OverflowError):
            raise ValueError('Invalid numeric feature') from None
        if not math.isfinite(number):
            raise ValueError('Finite features required')
        low,high=(p.min_area,p.max_area) if field=='area_sqm' else (1,p.max_rooms) if field=='rooms' else (0 if field=='floor' else 1,p.max_floors)
        if not low <= number <= high or (field!='area_sqm' and not number.is_integer()):
            raise ValueError('Feature outside structural bounds')
        output[field]=number
    if pd.notna(output['floor']) and pd.notna(output['total_floors']) and output['floor']>output['total_floors']:
        raise ValueError('Floor exceeds total floors')
    return output


def _prepare(frame):
    """Internal generator fixture validation, not an externally authorized dataset loader."""
    if not isinstance(frame,pd.DataFrame) or frame.columns.duplicated().any() or set(frame.columns)!=set(COLUMNS):
        raise ValueError('Synthetic training schema required')
    core,reasons=stats._select(frame.loc[:,stats.REQUIRED+stats.OPTIONAL],RUN_ID,AUTHORIZATION_ID,EVALUATED_AT)
    # Identity collisions have already been excluded before feature validation.
    originals={}
    for r in frame.to_dict('records'):
        try:
            stamp=utc(r['observed_at'])
            if (r['source']=='synthetic' and r['is_synthetic'] is True and r['ingestion_run_id']==RUN_ID
                    and r['authorization_id']==AUTHORIZATION_ID and stamp<=utc(EVALUATED_AT)):
                originals[(r['observation_id'],r['listing_id'],r['source_id'],stamp)]=r
        except (ValueError,TypeError):
            continue
    records=[]
    counts=Counter(reasons)
    for row in core.to_dict('records'):
        original=originals[(row['observation_id'],row['listing_id'],row['source_id'],row['observed_at'])]
        try:
            group=opaque(original['property_group_id'])
            if not group.startswith('synthetic-') or original['original_currency']!='AMD' or float(original['original_price'])!=row['monthly_rent_amd']:
                raise ValueError('Synthetic provenance mismatch')
            features=validate_features({k:original[k] for k in FEATURES})
        except (ValueError,TypeError):
            counts['invalid_features_or_synthetic_provenance']+=1
            continue
        records.append(dict(features,observation_id=row['observation_id'],listing_id=row['listing_id'],
            property_group_id=group,monthly_rent_amd=row['monthly_rent_amd']))
    return pd.DataFrame(records,columns=FEATURES+('observation_id','listing_id','property_group_id','monthly_rent_amd')).sort_values('observation_id').reset_index(drop=True),dict(sorted(counts.items()))


def _pipeline(name,seed):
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


def _metrics(actual,predicted,group_count):
    n=len(actual)
    if not n:
        return dict(sample_size=0,property_groups=group_count,mae_amd=None,rmse_amd=None,r2=None,r2_reason='empty')
    r2_reason='too_few_independent_groups' if n<3 or group_count<3 else 'constant_target' if np.ptp(actual)==0 else None
    return dict(sample_size=n,property_groups=group_count,mae_amd=round(float(mean_absolute_error(actual,predicted)),6),
        rmse_amd=round(float(mean_squared_error(actual,predicted)**0.5),6),
        r2=None if r2_reason else round(float(r2_score(actual,predicted)),6),r2_reason=r2_reason)


def experiment_versions():
    return dict(sklearn=sklearn.__version__, scipy=scipy.__version__,
                numpy=np.__version__, pandas=pd.__version__)


def _splits(frame,seed):
    groups=frame['property_group_id']
    train,test=next(GroupShuffleSplit(n_splits=1,test_size=0.25,random_state=seed).split(frame,groups=groups))
    folds=list(GroupKFold(n_splits=min(3,groups.iloc[train].nunique())).split(frame.iloc[train],groups=groups.iloc[train]))
    return train,test,folds


@dataclass(frozen=True)
class ResearchModel:
    _pipeline: object
    selected_model: str
    dataset_sha256: str
    seed: int
    _seal: object


def _train(frame,seed):
    """Internal synthetic fixture seam for edge-case tests. Public entry generates data."""
    clean,exclusions=_prepare(frame)
    canonical=clean.to_csv(index=False,lineterminator='\n',na_rep='',float_format='%.17g')
    digest=hashlib.sha256(canonical.encode()).hexdigest()
    report=dict(mode='report-only',training_kind='synthetic_only',model_version=MODEL_VERSION,
        feature_schema_version=FEATURE_SCHEMA_VERSION,generator_version=GENERATOR_VERSION,seed=seed,
        features=list(FEATURES),input_count=len(frame),eligible_count=len(clean),exclusions=exclusions,
        dataset_sha256=digest,versions=experiment_versions(),
        evaluation=dict(split='GroupShuffleSplit',test_fraction=0.25,validation='training_only_GroupKFold',
            selection='lowest_mean_fold_MAE_then_model_name',per_district_minimum_records=5,per_district_minimum_groups=3),
        preprocessing=dict(numeric_imputation='training_median_with_missing_indicators',all_missing_training_numeric_fill=0,
            scaling='training_StandardScaler',district_encoding='fixed_schema_12_district_one_hot',condition='unsupported'),
        hyperparameters=dict(median_baseline=dict(strategy='median'),linear_regression=dict(fit_intercept=True,copy_X=True,n_jobs=1,positive=False),
            random_forest=dict(n_estimators=64,max_depth=10,min_samples_leaf=2,criterion='squared_error',min_samples_split=2,max_features=1.0,bootstrap=True,random_state=seed,n_jobs=1)),
        outcome='insufficient_data',selected_model=None,validation_mae_amd={},test_metrics={},district_metrics=[],
        limitations=['synthetic_metrics_do_not_establish_real_world_accuracy','not_verified_fair_market_rent',
                     'no_confidence_intervals','assigned_synthetic_groups_not_real_property_identity',
                     'no_real_data_permission_or_training_adapter'],database_accessed=False,network_accessed=False,
        artifacts_written=False,currency_conversion_performed=False)
    if clean['property_group_id'].nunique()<6:
        report['reason_codes']=['at_least_six_property_groups_required']
        return None,report
    train,test,folds=_splits(clean,seed)
    x=clean.loc[:,FEATURES]
    y=clean['monthly_rent_amd'].to_numpy()
    report['split']=dict(train_records=len(train),test_records=len(test),train_groups=int(clean.iloc[train]['property_group_id'].nunique()),
        test_groups=int(clean.iloc[test]['property_group_id'].nunique()),validation_folds=len(folds),
        train_observation_ids=clean.iloc[train]['observation_id'].tolist(),test_observation_ids=clean.iloc[test]['observation_id'].tolist())
    validation={}
    names=('median_baseline','linear_regression','random_forest')
    for name in names:
        errors=[]
        for fit,validate in folds:
            model=_pipeline(name,seed)
            model.fit(x.iloc[train[fit]],y[train[fit]])
            errors.append(float(mean_absolute_error(y[train[validate]],model.predict(x.iloc[train[validate]]))))
        validation[name]=float(np.mean(errors))
    selected=min(names,key=lambda name:(validation[name],name))
    report['validation_mae_amd']={name:round(value,6) for name,value in validation.items()}
    report['selected_model']=selected
    fitted={}
    for name in names:
        model=_pipeline(name,seed)
        model.fit(x.iloc[train],y[train])
        fitted[name]=model
        predictions=model.predict(x.iloc[test])
        report['test_metrics'][name]=_metrics(y[test],predictions,clean.iloc[test]['property_group_id'].nunique())
    selected_predictions=fitted[selected].predict(x.iloc[test])
    for district in sorted(DISTRICTS.values()):
        mask=clean.iloc[test]['district'].eq(district).to_numpy()
        groups=int(clean.iloc[test].loc[mask,'property_group_id'].nunique())
        enough=int(mask.sum())>=5 and groups>=3
        report['district_metrics'].append(dict(district=district,sample_size=int(mask.sum()),property_groups=groups,
            reason=None if enough else 'insufficient_district_test_sample',
            metrics=_metrics(y[test][mask],selected_predictions[mask],groups) if enough else None))
    report.update(outcome='evaluated_synthetic_only',reason_codes=[])
    return ResearchModel(fitted[selected],selected,digest,seed,_SEAL),report


def train_research(*,seed=42,groups_per_district=12,include_edge_cases=True):
    """Train only from the built-in invented generator. No external dataset argument."""
    return _train(generate_dataset(seed=seed,groups_per_district=groups_per_district,include_edge_cases=include_edge_cases),seed)


def predict_rent(model,features):
    if type(model) is not ResearchModel or model._seal is not _SEAL:
        raise ValueError('An in-memory synthetic research model is required')
    validated=validate_features(features)
    output = np.asarray(model._pipeline.predict(pd.DataFrame([validated], columns=FEATURES)))
    estimate = float(output[0]) if output.shape == (1,) and output.dtype.kind in 'iuf' else math.nan
    amount = round(estimate, 2) if math.isfinite(estimate) else None
    valid = amount is not None and amount > 0
    return dict(estimated_monthly_rent_amd=amount if valid else None,currency='AMD',
        outcome='synthetic_research_estimate' if valid else 'invalid_model_output',
        model_version=MODEL_VERSION,feature_schema_version=FEATURE_SCHEMA_VERSION,selected_model=model.selected_model,
        training_provenance=dict(kind='synthetic_only',generator_version=GENERATOR_VERSION,seed=model.seed,dataset_sha256=model.dataset_sha256),
        uncertainty_available=False,uncertainty_reason='not_estimated',verified_fair_market_rent=False,
        missing_features=[k for k in NUMERIC if pd.isna(validated[k])])
