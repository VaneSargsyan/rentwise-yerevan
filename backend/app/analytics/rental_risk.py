"""Versioned synthetic listing review indicators, never fraud verdicts."""
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date, datetime
from decimal import Decimal
import hashlib
import json
import math
import re

import pandas as pd

from . import rental_statistics as stats
from .rental_outliers import detect_outliers
from ..datasets.geography import _coordinates
from ..governance.permission_policy import opaque, utc
from ..ingestion.districts import normalize_district
from ..ingestion.exchange_rates import CBA_URL, decimal_number
from ..ingestion.validation import QualityPolicy

EXTRA = ('floor', 'total_floors', 'latitude', 'longitude')
OUTCOMES = ('no_detected_indicators', 'review_recommended', 'insufficient_evidence', 'invalid_input')
PRICE_EVIDENCE_GAPS = frozenset({
    'stale_observation', 'stale_fx_evidence', 'missing_currency_evidence',
    'missing_original_price', 'missing_usd_conversion_evidence',
})


@dataclass(frozen=True)
class RiskRules:
    version: int = 2
    minimum_peers: int = 5
    score_threshold: float = 3.5
    stale_after_days: int = 30
    maximum_fx_age_days: int = 7

    def validate(self):
        if type(self.version) is not int or self.version != 2:
            raise ValueError('Unsupported risk rules version')
        for name, minimum in (('minimum_peers', 3), ('stale_after_days', 1), ('maximum_fx_age_days', 0)):
            value = getattr(self, name)
            if type(value) is not int or value < minimum or value > 100000:
                raise ValueError('Invalid rule parameter')
        if (type(self.score_threshold) not in (int, float) or not math.isfinite(self.score_threshold)
                or self.score_threshold <= 0):
            raise ValueError('Invalid score threshold')


def _missing(value):
    return value is None or value is pd.NA or bool(pd.isna(value))


def _number(value):
    if _missing(value) or isinstance(value, (bool, complex)) or type(value).__name__ == 'bool_':
        return None
    try:
        n = float(value)
        return n if math.isfinite(n) and abs(n) <= 1e12 else None
    except (TypeError, ValueError, OverflowError):
        return None


