"""Join staged WSE evidence to independently approved canonical observations."""
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import sqlite3
from zoneinfo import ZoneInfo

import pandas as pd

from .extraction import extract_dataset
from ..db.wse_pilot_scope import PILOT_RUN, PILOT_DATE
from .review_lifecycle import price_review_evidence
from ..analytics import rental_ml, rental_outliers, rental_statistics
from ..governance.permission_policy import opaque, utc
from ..governance.readiness import fingerprint
from ..ingestion.districts import normalize_district
from ..ingestion.exchange_rates import decimal_number
from ..ingestion.wse_catalog import Listing, authorize_catalog, detail_id
from ..ingestion.wse_catalog_storage import _DDL, _MARKERS, _json, plan_grouped_holdout, staging_path

_REPORT_FIELDS = ('catalog_pages', 'requests', 'discovered', 'duplicate_links', 'unprocessed', 'stop_reason', 'coverage')
_PRICE_EVIDENCE = {'primary_monthly_detail_title', 'primary_monthly_title_with_matching_structured_offer'}


def _read_run(destination, run_id, mode):
    path = staging_path(destination)
    if not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError('invalid_staging_database')
    connection = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=5)
    try:
        connection.execute('PRAGMA query_only=ON')
        connection.execute('BEGIN')
        marker = connection.execute('PRAGMA application_id').fetchone()[0]
        schema = tuple(row[0] for row in connection.execute(
            "SELECT sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY rowid"))
        if marker != _MARKERS[mode] or schema != _DDL:
            raise ValueError('unrecognized_staging_database')
        run = connection.execute('SELECT sha,report FROM pilot_runs WHERE id=?', (run_id,)).fetchone()
        if run is None:
            raise ValueError('staging_run_missing')
        report = json.loads(run[1])
        if report['mode'] != mode or report['status'] != 'stored':
            raise ValueError('staging_run_mode_mismatch')
        rows = connection.execute(
            'SELECT source_id, observed_at, payload FROM pilot_observations WHERE run_id=? ORDER BY rowid', (run_id,)
        ).fetchall()
        quarantine = [dict(source_id=sid, reason=reason) for sid, reason in connection.execute(
            'SELECT source_id, reason FROM pilot_quarantine WHERE run_id=? ORDER BY rowid', (run_id,))]
        payloads = [json.loads(row[2]) for row in rows]
        reconstructed = dict(input_kind=mode, listings=payloads, quarantine=quarantine,
                             **{key: report[key] for key in _REPORT_FIELDS})
        if hashlib.sha256(_json(reconstructed).encode()).hexdigest() != run[0]:
            raise ValueError('staging_run_digest_mismatch')
        if any((sid, at) != (value.get('source_id'), value.get('observed_at'))
               for (sid, at, _), value in zip(rows, payloads)):
            raise ValueError('staging_observation_identity_mismatch')
        return payloads, {item['source_id'] for item in quarantine}, run[0]
    finally:
        connection.close()


def _validate_match(staged, approved):
    row = Listing(**staged)
    if (not isinstance(row.source_url, str) or not row.source_url.startswith('https://wse.am/snyat/')
            or detail_id(row.source_url) != row.source_id
            or row.listing_status != 'listed_in_catalog' or row.location_precision != 'district'
            or row.price_evidence not in _PRICE_EVIDENCE or row.condition is not None):
        raise ValueError('invalid_staging_scope')
    if row.rooms is None or row.floor is None or row.total_floors is None:
        raise ValueError('incomplete_staging_features')
    if any(type(value) is not int for value in (row.rooms, row.floor, row.total_floors)):
        raise ValueError('invalid_staging_features')
    if (utc(row.observed_at) != approved['observed_at'] or normalize_district(row.district) != approved['district']
            or decimal_number(row.area_sqm) != decimal_number(approved['area_sqm'])
            or (row.rooms, row.floor, row.total_floors) != (approved['rooms'], approved['floor'], approved['total_floors'])):
        raise ValueError('staging_material_mismatch')
    # The canonical approval supplies original-currency and FX evidence. The
    # staged title must corroborate the same quote; never infer a conversion.
    if (row.asking_currency != approved['original_currency']
            or row.original_currency not in (None, approved['original_currency'])
            or decimal_number(row.asking_amount) != decimal_number(approved['original_price'])):
        raise ValueError('staging_currency_mismatch')
    return row


@dataclass(frozen=True)
class _Eligible:
    records: list
    listings: list
    authority: dict
    excluded: dict
    staging_sha256: str


