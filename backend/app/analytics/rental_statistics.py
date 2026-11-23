"""Deterministic descriptive statistics; this step accepts synthetic inputs only."""
from collections import Counter
import hashlib
import json
import math

import pandas as pd

from ..governance.permission_policy import opaque, utc
from ..ingestion.districts import DISTRICTS, normalize_district
from ..ingestion.validation import QualityPolicy

VERSION = 1
DECIMALS = 6
REQUIRED = ('observation_id','listing_id','source_id','source','is_synthetic','ingestion_run_id',
            'authorization_id','observed_at','district','area_sqm','monthly_rent_amd')
OPTIONAL = ('original_currency','original_price','fx_rate','fx_unit','fx_date','fx_source')
METRIC_FIELDS = ('mean','median','minimum','maximum','sample_stddev')


def _finite_number(value):
    try:
        return bool(pd.notna(value)) and not isinstance(value,complex) and math.isfinite(float(value))
    except (TypeError,ValueError,OverflowError):
        return False


def _display(value):
    return round(float(value),DECIMALS) if pd.notna(value) and math.isfinite(float(value)) else None


def _metrics(values):
    if values.empty:
        return {key:None for key in METRIC_FIELDS}
    return dict(mean=_display(values.mean()),median=_display(values.median()),minimum=_display(values.min()),
                maximum=_display(values.max()),sample_stddev=_display(values.std(ddof=1)) if len(values)>=2 else None)


def _select(frame, run_id, authorization_id, evaluated_at, *, source='synthetic'):
    """One selected run/authorization, one observation per listing; no upserts/fallbacks."""
    if not isinstance(frame,pd.DataFrame) or frame.columns.duplicated().any():
        raise ValueError('An allowlisted observation DataFrame is required')
    if set(REQUIRED)-set(frame.columns) or set(frame.columns)-set(REQUIRED)-set(OPTIONAL):
        raise ValueError('Missing or unsupported analytical columns')
    reasons=Counter()
    records=[]
    for row in frame.to_dict('records'):
        if not all(pd.api.types.is_scalar(value) for value in row.values()):
            raise ValueError('Analytical observations require scalar fields')
        if row['is_synthetic'] is not (source == 'synthetic') or not isinstance(row['source'],str) or row['source']!=source:
            reasons['non_synthetic_input' if source == 'synthetic' else 'outside_selected_source']+=1
            continue
        try:
            for key in ('observation_id','ingestion_run_id','authorization_id'):
                opaque(row[key])
            sid=row['source_id']
            if (not isinstance(sid,str) or not sid.isascii() or not sid.isdigit() or int(sid)<=0
                    or sid!=str(int(sid)) or row['listing_id']!=source+':'+sid):
                raise ValueError('Invalid source identity')
            observed=utc(row['observed_at'])
        except (ValueError,TypeError):
            reasons['invalid_identity_or_timestamp']+=1
            continue
        if row['ingestion_run_id']!=run_id:
            reasons['outside_selected_run']+=1
            continue
        if row['authorization_id']!=authorization_id:
            reasons['outside_selected_authorization']+=1
            continue
        if observed>evaluated_at:
            reasons['future_observation']+=1
            continue
        records.append({key:row.get(key) for key in REQUIRED+OPTIONAL} | {'observed_at':observed})
    selected=pd.DataFrame(records,columns=REQUIRED+OPTIONAL)
    # Reject all identity collisions before checking prices; never choose whichever
    # duplicate happens to have valid material values or appears first.
    duplicate=(selected.duplicated('observation_id',keep=False) | selected.duplicated('listing_id',keep=False))
    reasons['duplicate_observation_or_listing']+=int(duplicate.sum())
    selected=selected.loc[~duplicate].copy()
    selected['district']=selected['district'].map(normalize_district)
    rejected=selected['district'].isna()
    reasons['unknown_district']+=int(rejected.sum())
    selected=selected.loc[~rejected].copy()
    rejected = selected['original_currency'].notna() & ~selected['original_currency'].isin(('AMD', 'USD'))
    reasons['unsupported_original_currency'] += int(rejected.sum())
    selected = selected.loc[~rejected].copy()
    p=QualityPolicy()
    for field in ('area_sqm','monthly_rent_amd'):
        original=selected[field]
        values=pd.to_numeric(original,errors='coerce')
        finite=values.map(_finite_number)
        boolean=original.map(lambda value:type(value).__name__ in ('bool','bool_'))
        invalid=(~finite | boolean).astype(bool)
        reasons['invalid_numeric_'+field]+=int(invalid.sum())
        selected[field]=values.map(lambda value: float(value) if _finite_number(value) else float("nan"))
        selected=selected.loc[~invalid].copy()
        nonpositive=selected[field].le(0)
        reasons['nonpositive_'+field]+=int(nonpositive.sum())
        selected=selected.loc[~nonpositive].copy()
    for field,low,high in (('area_sqm',p.min_area,p.max_area),('monthly_rent_amd',p.min_rent,p.max_rent)):
        outside=~selected[field].between(low,high)
        reasons['outside_quality_policy_'+field]+=int(outside.sum())
        selected=selected.loc[~outside].copy()
    # The AMD amount is already normalized. Never use original currency/rate to
    # convert it again. Ratios are per observation, not ratio of grouped totals.
    selected['monthly_rent_per_sqm_amd']=selected['monthly_rent_amd']/selected['area_sqm']
    outside=~selected['monthly_rent_per_sqm_amd'].between(p.min_rent_sqm,p.max_rent_sqm)
    reasons['outside_quality_policy_rent_per_sqm']+=int(outside.sum())
    selected=selected.loc[~outside].copy()
    for field in ('area_sqm','monthly_rent_amd','monthly_rent_per_sqm_amd'):
        selected[field]=selected[field].astype('float64')
    return selected.sort_values(['listing_id','observation_id'],kind='stable').reset_index(drop=True),dict(sorted((k,v) for k,v in reasons.items() if v))