def _currency(row, observed, rules, add):
    """Check evidence consistency without replacing or reconverting AMD amounts."""
    evidence = {k: None for k in stats.OPTIONAL}
    currency = row.get('original_currency')
    supported = isinstance(currency, str) and currency in ('AMD', 'USD')
    if _missing(currency):
        add('missing_currency_evidence', 'data_quality', 'missing', fields=['original_currency'])
    elif not supported:
        add('unsupported_currency', 'data_quality', 'invalid', supported=['AMD', 'USD'])
    if supported:
        evidence['original_currency'] = currency
    # Preserve usable partial provenance even when currency is missing or the
    # currency-specific combination is inconsistent. Unsafe text is never echoed.
    effective = None
    fx_date = row.get('fx_date')
    if not _missing(fx_date):
        try:
            if not isinstance(fx_date, str) or len(fx_date) != 10:
                raise ValueError()
            effective = date.fromisoformat(fx_date)
            evidence['fx_date'] = effective.isoformat()
        except (ValueError, TypeError):
            add('invalid_fx_date', 'data_quality', 'invalid', field='fx_date')
    source = row.get('fx_source')
    if not _missing(source):
        if isinstance(source, str) and (source == CBA_URL or re.fullmatch(r'synthetic-[A-Za-z0-9_-]{1,80}', source)):
            evidence['fx_source'] = source
        else:
            add('invalid_fx_source', 'data_quality', 'invalid', field='fx_source')
    for key in ('original_price', 'fx_rate', 'fx_unit'):
        value = row.get(key)
        if not _missing(value) and _number(value) is not None:
            evidence[key] = value
        elif not _missing(value):
            add('invalid_'+key, 'data_quality', 'invalid', field=key)
    original = _number(row.get('original_price'))
    if original is None:
        if _missing(row.get('original_price')):
            add('missing_original_price', 'data_quality', 'missing', field='original_price')
    elif original <= 0:
        add('nonpositive_original_price', 'data_quality', 'invalid', original_price=original)
    rent = _number(row['monthly_rent_amd'])
    if not supported:
        return evidence
    if currency == 'AMD':
        if any(not _missing(row.get(k)) for k in ('fx_rate', 'fx_unit', 'fx_date', 'fx_source')):
            add('unexpected_amd_fx_evidence', 'data_quality', 'invalid', currency='AMD')
        if original is not None and original > 0 and rent is not None and abs(decimal_number(row['original_price'])-decimal_number(row['monthly_rent_amd'])) > Decimal('0.01'):
            add('currency_amount_mismatch', 'data_quality', 'invalid', currency='AMD', tolerance_amd=0.01)
        return evidence
    missing = [k for k in ('fx_rate', 'fx_unit', 'fx_date', 'fx_source') if _missing(row.get(k))]
    if missing:
        add('missing_usd_conversion_evidence', 'data_quality', 'missing', fields=missing)
    rate, unit = _number(row.get('fx_rate')), _number(row.get('fx_unit'))
    for key, value in (('fx_rate', rate), ('fx_unit', unit)):
        if value is not None and not 0 < value <= 1e9:
            add('invalid_'+key, 'data_quality', 'invalid', field=key)
    if effective is not None and observed:
        age = (datetime.fromisoformat(observed).date()-effective).days
        if age < 0:
            add('future_fx_date', 'data_quality', 'invalid', fx_date=evidence['fx_date'])
        elif age > rules.maximum_fx_age_days:
            add('stale_fx_evidence', 'data_quality', 'review', age_days=age, maximum_days=rules.maximum_fx_age_days)
    if original is not None and original > 0 and rent is not None and rate is not None and unit is not None and 0 < rate <= 1e9 and 0 < unit <= 1e9:
        # Algebraic evidence check only. The supplied normalized AMD rent remains
        # unchanged and is the sole price used for statistical comparisons.
        expected = decimal_number(row['original_price'])*decimal_number(row['fx_rate'])/decimal_number(row['fx_unit'])
        if abs(expected-decimal_number(row['monthly_rent_amd'])) > Decimal('0.01'):
            add('currency_amount_mismatch', 'data_quality', 'invalid', currency='USD', tolerance_amd=0.01)
    return evidence