def _eligible(stage_db, governance_db, run_id, authorization_id, evaluated_at, purpose, mode, *, presentation_id=None):
    if mode not in _MARKERS:
        raise ValueError('unsupported_staging_mode')
    if mode == 'real_data' and evaluated_at is not None:
        raise ValueError('real_evaluation_requires_server_clock')
    run_id, authorization_id = opaque(run_id), opaque(authorization_id)
    if mode == 'real_data':
        decisions = authorize_catalog(run_id)
        if any(decisions[purpose].decision != 'allow'
               for purpose in ('local_analytical_storage', 'cleaning_transformation')):
            raise PermissionError('wse_dataset_not_eligible')
    at = utc(evaluated_at if evaluated_at is not None else datetime.now(timezone.utc).isoformat())
    # Existing authority verifies current permission, material, and membership
    # before opening the collector staging database.
    frame, report = extract_dataset(
        governance_db, ingestion_run_id=run_id, authorization_id=authorization_id,
        purpose=purpose, evaluated_at=at, noncommercial=True, excludes_personal_data=True,
        attribution=True, required_origin='live' if mode == 'real_data' else 'fixture',
        district_pilot_only=presentation_id is not None,
    )
    if report['outcome'] != 'ready':
        raise PermissionError('wse_dataset_not_eligible')
    if presentation_id is not None:
        presentation, decision = extract_dataset(
            governance_db, ingestion_run_id=run_id, authorization_id=opaque(presentation_id),
            purpose='educational_presentation', evaluated_at=at, noncommercial=True,
            excludes_personal_data=True, attribution=True, required_origin='live', district_pilot_only=True,
        )
        identity = ['observation_id', 'verification_id', 'material_sha256']
        if (decision['outcome'] != 'ready'
                or set(frame[identity].itertuples(index=False, name=None))
                != set(presentation[identity].itertuples(index=False, name=None))):
            raise PermissionError('wse_presentation_not_eligible')
    by_id = {row['source_id']: {key: None if pd.isna(value) else value for key, value in row.items()}
             for row in frame.to_dict('records')}
    payloads, quarantine, stage_sha = _read_run(stage_db, run_id, mode)
    if presentation_id is not None and not (
        report.get('pilot_receipt_sha256') == decision.get('pilot_receipt_sha256') == stage_sha
    ):
        raise PermissionError('wse_pilot_receipt_mismatch')
    counts = Counter(row['source_id'] for row in payloads)
    excluded = Counter({'quarantined': len(quarantine)})
    records, listings = [], []
    for payload in payloads:
        sid = payload['source_id']
        if sid in quarantine:
            continue
        if counts[sid] > 1:
            excluded['duplicate_staging_identity'] += 1
            continue
        approved = by_id.get(sid)
        if approved is None:
            excluded['not_in_approved_cohort'] += 1
            continue
        try:
            row = _validate_match(payload, approved)
        except (ValueError, TypeError):
            excluded['invalid_or_incomplete_staging_observation'] += 1
            continue
        records.append(dict(approved, source_url=row.source_url, is_synthetic=False, input_kind=mode,
                            staging_sha256=stage_sha, asking_price_evidence=row.price_evidence))
        listings.append(row)
    if not records:
        raise PermissionError('no_eligible_wse_staging_observations')
    return _Eligible(records, listings, report, dict(sorted((k, v) for k, v in excluded.items() if v)), stage_sha)


def analyze_wse_staging(stage_db, governance_db, *, run_id, authorization_id, evaluated_at, mode):
    """Read-only WSE statistics and a separate pending queue of price anomalies."""
    cohort = _eligible(stage_db, governance_db, run_id, authorization_id, evaluated_at, 'statistical_analysis', mode)
    columns = rental_statistics.REQUIRED + rental_statistics.OPTIONAL
    frame = pd.DataFrame(cohort.records, columns=columns)
    at = cohort.authority['evaluated_at']
    statistics = rental_statistics._summarize(frame, run_id, authorization_id, at, 3, source='wse')
    outliers = rental_outliers._detect(frame, run_id, authorization_id, at, 5, 3.5, source='wse')
    label = 'wse_real_authorized' if mode == 'real_data' else 'wse_fixture_only'
    for report in (statistics, outliers):
        report.update(input_kind=label, real_data_authorized=mode == 'real_data', database_accessed=True)
        report['limitations'] = [value for value in report['limitations']
                                 if value not in ('synthetic_only', 'synthetic_data_only')]
    if statistics['outcome'] != 'empty':
        statistics['outcome'] = 'ready_for_wse_descriptive_analysis'
    records = {row['observation_id']: row for row in cohort.records}
    queue = []
    for result in outliers['results']:
        evidence = price_review_evidence(result, minimum_peers=5, score_threshold=3.5)
        if evidence is None:
            continue
        row = records[result['observation_id']]
        queue.append(dict(id='wse-review-'+fingerprint(dict(mode=mode, observation=row['observation_id'],
                         material=row['material_sha256'], reference=outliers['dataset_sha256'])),
                         status='pending', category='price_anomaly', listing_id=row['listing_id'],
                         observation_id=row['observation_id'], source_url=row['source_url'],
                         observed_at=row['observed_at'], ingestion_run_id=run_id, authorization_id=authorization_id,
                         material_sha256=row['material_sha256'], evidence=evidence.model_dump(mode='json'),
                         staging_sha256=cohort.staging_sha256, reason_codes=result['reason_codes']))
    return dict(input_kind=label, statistics=statistics, review_queue=queue, exclusions=cohort.excluded,
                staging_sha256=cohort.staging_sha256, eligible_observations=cohort.records)