def summarize_rentals(frame, *, ingestion_run_id, authorization_id, evaluated_at, minimum_index_records=3):
    """Pure Pandas transform, not a permission check. No database/file input.

    Only synthetic records are admitted in this step. Context IDs select a fixture
    snapshot; they do not claim real governance approval. Future real-data support
    requires a separately reviewed adapter to the existing permission-gated pipeline.
    """
    run_id=opaque(ingestion_run_id)
    authorization_id=opaque(authorization_id)
    at=utc(evaluated_at)
    return _summarize(frame, run_id, authorization_id, at, minimum_index_records, source='synthetic')


def _district_metrics(selected, minimum_index_records):
    n=len(selected)
    city_median=selected['monthly_rent_per_sqm_amd'].median() if n else None
    city_index_usable=n>=minimum_index_records
    districts=[]
    for district in sorted(DISTRICTS.values()):
        group=selected.loc[selected['district'].eq(district)]
        count=len(group)
        codes=[]
        if not count:
            codes.append('no_records')
        elif count<minimum_index_records:
            codes.append('insufficient_records_for_index')
        if count and not city_index_usable:
            codes.append('insufficient_city_records_for_index')
        index=(float(group['monthly_rent_per_sqm_amd'].median())/float(city_median)*100
               if count>=minimum_index_records and city_index_usable else None)
        districts.append(dict(district=district,count=count,monthly_rent_amd=_metrics(group['monthly_rent_amd']),
            monthly_rent_per_sqm_amd=_metrics(group['monthly_rent_per_sqm_amd']),
            relative_rent_per_sqm_index=_display(index),reason_codes=sorted(codes)))
    city = dict(count=n, monthly_rent_amd=_metrics(selected['monthly_rent_amd']),
                monthly_rent_per_sqm_amd=_metrics(selected['monthly_rent_per_sqm_amd']))
    return city, districts


def _summarize(frame, run_id, authorization_id, at, minimum_index_records, *, source):
    if type(minimum_index_records) is not int or minimum_index_records<2:
        raise ValueError('Minimum index count must be an integer of at least two')
    selected,exclusions=_select(frame,run_id,authorization_id,at,source=source)
    n=len(selected)
    city, districts = _district_metrics(selected, minimum_index_records)
    # Include original currency evidence as opaque canonical fixture input metadata
    # in the digest, never in reported rows or statistics calculations.
    canonical=json.dumps([{key:None if pd.isna(value) else value for key,value in row.items()}
        for row in selected.to_dict('records')],ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
    digest=hashlib.sha256(canonical.encode('utf-8')).hexdigest()
    return dict(mode='report-only',statistics_version=VERSION,input_kind='synthetic_only',
        snapshot=dict(ingestion_run_id=run_id,authorization_id=authorization_id,evaluated_at=at),
        unit_of_analysis='one_observation_per_source_listing_in_selected_run',
        input_count=len(frame),included_count=n,excluded_count=len(frame)-n,exclusion_reason_counts=exclusions,
        outcome='ready_for_synthetic_descriptive_research' if n else 'empty',
        city=city,districts=districts,
        index_definition=dict(formula='100 * district_median_monthly_rent_per_sqm_amd / city_median_monthly_rent_per_sqm_amd',
            baseline='all_included_observations_in_selected_snapshot',city_base=100,
            minimum_index_records=minimum_index_records,minimum_count_is_reporting_guard_not_market_threshold=True),
        reproducibility=dict(dataset_sha256=digest,pandas_version=pd.__version__,rounding_decimals=DECIMALS,
            standard_deviation_ddof=1,quality_policy_version=1),
        limitations=['synthetic_data_only','descriptive_not_inferential','not_a_fair_rent_or_valuation_estimate',
            'listing_identity_is_not_verified_physical_property_identity','no_population_representativeness_claim',
            'quality_thresholds_are_existing_review_policy_not_market_boundaries'],
        currency_conversion_performed=False,real_data_authorized=False,database_accessed=False,network_accessed=False,files_written=False)
