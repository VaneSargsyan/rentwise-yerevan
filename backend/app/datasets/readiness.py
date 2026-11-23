"""Deterministic aggregate-only Phase 2 readiness, never a valuation approval."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import platform

import pandas as pd

from .geography import geographic_dataset, REFERENCE_PATH, GEO_COLUMNS, DISTANCES, _coordinates
from .reference_audit import audit_references, AUDIT_PATH
from .rental_cleaning import COLUMNS, NUMERIC, INTEGER_FIELDS, dataset_digest
from ..ingestion.districts import DISTRICTS
from ..ingestion.validation import QualityPolicy
from ..db.feature_authorization_repository import PURPOSES

VERSION = 1
GEO_REASONS = {'missing_apartment_coordinates', 'invalid_apartment_coordinates',
    'apartment_outside_yerevan_envelope', 'metro_reference_unavailable',
    'city_center_reference_unavailable', 'university_reference_unavailable'}


def _quality(frame):
    """Internal aggregate transform; this helper grants no data access."""
    if tuple(frame.columns) != COLUMNS + GEO_COLUMNS:
        raise ValueError('Expected exact enriched dataset schema')
    n = len(frame)
    p = QualityPolicy()
    bounds = dict(area_sqm=(p.min_area,p.max_area), rooms=(1,p.max_rooms),
        floor=(0,p.max_floors), total_floors=(1,p.max_floors),
        latitude=(p.min_lat,p.max_lat), longitude=(p.min_lon,p.max_lon),
        monthly_rent_amd=(p.min_rent,p.max_rent), monthly_rent_per_sqm_amd=(p.min_rent_sqm,p.max_rent_sqm),
        original_price=(0,1e12), fx_rate=(0,1e9), fx_unit=(0,1e9))
    numeric, invalid_required = {}, 0
    for field in sorted(NUMERIC + ('monthly_rent_per_sqm_amd',)):
        original = frame[field]
        values = pd.to_numeric(original, errors='coerce')
        missing = original.isna()
        valid = values.map(lambda x: pd.notna(x) and math.isfinite(float(x)))
        valid &= ~original.map(lambda x:type(x).__name__ in ('bool','bool_')).astype(bool)
        lo, hi = bounds[field]
        valid &= values.ge(lo).fillna(False) & values.le(hi).fillna(False)
        if field in ('original_price','fx_rate','fx_unit'):
            valid &= values.gt(0).fillna(False)
        if field in INTEGER_FIELDS:
            valid &= values.mod(1).eq(0).fillna(False)
        if field == 'floor':
            valid &= values.le(pd.to_numeric(frame['total_floors'], errors='coerce')).fillna(False)
        required = (frame['original_currency'].eq('USD').fillna(False) if field in ('fx_rate','fx_unit')
                    else pd.Series(True,index=frame.index))
        invalid = ~missing & ~valid
        missing_required = missing & required
        invalid_required += int(invalid.sum() + missing_required.sum())
        numeric[field] = dict(valid=int((valid & ~missing).sum()), invalid=int(invalid.sum()),
                             missing=int(missing.sum()), missing_required=int(missing_required.sum()))
    district_counts = {district:int(frame['district'].eq(district).sum()) for district in sorted(DISTRICTS.values())}
    unknown = int((~frame['district'].isin(DISTRICTS.values())).sum())
    coord_reasons = Counter()
    for lat, lon in zip(frame['latitude'],frame['longitude']):
        _, reason = _coordinates(lat,lon)
        if reason:
            coord_reasons[reason] += 1
    geographic, geo_reasons = {}, Counter()
    for value in frame['geographic_reason_codes']:
        try:
            codes=json.loads(value)
            if not isinstance(codes,list) or any(not isinstance(code,str) or code not in GEO_REASONS for code in codes):
                raise ValueError('Invalid codes')
            geo_reasons.update(set(codes))
        except (ValueError,TypeError):
            geo_reasons['invalid_geographic_reason_codes'] += 1
    for distance, prefix in zip(DISTANCES, ('nearest_metro','city_center','nearest_university')):
        values=pd.to_numeric(frame[distance],errors='coerce')
        valid=values.map(lambda x:pd.notna(x) and math.isfinite(float(x)) and 0 <= float(x) <= math.pi*6371)
        complete=valid & frame[prefix+'_id'].notna() & frame[prefix+'_name'].notna()
        geographic[distance] = dict(complete=int(complete.sum()), incomplete=n-int(complete.sum()),
            missing_distance=int(frame[distance].isna().sum()),
            invalid_distance=int((frame[distance].notna() & ~valid).sum()))
    duplicate = frame.duplicated('observation_id',keep=False) | frame.duplicated(['ingestion_run_id','listing_id'],keep=False)
    return dict(authorized_record_count=n, metric_scope='eligible_authorized_cleaned_records_only', numeric_fields=numeric,
        numeric_problem_count=invalid_required, district_counts=district_counts,
        districts_represented=sum(v>0 for v in district_counts.values()), unknown_district_count=unknown,
        apartment_coordinates=dict(valid=n-sum(coord_reasons.values()), missing=coord_reasons['missing_apartment_coordinates'],
            invalid=sum(v for k,v in coord_reasons.items() if k!='missing_apartment_coordinates'), reason_counts=dict(sorted(coord_reasons.items()))),
        geographic_feature_coverage=geographic, geographic_reason_counts=dict(sorted(geo_reasons.items())),
        duplicate_record_count=int(duplicate.sum()))


def readiness_report(db_path, *, ingestion_run_id, authorization_id, purpose, evaluated_at,
                     noncommercial=False, excludes_personal_data=False, attribution=False,
                     reference_path=REFERENCE_PATH, audit_path=AUDIT_PATH):
    """Gated read-only report. No dataset rows, contacts, paths, network or writes."""
    if purpose not in PURPOSES:
        raise ValueError('Unsupported educational purpose')
    # The gate and all listing reads are the existing single SQLite snapshot.
    # Fingerprints connect separately read local reference/audit files to enrichment.
    audit_before=hashlib.sha256(Path(audit_path).read_bytes()).hexdigest()
    frame, pipeline=geographic_dataset(db_path, reference_path=reference_path,
        ingestion_run_id=ingestion_run_id, authorization_id=authorization_id,purpose=purpose,
        evaluated_at=evaluated_at, noncommercial=noncommercial,
        excludes_personal_data=excludes_personal_data,attribution=attribution)
    audit=audit_references(reference_path,audit_path)
    audit_after=hashlib.sha256(Path(audit_path).read_bytes()).hexdigest()
    quality=_quality(frame)
    bound=audit['reference_sha256']==pipeline['reference']['reference_sha256']
    dataset_bound=dataset_digest(frame)==pipeline['dataset_sha256'] and len(frame)==pipeline['row_count']
    reference_ok=audit['integrity']=='passed' and bound and audit_before==audit_after
    structural_ok=reference_ok and dataset_bound
    blocked=[]
    if pipeline['outcome']!='ready':
        blocked.extend(pipeline['reason_codes'])
        blocked.append('authorization_or_eligibility_denied')
    if not reference_ok:
        blocked.append('reference_integrity_failed')
    if not len(frame):
        blocked.append('empty_authorized_dataset')
    if quality['numeric_problem_count']:
        blocked.append('invalid_or_missing_required_numeric_fields')
    if quality['unknown_district_count']:
        blocked.append('unknown_districts')
    if quality['apartment_coordinates']['missing'] or quality['apartment_coordinates']['invalid']:
        blocked.append('missing_or_invalid_apartment_coordinates')
    if any(v['incomplete'] for v in quality['geographic_feature_coverage'].values()):
        blocked.append('incomplete_geographic_features')
    if quality['geographic_reason_counts']:
        blocked.append('geographic_quality_flags')
    if quality['duplicate_record_count']:
        blocked.append('duplicate_records')
    if not dataset_bound:
        blocked.append('dataset_report_mismatch')
    active=[r for r in audit['records'] if r['active']]
    statuses={r['id']:r['coordinate_status'] for r in active}
    accuracy_verified=structural_ok and bool(active) and audit['coordinate_verification_complete']
    limitations=['preliminary_research_only','not_production_valuation', 'sample_representativeness_not_established',
                 'straight_line_distances_not_travel_times', 'original_reference_acquisition_dates_may_be_unknown']
    if not accuracy_verified:
        limitations.append('geographic_reference_coordinates_not_independently_verified')
    if quality['districts_represented']<12:
        limitations.append('incomplete_district_coverage')
    return dict(mode='report-only',report_version=VERSION,
        request={k:pipeline[k] for k in ('ingestion_run_id','authorization_id','purpose','evaluated_at')},
        reproducibility=dict(cleaning_version=pipeline['cleaning_version'],geographic_version=pipeline['geographic_version'],
            authorization_policy_version=pipeline['authorization_policy_version'],reference_audit_version=audit['audit_schema_version'],
            dataset_sha256=pipeline['dataset_sha256'],cleaned_dataset_sha256=pipeline['cleaned_dataset_sha256'],
            reference_sha256=audit['reference_sha256'],audit_manifest_sha256=audit_after,
            python_version=platform.python_version(),pandas_version=pd.__version__),
        structural_integrity=dict(status='passed' if structural_ok else 'failed',reference_audit=audit['integrity'],
            reference_fingerprint_matches_enrichment=bound,audit_manifest_unchanged=audit_before==audit_after,
            dataset_fingerprint_and_count_match=dataset_bound,dataset_schema='passed',
            audit_error_counts=audit['errors'],audit_warning_counts=audit['warnings']),
        technical_readiness=dict(status='blocked' if blocked else 'ready_for_preliminary_research_with_limitations',
            reason_codes=sorted(set(blocked))),
        external_coordinate_accuracy=dict(status='independently_verified' if accuracy_verified else 'unverified',
            active_reference_count=len(active),coordinate_status_counts=dict(sorted(audit['active_coordinate_status_counts'].items())),
            identity_confirmation_counts=dict(sorted(audit['active_identity_status_counts'].items())),
            coordinate_status_by_id=dict(sorted(statuses.items())),verification_complete=accuracy_verified,
            reference_audited_on=audit['audited_on'],reference_sha256=audit['reference_sha256']),
        data_quality=quality,
        exclusions=dict(reason_counts=pipeline['excluded_reason_counts'],reason_counts_may_overlap=True,
            upstream_invalid_field_values_not_inspected=True),
        limitations=sorted(limitations),production_valuation_ready=False,
        database_modified=False,csv_exported=False,network_accessed=False)
