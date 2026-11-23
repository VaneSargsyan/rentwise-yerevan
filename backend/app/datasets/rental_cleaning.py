"""Deterministic Pandas cleaning of an allowlisted analytical projection."""
from collections import Counter
import hashlib
import math

import pandas as pd

from ..db.observation_repository import FIELDS, NUMBERS, checklist, canonical
from ..governance.permission_policy import opaque, digest, utc
from ..ingestion.districts import normalize_district
from ..ingestion.exchange_rates import decimal_number

VERSION = 1
IDENTITY = ('authorization_id', 'ingestion_run_id', 'observation_id', 'verification_id',
            'listing_id', 'observed_at', 'material_sha256')
COLUMNS = IDENTITY + FIELDS + ('condition', 'source_url', 'monthly_rent_per_sqm_amd')
INPUT_COLUMNS = COLUMNS[:-1]
INTEGER_FIELDS = ('rooms', 'floor', 'total_floors')
NUMERIC = NUMBERS + ('original_price', 'fx_rate', 'fx_unit')
REQUIRED = NUMBERS + ('original_price',)


def clean_records(records, *, district_only=False):
    """Not an authorization API. Extraction must gate records before calling this.

    Missing optional text remains null: snapshot v1 has no safe historical text.
    Unknown fields are refused, never copied to output or diagnostics.
    """
    exclusions = Counter()
    safe = []
    for record in records:
        if not isinstance(record, dict) or set(record) - set(INPUT_COLUMNS):
            exclusions['privacy_unknown_fields'] += 1
            continue
        if any(record.get(k) is not None for k in ('condition', 'source_url')):
            exclusions['unsafe_optional_metadata'] += 1
            continue
        try:
            for key in ('authorization_id', 'ingestion_run_id', 'observation_id', 'verification_id'):
                opaque(record.get(key))
            digest(record.get('material_sha256'))
            observed = utc(record.get('observed_at'))
            sid = record.get('source_id')
            if (record.get('source') != 'wse' or not isinstance(sid, str) or not sid.isascii()
                    or not sid.isdigit() or int(sid) <= 0 or record.get('listing_id') != 'wse:' + sid):
                raise ValueError('Identity')
        except (ValueError, TypeError):
            exclusions['invalid_identity_or_timestamp'] += 1
            continue
        safe.append(dict(record, observed_at=observed))
    frame = pd.DataFrame(safe, columns=INPUT_COLUMNS)
    # Controlled vocabulary only; no arbitrary source text passes through.
    frame['district'] = frame['district'].map(normalize_district)
    evidence_text = frame.loc[:, ['original_price', 'fx_rate', 'fx_unit']].copy()
    invalid = frame['district'].isna()
    for field in NUMERIC:
        original = frame[field]
        boolean = original.map(lambda value: isinstance(value, bool))
        converted = pd.to_numeric(original, errors='coerce')
        finite = converted.map(lambda value: pd.notna(value) and math.isfinite(float(value)))
        invalid |= boolean | (original.notna() & ~finite)
        if field in REQUIRED and not (district_only and field in ('latitude', 'longitude')):
            invalid |= ~finite
        # Safe bounded values allow nullable integer casts without overflow.
        invalid |= converted.abs().gt(1e12).fillna(False)
        if field in INTEGER_FIELDS:
            invalid |= converted.mod(1).ne(0).fillna(True)
        frame[field] = converted
    exclusions['invalid_numeric_or_district'] += int(invalid.sum())
    frame = frame.loc[~invalid].copy()
    # Reuse Phase 1/Step 3 currency and quality validation after Pandas coercion.
    quality = []
    for row in frame.assign(_index=frame.index).to_dict('records'):
        try:
            snapshot = {k: (None if pd.isna(row[k]) else row[k]) for k in FIELDS}
            for field in evidence_text.columns:
                value = evidence_text.at[row['_index'], field]
                snapshot[field] = None if pd.isna(value) else value
            checks = checklist(canonical(snapshot), row['observed_at'], district_only=district_only)
            quality.append(all(checks.values()))
        except (ValueError, TypeError, KeyError):
            quality.append(False)
    quality = pd.Series(quality, index=frame.index, dtype=bool)
    exclusions['invalid_quality_or_currency_provenance'] += int((~quality).sum())
    frame = frame.loc[quality].copy()
    # Reject every occurrence of a duplicate identity rather than choosing a winner.
    duplicate = (frame.duplicated('observation_id', keep=False)
                 | frame.duplicated(['ingestion_run_id', 'listing_id'], keep=False))
    exclusions['duplicate_identity'] += int(duplicate.sum())
    frame = frame.loc[~duplicate].copy()
    for field in NUMBERS:
        frame[field] = frame[field].astype('Int64' if field in INTEGER_FIELDS else 'Float64')
    for field in evidence_text.columns:
        frame[field] = evidence_text.loc[frame.index, field].map(
            lambda value: None if pd.isna(value) else format(decimal_number(value).normalize(), 'f')).astype('string')
    frame['monthly_rent_per_sqm_amd'] = (frame['monthly_rent_amd'] / frame['area_sqm']).astype('Float64')
    for field in set(COLUMNS) - set(NUMERIC) - {'monthly_rent_per_sqm_amd'}:
        frame[field] = frame[field].astype('string')
    frame = frame.loc[:, COLUMNS].sort_values(['source_id', 'observation_id'], kind='stable').reset_index(drop=True)
    return frame, dict(sorted((k, v) for k, v in exclusions.items() if v))


def dataset_digest(frame):
    """Hash a fixed in-memory serialization; this writes no CSV file."""
    content = frame.to_csv(index=False, lineterminator='\n', na_rep='', float_format='%.12g')
    return hashlib.sha256(content.encode('utf-8')).hexdigest()
