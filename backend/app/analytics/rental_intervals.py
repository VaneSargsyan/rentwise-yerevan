"""Synthetic split-conformal experiment. Never a real-market coverage guarantee."""
from dataclasses import dataclass
from decimal import Decimal,ROUND_FLOOR,ROUND_CEILING
import hashlib,json,math
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import GroupShuffleSplit,GroupKFold
from . import rental_ml as ml
from .synthetic_ml import generate_dataset,GENERATOR_VERSION
from ..ingestion.districts import DISTRICTS

VERSION='synthetic-conformal-1.0.0'
COVERAGE=0.9
_SEAL=object()


def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()


def calibration_quantile(residuals,coverage=COVERAGE):
    """ceil((n+1)*coverage)-th order statistic, without interpolation or capping."""
    if isinstance(coverage,bool) or not isinstance(coverage,(float,int)) or not math.isfinite(coverage) or not 0<coverage<1:raise ValueError('Invalid nominal coverage')
    raw=np.asarray(residuals)
    if raw.dtype.kind not in ('i','u','f'):raise ValueError('Numeric residuals required')
    values=raw.astype(float)
    if values.ndim!=1 or not len(values) or not np.isfinite(values).all() or (values<0).any():raise ValueError('Invalid calibration residuals')
    rank=math.ceil((len(values)+1)*coverage)
    if rank>len(values):raise ValueError('Insufficient calibration sample for finite interval')
    return float(np.sort(values)[rank-1]),rank


def _splits(frame,seed):
    development,test=next(GroupShuffleSplit(n_splits=1,test_size=.2,random_state=seed).split(frame,groups=frame.property_group_id))
    fit,cal=next(GroupShuffleSplit(n_splits=1,test_size=.25,random_state=(seed+1)%(2**32)).split(frame.iloc[development],groups=frame.iloc[development].property_group_id))
    return development[fit],development[cal],test


@dataclass(frozen=True)
class IntervalModel:
    pipeline: object
    selected_model: str
    quantile: float
    seed: int
    dataset_sha256: str
    report_sha256: str
    calibration_count: int
    seal: object


def _finite_predictions(model,x):
    predicted=np.asarray(model.predict(x),dtype=float)
    if predicted.ndim!=1 or len(predicted)!=len(x) or not np.isfinite(predicted).all():raise ValueError('Invalid predictions')
    return predicted


def _coverage_summary(actual, predicted, quantile):
    lower = np.maximum(0, predicted - quantile)
    upper = predicted + quantile
    if (upper < lower).any():
        raise ValueError('Invalid holdout intervals')
    covered = (actual >= lower) & (actual <= upper)
    return dict(count=len(actual), covered_count=int(covered.sum()),
                empirical_coverage=float(covered.mean()),
                mean_interval_width_amd=float((upper - lower).mean())), covered


