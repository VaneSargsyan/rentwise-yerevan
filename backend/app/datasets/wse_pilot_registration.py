"""Read-only receipt inspection and explicit private district-cohort registration."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from zoneinfo import ZoneInfo

from .wse_staging import _read_run, _validate_match
from ..db.approval_migrations import migrate_governance
from ..db.database import initialize_database
from ..db.migrations import migrate
from ..db.observation_repository import (
    EVIDENCE, NUMBERS, SNAPSHOT_VERSION, _insert, canonical, checklist, encoded, material_hash,
)
from ..db.permission_repository import _exact, permission_connection
from ..db.wse_pilot_scope import DISTRICT_CHECKLIST_VERSION, PILOT_DATE, PILOT_RUN, PROFILE
from ..governance.permission_policy import digest, opaque, utc
from ..ingestion.districts import normalize_district
from ..ingestion.wse_catalog import authorize_catalog


def _private_path(path):
    path = Path(path)
    repo = Path(__file__).resolve().parents[3]
    if not path.is_absolute() or path.resolve() != path or path.is_relative_to(repo):
        raise ValueError('Private absolute path required')
    return path


def _read_evidence(path):
    path = _private_path(path)
    if not path.is_file() or path.stat().st_size > 1_000_000:
        raise ValueError('Private evidence file unavailable')
    return path.read_bytes()


def _prepare(stage, metadata, evidence, operator, now):
    decisions = authorize_catalog(PILOT_RUN)
    if any(decisions[k].decision != 'allow' for k in ('local_analytical_storage', 'cleaning_transformation')):
        raise PermissionError('Current pilot storage and cleaning authority required')
    rows, quarantine, receipt = _read_run(stage, PILOT_RUN, 'real_data')
    if metadata is None:
        return dict(status='receipt_verified', receipt_sha256=receipt, staged_count=len(rows),
                    direct_amd_count=sum(row['asking_currency'] == 'AMD' for row in rows),
                    quarantined_count=len(quarantine)), []
    _exact(metadata, ('receipt_sha256', 'evidence_sha256', 'confirmed_amd_source_ids'))
    if (digest(metadata['receipt_sha256']) != receipt
            or digest(metadata['evidence_sha256']) != hashlib.sha256(_read_evidence(evidence)).hexdigest()):
        raise ValueError('Denomination evidence or receipt mismatch')
    selected = metadata['confirmed_amd_source_ids']
    if (not isinstance(selected, list) or not 1 <= len(selected) <= 30
            or any(not isinstance(sid, str) or not sid.isascii() or not sid.isdecimal() for sid in selected)
            or len(set(selected)) != len(selected)):
        raise ValueError('Distinct source IDs required')
    timestamps = [utc(row['observed_at']) for row in rows]
    observed_rows = []
    for sid in selected:
        matches = [row for row in rows if row['source_id'] == sid]
        if len(matches) != 1 or sid in quarantine:
            raise ValueError('Unknown, duplicate, or quarantined stage identity')
        row = matches[0]
        at = utc(row['observed_at'])
        if (at > now or datetime.fromisoformat(at).astimezone(ZoneInfo('Asia/Yerevan')).date().isoformat() != PILOT_DATE
                or row['asking_currency'] != 'AMD' or row['original_currency'] not in (None, 'AMD')):
            raise ValueError('Expected a dated direct AMD quote')
        snapshot = canonical(dict(source='wse', source_id=sid, district=normalize_district(row['district']),
            area_sqm=row['area_sqm'], rooms=row['rooms'], floor=row['floor'], total_floors=row['total_floors'],
            latitude=None, longitude=None, monthly_rent_amd=row['asking_amount'],
            original_price=row['asking_amount'], original_currency='AMD', fx_rate=None, fx_unit=None,
            fx_date=None, fx_source=None))
        _validate_match(row, dict(snapshot, observed_at=at, rooms=int(snapshot['rooms']),
                                  floor=int(snapshot['floor']), total_floors=int(snapshot['total_floors'])))
        checks = checklist(snapshot, at, district_only=True)
        if not all(checks.values()):
            raise ValueError('District observation fails technical quality checks')
        observed_rows.append((snapshot, at, dict(checks, current_material_matches=True, observation_identity=True)))
    return dict(status='ready', receipt_sha256=receipt, accepted=len(observed_rows),
                denomination_evidence_sha256=metadata['evidence_sha256'], operator=opaque(operator),
                observed_from=min(timestamps), observed_through=max(timestamps)), observed_rows


def register_pilot(stage, governance, *, metadata=None, evidence=None, operator=None, commit=False):
    """Preview by default. Commit writes only a newly allocated governance database."""
    now = utc(datetime.now(timezone.utc).isoformat())
    report, rows = _prepare(_private_path(stage), metadata, evidence, operator, now)
    if not commit:
        return report
    if not rows:
        raise ValueError('Explicit operator denomination evidence required')
    path = _private_path(governance)
    if path.parent.stat().st_mode & 0o077:
        raise ValueError('Governance parent directory must be private')
    path.touch(mode=0o600, exist_ok=False)
    initialize_database(path)
    with sqlite3.connect(path) as connection:
        migrate(connection, now)
    migrate_governance(path)
    summary = dict(accepted=len(rows), quality_policy_version=1, verification_profile=PROFILE,
                   receipt_sha256=report['receipt_sha256'],
                   denomination_evidence_sha256=report['denomination_evidence_sha256'])
    with permission_connection(path, write=True) as connection:
        _insert(connection, 'ingestion_runs', dict(
            id=PILOT_RUN, source='wse', started_at=report['observed_from'],
            completed_at=report['observed_through'], observed_at=report['observed_from'],
            origin='live', fingerprint=report['receipt_sha256'], status='completed',
            summary_json=json.dumps(summary, sort_keys=True),
        ))
        for snapshot, at, checks in rows:
            sid = snapshot['source_id']
            listing_id = 'wse:' + sid
            _insert(connection, 'listings', dict(id=listing_id, source='wse', district=snapshot['district'],
                **{key: snapshot[key] for key in NUMBERS}, collected_at=at, first_seen=at, last_seen=at))
            _insert(connection, 'listing_provenance', dict(listing_id=listing_id, run_id=PILOT_RUN,
                source_id=sid, **{key: snapshot[key] for key in EVIDENCE}))
            observation_id = 'wse-pilot-o-' + sid
            sha = material_hash(snapshot)
            _insert(connection, 'listing_observations', dict(
                id=observation_id, listing_id=listing_id, ingestion_run_id=PILOT_RUN, source_id=sid,
                observed_at=at, snapshot_json=encoded(snapshot), material_sha256=sha,
                snapshot_schema_version=SNAPSHOT_VERSION, capture_method='ingestion_snapshot',
            ))
            _insert(connection, 'observation_verifications', dict(
                id='wse-pilot-v-' + sid, observation_id=observation_id, material_sha256=sha,
                checklist_version=DISTRICT_CHECKLIST_VERSION, outcome='passed',
                checks_json=json.dumps(checks, sort_keys=True), decided_at=now,
                decided_by=report['operator'], decision_method='automated',
            ))
    return dict(report, status='registered', run_id=PILOT_RUN)
