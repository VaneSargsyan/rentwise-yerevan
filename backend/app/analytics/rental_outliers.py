"""Synthetic-only, district-scoped leave-one-out MAD price comparisons."""
from collections import Counter
import hashlib
import json
import math

import numpy as np
import pandas as pd

from . import rental_statistics as stats
from ..governance.permission_policy import opaque, utc

VERSION = 1
MAD_NORMAL_SCALE = 1.4826


def detect_outliers(frame, *, ingestion_run_id, authorization_id, evaluated_at,
                    minimum_peers=5, score_threshold=3.5):
    """Return a deterministic report; synthetic labels never confer real permission.

    Each valid target is compared against other valid listings in its district.
    Zero MAD is unclassifiable, even for a target differing from identical peers.
    There is no citywide fallback and no currency conversion.
    """
    run_id, auth_id, at = opaque(ingestion_run_id), opaque(authorization_id), utc(evaluated_at)
    return _detect(frame, run_id, auth_id, at, minimum_peers, score_threshold, source='synthetic')


def _detect(frame, run_id, auth_id, at, minimum_peers, score_threshold, *, source):
    if type(minimum_peers) is not int or minimum_peers < 3:
        raise ValueError('At least three reference peers are required')
    if (isinstance(score_threshold, (bool, complex)) or not isinstance(score_threshold, (int, float))
            or not math.isfinite(score_threshold) or score_threshold <= 0):
        raise ValueError('Score threshold must be positive and finite')
    # Shared allowlist, district normalization, quality bounds and identity contract.
    valid, exclusions = stats._select(frame, run_id, auth_id, at, source=source)
    candidates = []
    for row in frame.to_dict('records'):
        # Validate membership/identity independently of analytical values. Invalid
        # identities and foreign contexts are counted but never echoed as rows.
        probe = dict(row, district='Արաբկիր', area_sqm=50, monthly_rent_amd=200000)
        checked, _ = stats._select(pd.DataFrame([probe], columns=frame.columns), run_id, auth_id, at, source=source)
        if not checked.empty:
            candidates.append(row)
    identities = Counter(row['observation_id'] for row in candidates)
    listings = Counter(row['listing_id'] for row in candidates)
    valid_by_id = {row['observation_id']:row for row in valid.to_dict('records')}
    results = []
    seen = set()
    for row in sorted(candidates, key=lambda r:(r['listing_id'], r['observation_id'])):
        key = (row['listing_id'], row['observation_id'])
        if key in seen:
            continue
        seen.add(key)
        duplicate = identities[row['observation_id']] > 1 or listings[row['listing_id']] > 1
        target = valid_by_id.get(row['observation_id'])
        entry = dict(observation_id=row['observation_id'], listing_id=row['listing_id'],
            source_id=row['source_id'], ingestion_run_id=run_id, authorization_id=auth_id,
            observed_at=utc(row['observed_at']), district=None,
            classification='invalid_input', comparison_scope='same_district_leave_one_out',
            reference_sample_size=0, reference_median_amd_per_sqm=None, reference_mad_amd_per_sqm=None,
            robust_scale_amd_per_sqm=None, score=None, lower_threshold_amd_per_sqm=None,
            upper_threshold_amd_per_sqm=None, monthly_rent_per_sqm_amd=None,
            currency_provenance=None, reason_codes=[])
        if duplicate:
            # Conflicting duplicates have no chosen values/provenance. Never pick
            # first/last evidence merely because the input order happens to differ.
            entry['observed_at'] = None
            entry['reason_codes'] = ['duplicate_observation_or_listing']
        elif target is None:
            entry['currency_provenance'] = {k:None if pd.isna(row.get(k)) else row.get(k) for k in stats.OPTIONAL}
            _, reasons = stats._select(pd.DataFrame([row], columns=frame.columns), run_id, auth_id, at, source=source)
            entry['reason_codes'] = sorted(reasons)
        else:
            entry['district'] = target['district']
            entry['monthly_rent_per_sqm_amd'] = stats._display(target['monthly_rent_per_sqm_amd'])
            entry['currency_provenance'] = {k:None if pd.isna(target[k]) else target[k] for k in stats.OPTIONAL}
            peers = valid.loc[valid['district'].eq(target['district']) & ~valid['observation_id'].eq(target['observation_id']),
                              'monthly_rent_per_sqm_amd']
            n = len(peers)
            entry['reference_sample_size'] = n
            entry['classification'] = 'insufficient_data'
            if n:
                median = float(peers.median())
                mad = float((peers-median).abs().median())
                scale = MAD_NORMAL_SCALE * mad
                entry.update(reference_median_amd_per_sqm=stats._display(median),
                    reference_mad_amd_per_sqm=stats._display(mad), robust_scale_amd_per_sqm=stats._display(scale))
            if n < minimum_peers:
                entry['reason_codes'] = ['insufficient_district_peers']
            elif mad == 0:
                entry['reason_codes'] = ['zero_mad_unclassifiable']
            else:
                score = (target['monthly_rent_per_sqm_amd']-median)/scale
                entry.update(score=stats._display(score), lower_threshold_amd_per_sqm=stats._display(median-score_threshold*scale),
                             upper_threshold_amd_per_sqm=stats._display(median+score_threshold*scale))
                classification = 'unusually_high' if score > score_threshold else 'unusually_low' if score < -score_threshold else 'normal'
                entry['classification'] = classification
                entry['reason_codes'] = ['above_robust_threshold' if score > score_threshold else
                                         'below_robust_threshold' if score < -score_threshold else 'within_robust_threshold']
        results.append(entry)
    # Full-precision validated rows, including provenance, define the comparison
    # population fingerprint. Display rounding never controls classification.
    canonical = json.dumps([{k:None if pd.isna(v) else v for k,v in r.items()} for r in valid.to_dict('records')],
                           ensure_ascii=False, sort_keys=True, separators=(',',':'), allow_nan=False)
    counts = Counter(r['classification'] for r in results)
    report = dict(mode='report-only',input_kind='synthetic_only',outlier_version=VERSION,
        snapshot=dict(ingestion_run_id=run_id,authorization_id=auth_id,evaluated_at=at),
        parameters=dict(minimum_peers=minimum_peers,score_threshold=float(score_threshold),mad_normal_scale=MAD_NORMAL_SCALE),
        formula='score = (target_amd_per_sqm - peer_median) / (1.4826 * peer_MAD)',
        input_count=len(frame),reference_eligible_count=len(valid),result_count=len(results),
        exclusion_reason_counts=exclusions,
        classification_counts={k:counts[k] for k in ('normal','unusually_high','unusually_low','insufficient_data','invalid_input')},
        district_reference_counts=[dict(district=d,count=int(valid['district'].eq(d).sum())) for d in sorted(stats.DISTRICTS.values())],
        dataset_sha256=hashlib.sha256(canonical.encode()).hexdigest(),rounding_decimals=stats.DECIMALS,
        pandas_version=pd.__version__,numpy_version=np.__version__,results=results,
        limitations=['synthetic_only','not_fraud_or_predatory_pricing_detection','not_fair_market_valuation',
                     'listing_ids_do_not_identify_unique_physical_properties','no_citywide_fallback',
                     'quality_policy_exclusions_can_bias_reference_population'],
        currency_conversion_performed=False,database_accessed=False,files_written=False,real_data_authorized=False)
    return report