def _train(frame,seed=42):
    clean,exclusions=ml._prepare(frame)
    # Value-blind representative: lexicographically first observation ID per assigned group.
    representatives=clean.sort_values(['property_group_id','observation_id'],kind='stable').drop_duplicates('property_group_id').reset_index(drop=True)
    if len(representatives)<50:raise ValueError('At least fifty synthetic property groups required')
    canonical=representatives.to_csv(index=False,lineterminator='\n',na_rep='',float_format='%.17g')
    data_sha=hashlib.sha256(canonical.encode()).hexdigest()
    fit,cal,test=_splits(representatives,seed)
    if min(len(fit),len(cal),len(test))<9:raise ValueError('Insufficient split population')
    x=representatives.loc[:,ml.FEATURES];y=representatives.monthly_rent_amd.to_numpy()
    folds=list(GroupKFold(n_splits=3).split(x.iloc[fit],groups=representatives.iloc[fit].property_group_id))
    names=('median_baseline','linear_regression','random_forest');validation={};models={}
    for name in names:
        errors=[]
        for train,valid in folds:
            candidate=ml._pipeline(name,seed);candidate.fit(x.iloc[fit[train]],y[fit[train]])
            errors.append(float(mean_absolute_error(y[fit[valid]],_finite_predictions(candidate,x.iloc[fit[valid]]))))
        validation[name]=float(np.mean(errors))
        candidate=ml._pipeline(name,seed);candidate.fit(x.iloc[fit],y[fit]);models[name]=candidate
    selected=min(names,key=lambda name:(validation[name],name))
    residuals=np.abs(y[cal]-_finite_predictions(models[selected],x.iloc[cal]))
    quantile,rank=calibration_quantile(residuals)
    test_predictions = {name: _finite_predictions(model, x.iloc[test]) for name, model in models.items()}
    predicted = test_predictions[selected]
    holdout, covered = _coverage_summary(y[test], predicted, quantile)
    median = models['median_baseline']
    baseline_quantile, baseline_rank = calibration_quantile(np.abs(y[cal] - _finite_predictions(median, x.iloc[cal])))
    baseline_interval, _ = _coverage_summary(y[test], test_predictions['median_baseline'], baseline_quantile)
    splits={}
    for name,indices in (('proper_training',fit),('calibration',cal),('holdout',test)):
        selected_rows=representatives.iloc[indices]
        splits[name]=dict(count=len(indices),property_group_ids=selected_rows.property_group_id.tolist(),observation_ids=selected_rows.observation_id.tolist())
    district_metrics=[]
    for district in sorted(DISTRICTS.values()):
        mask=representatives.iloc[test].district.eq(district).to_numpy();n=int(mask.sum());enough=n>=5
        district_metrics.append(dict(district=district,count=n,reason_code=None if enough else 'insufficient_district_holdout_groups',
            empirical_coverage=float(covered[mask].mean()) if enough else None,
            point_metrics=ml._metrics(y[test][mask],predicted[mask],n) if enough else None))
    report=dict(schema_version='1.0.0',model_version=VERSION,input_kind='synthetic_only',generator_version=GENERATOR_VERSION,seed=seed,
        groups_per_district=24,raw_record_count=len(frame),eligible_record_count=len(clean),representative_count=len(representatives),exclusions=exclusions,
        feature_schema_version=ml.FEATURE_SCHEMA_VERSION, features=list(ml.FEATURES), versions=ml.experiment_versions(),
        dataset_sha256=data_sha,representative_selection='first_observation_id_per_assigned_synthetic_group',splits=splits,
        method='split_conformal_absolute_residual',nominal_coverage=COVERAGE,calibration_rank=rank,calibration_quantile_amd=quantile,
        selection='proper_training_only_GroupKFold_MAE_then_model_name',validation_mae_amd=validation,selected_model=selected,
        holdout=dict(holdout, point_metrics=ml._metrics(y[test],predicted,len(test)),
            baseline_metrics={name:ml._metrics(y[test],predictions,len(test)) for name,predictions in test_predictions.items()}),
        median_baseline_interval=dict(baseline_interval, calibration_rank=baseline_rank, calibration_quantile_amd=baseline_quantile),
        district_metrics=district_metrics,coverage_scope='marginal_synthetic_group_representatives',exchangeability_verified=False,
        operational_authorization=False,real_data_eligible=False,verified_fair_market_rent=False,
        database_accessed=False,network_accessed=False,currency_conversion_performed=False,model_artifacts_written=False,
        limitations=['synthetic_generator_only','no_real_market_coverage_claim','exchangeability_assumption_not_independently_verified',
            'no_district_conditional_coverage_guarantee','not_a_confidence_interval_for_mean_rent','separate_model_from_existing_estimate',
            'assigned_groups_do_not_prove_unique_real_properties'])
    report['report_sha256']=digest(report)
    model=IntervalModel(models[selected],selected,quantile,seed,data_sha,report['report_sha256'],len(cal),_SEAL)
    return model,report


def train_interval_experiment(*,seed=42):
    """Only built-in generator; no external data/model or serialized artifact argument."""
    return _train(generate_dataset(seed=seed,groups_per_district=24,include_edge_cases=True),seed)


def predict_interval(model,features):
    if type(model) is not IntervalModel or model.seal is not _SEAL:raise ValueError('Synthetic interval model required')
    validated=ml.validate_features(features)
    prediction=float(_finite_predictions(model.pipeline,pd.DataFrame([validated],columns=ml.FEATURES))[0])
    if prediction<=0 or not math.isfinite(model.quantile) or model.quantile<0:raise ValueError('Invalid prediction interval')
    lower=float(Decimal(str(max(0.,prediction-model.quantile))).quantize(Decimal('.01'),rounding=ROUND_FLOOR))
    upper=float(Decimal(str(prediction+model.quantile)).quantize(Decimal('.01'),rounding=ROUND_CEILING))
    if not math.isfinite(upper) or upper<=0:raise ValueError('Invalid prediction interval')
    return dict(schema_version='1.0.0',input_kind='synthetic_only',estimated_monthly_rent_amd=round(prediction,2),currency='AMD',
        interval_lower_amd=lower,interval_upper_amd=upper,nominal_coverage=COVERAGE,method='split_conformal_absolute_residual',
        coverage_scope='marginal_synthetic_group_representatives',exchangeability_verified=False,model_version=VERSION,selected_model=model.selected_model,
        calibration_count=model.calibration_count,training_provenance=dict(kind='synthetic_only',generator_version=GENERATOR_VERSION,seed=model.seed,dataset_sha256=model.dataset_sha256),
        report_sha256=model.report_sha256,missing_features=[k for k in ml.NUMERIC if pd.isna(validated[k])],
        operational_authorization=False,real_data_eligible=False,verified_fair_market_rent=False,real_market_uncertainty_available=False)