def evaluate_risk(frame, *, ingestion_run_id, authorization_id, evaluated_at, rules=None):
    """Synthetic-only transformation; not an authorization or real-data API."""
    rules = RiskRules() if rules is None else rules
    if type(rules) is not RiskRules:
        raise ValueError('Use versioned RiskRules')
    rules.validate()
    run, auth, at = opaque(ingestion_run_id), opaque(authorization_id), utc(evaluated_at)
    columns = set(stats.REQUIRED+stats.OPTIONAL+EXTRA)
    if (not isinstance(frame, pd.DataFrame) or frame.columns.duplicated().any()
            or set(stats.REQUIRED)-set(frame.columns) or set(frame.columns)-columns):
        raise ValueError('An allowlisted synthetic observation DataFrame is required')
    # Nested objects are never accepted as analytical/provenance values.
    if any(not pd.api.types.is_scalar(v) for row in frame.to_dict('records') for v in row.values()):
        raise ValueError('Only scalar analytical values are supported')
    excluded, candidates = Counter(), []
    for row in frame.to_dict('records'):
        if row['is_synthetic'] is not True or not isinstance(row['source'], str) or row['source'] != 'synthetic':
            excluded['non_synthetic_input'] += 1
            continue
        try:
            for k in ('observation_id', 'ingestion_run_id', 'authorization_id'):
                opaque(row[k])
            sid = row['source_id']
            if (not isinstance(sid, str) or not sid.isascii() or not sid.isdigit() or int(sid) <= 0
                    or sid != str(int(sid)) or not isinstance(row['listing_id'], str) or row['listing_id'] != 'synthetic:'+sid):
                raise ValueError()
        except (ValueError, TypeError):
            excluded['invalid_identity'] += 1
            continue
        if row['ingestion_run_id'] != run:
            excluded['outside_selected_run'] += 1
        elif row['authorization_id'] != auth:
            excluded['outside_selected_authorization'] += 1
        else:
            candidates.append(row)
    observations = Counter(r['observation_id'] for r in candidates)
    listings = Counter(r['listing_id'] for r in candidates)
    entries, references, seen = [], [], set()
    policy = QualityPolicy()
    for row in sorted(candidates, key=lambda r:(r['listing_id'], r['observation_id'])):
        key = (row['listing_id'], row['observation_id'])
        if key in seen:
            continue
        seen.add(key)
        signals = []
        def add(code, category, effect, **evidence):
            signals.append(dict(code=code, category=category, effect=effect, evidence=evidence))
        entry = dict(source='synthetic', source_id=row['source_id'], listing_id=row['listing_id'],
            observation_id=row['observation_id'], ingestion_run_id=run, authorization_id=auth,
            observed_at=None, district=None, currency_provenance=None,
            outcome=None, signals=signals, price_comparison=None)
        entries.append(entry)
        if observations[row['observation_id']] > 1 or listings[row['listing_id']] > 1:
            add('duplicate_observation_or_listing', 'data_quality', 'invalid',
                observation_occurrences=observations[row['observation_id']], listing_occurrences=listings[row['listing_id']])
            continue
        try:
            observed = utc(row['observed_at'])
            entry['observed_at'] = observed
            age_days = (datetime.fromisoformat(at)-datetime.fromisoformat(observed)).total_seconds()/86400
            if age_days < 0:
                add('future_observation', 'data_quality', 'invalid', age_days=age_days)
            elif age_days > rules.stale_after_days:
                add('stale_observation', 'data_quality', 'review', age_days=age_days, maximum_days=rules.stale_after_days)
        except ValueError:
            observed = None
            add('invalid_observation_timestamp', 'data_quality', 'invalid', field='observed_at')
        entry['district'] = normalize_district(row['district'])
        if entry['district'] is None:
            add('unknown_district', 'data_quality', 'invalid', field='district')
        core = {k:row.get(k) for k in stats.REQUIRED}
        # Get all supported area/rent issues, rather than echo invalid raw values.
        area, rent = _number(row['area_sqm']), _number(row['monthly_rent_amd'])
        for field, value, low, high in (('area_sqm', area, policy.min_area, policy.max_area),
                                       ('monthly_rent_amd', rent, policy.min_rent, policy.max_rent)):
            if value is None or value <= 0:
                add('invalid_'+field, 'data_quality', 'invalid', field=field, numeric_value=value)
            elif not low <= value <= high:
                add('outside_quality_policy_'+field, 'data_quality', 'invalid', numeric_value=value, minimum=low, maximum=high)
        if area and rent and area > 0 and rent > 0 and not policy.min_rent_sqm <= rent/area <= policy.max_rent_sqm:
            add('outside_quality_policy_rent_per_sqm', 'data_quality', 'invalid', numeric_value=rent/area,
                minimum=policy.min_rent_sqm, maximum=policy.max_rent_sqm)
        floor, total = _number(row.get('floor')), _number(row.get('total_floors'))
        if _missing(row.get('floor')) or _missing(row.get('total_floors')):
            add('missing_floor_evidence', 'data_quality', 'missing', fields=[k for k in ('floor','total_floors') if _missing(row.get(k))])
        if ((not _missing(row.get('floor')) and (floor is None or floor < 0 or floor != int(floor) or floor > policy.max_floors))
                or (not _missing(row.get('total_floors')) and (total is None or total < 1 or total != int(total) or total > policy.max_floors))
                or (floor is not None and total is not None and floor > total)):
            add('inconsistent_floor', 'data_quality', 'invalid', floor=floor, total_floors=total)
        _, geo_reason = _coordinates(row.get('latitude'), row.get('longitude'))
        if geo_reason:
            add(geo_reason, 'data_quality', 'missing' if geo_reason == 'missing_apartment_coordinates' else 'review',
                latitude=_number(row.get('latitude')), longitude=_number(row.get('longitude')))
        entry['currency_provenance'] = _currency(row, observed, rules, add)
        if not any(s['effect'] == 'invalid' or s['code'] in PRICE_EVIDENCE_GAPS for s in signals):
            references.append(core)
    price_report = detect_outliers(pd.DataFrame(references, columns=stats.REQUIRED),
        ingestion_run_id=run, authorization_id=auth, evaluated_at=at,
        minimum_peers=rules.minimum_peers, score_threshold=rules.score_threshold)
    prices = {r['observation_id']:r for r in price_report['results']}
    for entry in entries:
        signals = entry['signals']
        price = prices.get(entry['observation_id']) if not any(s['effect'] == 'invalid' for s in signals) else None
        if price:
            entry['price_comparison'] = {k:v for k,v in price.items() if k not in
                ('currency_provenance','observation_id','listing_id','source_id','ingestion_run_id','authorization_id','observed_at','district')}
            classification = price['classification']
            if classification in ('unusually_low', 'unusually_high'):
                signals.append(dict(code=classification+'_price', category='statistical_price_anomaly', effect='review',
                    evidence=dict(score=price['score'], reference_sample_size=price['reference_sample_size'],
                                  comparison_scope=price['comparison_scope'])))
            elif classification == 'insufficient_data':
                signals.append(dict(code='price_comparison_unavailable', category='evidence_gap', effect='missing',
                                    evidence=dict(reason_codes=price['reason_codes'], reference_sample_size=price['reference_sample_size'])))
        effects = {s['effect'] for s in signals}
        entry['outcome'] = ('invalid_input' if 'invalid' in effects else 'review_recommended' if 'review' in effects
                            else 'insufficient_evidence' if 'missing' in effects else 'no_detected_indicators')
        entry['signals'] = sorted(signals, key=lambda s:s['code'])
        entry['reason_codes'] = [s['code'] for s in entry['signals']]
    report = dict(mode='report-only', input_kind='synthetic_only', rules=asdict(rules),
        snapshot=dict(ingestion_run_id=run,authorization_id=auth,evaluated_at=at),
        input_count=len(frame), candidate_input_count=len(candidates), result_count=len(entries),
        excluded_reason_counts=dict(sorted(excluded.items())),
        outcome_counts={k:sum(e['outcome']==k for e in entries) for k in OUTCOMES}, results=entries,
        reference_eligible_count=price_report['reference_eligible_count'], price_reference_sha256=price_report['dataset_sha256'],
        rules_semantics=dict(aggregate_score=False, priority=['invalid_input','review_recommended','insufficient_evidence','no_detected_indicators'],
            currency_tolerance_amd=0.01, quality_policy_version=1, reference_coordinates_status='unverified',
            fraud_related_evidence_assessed=False),
        limitations=['synthetic_only','not_a_fraud_probability_or_verdict','not_a_fair_market_valuation',
            'no_detected_indicators_does_not_prove_safety_or_authenticity','physical_property_identity_unknown',
            'no_citywide_fallback','geographic_envelope_is_not_district_boundary_verification'],
        currency_conversion_performed=False, real_data_authorized=False, database_accessed=False,
        network_accessed=False, files_written=False)
    canonical = json.dumps(report,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    report['report_sha256'] = hashlib.sha256(canonical.encode()).hexdigest()
    return report