def prepare_wse_training(stage_db, governance_db, *, run_id, authorization_id, evaluated_at, mode,
                         verified_groups, cutoff):
    """Build a split plan after a separate ML authorization; does not fit any model."""
    cohort = _eligible(stage_db, governance_db, run_id, authorization_id, evaluated_at, 'ml_training', mode)
    if mode == 'real_data':
        raise PermissionError('trusted_wse_property_group_binding_unavailable')
    plan = plan_grouped_holdout(cohort.listings, verified_groups, cutoff)
    partitions = {}
    for name in ('train', 'holdout'):
        member = set(plan[name])
        partitions[name] = [dict(source_id=row['source_id'], observed_at=row['observed_at'],
                                 features=rental_ml.validate_features({key: row[key] for key in rental_ml.FEATURES}),
                                 monthly_rent_amd=row['monthly_rent_amd'])
                            for row in cohort.records if (row['source_id'], row['observed_at']) in member]
    return dict(input_kind='wse_real_authorized' if mode == 'real_data' else 'wse_fixture_only',
                authorization_id=authorization_id, ingestion_run_id=run_id, plan=plan, partitions=partitions,
                staging_sha256=cohort.staging_sha256, model_trained=False)


MINIMUM_INDEX_COUNT = 3


def wse_pilot_statistics(stage_db, governance_db, *, analysis_id, presentation_id):
    """Publish only privacy-minimized aggregates from a doubly authorized pilot."""
    cohort = _eligible(stage_db, governance_db, PILOT_RUN, analysis_id, None,
                       'statistical_analysis', 'real_data', presentation_id=opaque(presentation_id))
    amd = []
    excluded_usd = 0
    for record, listing in zip(cohort.records, cohort.listings):
        observed = datetime.fromisoformat(utc(listing.observed_at))
        if observed.astimezone(ZoneInfo('Asia/Yerevan')).date().isoformat() != PILOT_DATE:
            raise ValueError('unexpected_pilot_observation_date')
        if listing.asking_currency == 'USD':
            excluded_usd += 1
            continue
        if (listing.asking_currency != 'AMD'
                or decimal_number(listing.asking_amount) != decimal_number(record['monthly_rent_amd'])):
            continue
        amd.append({key: record.get(key) for key in rental_statistics.REQUIRED + rental_statistics.OPTIONAL})
    frame = pd.DataFrame(amd, columns=rental_statistics.REQUIRED + rental_statistics.OPTIONAL)
    selected, _ = rental_statistics._select(
        frame, PILOT_RUN, analysis_id, cohort.authority['evaluated_at'], source='wse',
    )
    if len(selected) < MINIMUM_INDEX_COUNT:
        raise PermissionError('wse_pilot_sample_unavailable')
    projection = selected[['district', 'monthly_rent_amd', 'monthly_rent_per_sqm_amd']].copy()
    _, districts = rental_statistics._district_metrics(projection, MINIMUM_INDEX_COUNT)

    def metrics(values, count):
        # A district median or mean based on a single listing reveals its exact rent.
        return {key: values[key] if count >= MINIMUM_INDEX_COUNT or key == 'sample_stddev' else None
                for key in ('mean', 'median', 'sample_stddev')}

    return dict(status='available', source='WSE.AM', sample_date=PILOT_DATE, currency='AMD',
                included_count=len(projection), excluded_usd=excluded_usd,
                minimum_index_count=MINIMUM_INDEX_COUNT, districts=[
                    dict(district=row['district'], count=row['count'],
                         monthly_rent_amd=metrics(row['monthly_rent_amd'], row['count']),
                         monthly_rent_per_sqm_amd=metrics(row['monthly_rent_per_sqm_amd'], row['count']),
                         index=row['relative_rent_per_sqm_index'])
                    for row in districts
                ])
