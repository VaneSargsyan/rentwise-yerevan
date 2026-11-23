"""Dedicated WSE staging receipts. No synthetic or application database access."""
from collections import Counter, defaultdict
from dataclasses import asdict
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from statistics import median

from .wse_catalog import CATALOG_URL, PUBLISHER_INDEX_URL, Listing, authorize_catalog, detail_id
from ..governance.permission_policy import opaque, utc

_MARKERS = {'real_data': 0x57534548, 'fixture_only': 0x57534658}
STAGE_NAME = re.compile(r'rentwise-wse-stage-[a-z0-9-]+\.sqlite3')
_DDL = (
    'CREATE TABLE pilot_runs (id TEXT PRIMARY KEY, sha TEXT NOT NULL, report TEXT NOT NULL)',
    'CREATE TABLE pilot_observations (run_id TEXT NOT NULL REFERENCES pilot_runs(id), '
    'source_id TEXT NOT NULL, observed_at TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(run_id,source_id))',
    'CREATE TABLE pilot_quarantine (run_id TEXT NOT NULL REFERENCES pilot_runs(id), '
    'source_id TEXT NOT NULL, reason TEXT NOT NULL, PRIMARY KEY(run_id,source_id))',
)


def _json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def plan_grouped_holdout(listings, verified_groups, cutoff):
    """Prepare a temporal split using externally verified physical-property IDs.

    Listing IDs cannot stand in for property IDs. Unmapped listings stay out,
    and earlier records of properties in the holdout are purged from training.
    """
    cutoff = utc(cutoff)
    eligible = [(row, opaque(verified_groups[row.source_id])) for row in listings
                if row.source_id in verified_groups and row.asking_currency == 'AMD']
    test_groups = {group for row, group in eligible if utc(row.observed_at) >= cutoff}
    train = sorted((row.source_id, row.observed_at) for row, group in eligible
                   if utc(row.observed_at) < cutoff and group not in test_groups)
    test = sorted((row.source_id, row.observed_at) for row, _ in eligible if utc(row.observed_at) >= cutoff)
    if not train or not test:
        raise ValueError('insufficient_grouped_temporal_evidence')
    return dict(cutoff=cutoff, train=train, holdout=test, excluded=len(listings) - len(train) - len(test))


def _district_index(listings, minimum=5):
    """Preview of AMD-only staging totals, separate from any WSE aggregate or public data view."""
    districts = defaultdict(list)
    for row in listings:
        if row.asking_currency == 'AMD':
            districts[row.district].append(row)
    population = [Decimal(row.asking_amount) / Decimal(row.area_sqm) for rows in districts.values() for row in rows]
    base = median(population) if len(population) >= minimum else None
    return [{
        'district': district,
        'sample_count': len(rows),
        'observed_from': min(row.observed_at for row in rows),
        'observed_through': max(row.observed_at for row in rows),
        'median_monthly_asking_amd': str(median(Decimal(row.asking_amount) for row in rows)) if len(rows) >= minimum else None,
        'relative_amd_per_sqm_index': (
            str((100 * median(Decimal(row.asking_amount) / Decimal(row.area_sqm) for row in rows) / base).quantize(Decimal('.01')))
            if base and len(rows) >= minimum else None),
    } for district, rows in sorted(districts.items())]


def _write(connection, run_id, batch, destination):
    rows = batch['listings']
    quarantined = batch['quarantine']
    canonical = dict(batch, listings=[asdict(row) for row in rows])
    digest = hashlib.sha256(_json(canonical).encode()).hexdigest()
    mode = batch['input_kind']
    expected_marker = _MARKERS[mode]
    report = dict(mode=mode, status='stored', source='WSE.AM', source_url=CATALOG_URL,
                  published_aggregate_reference=PUBLISHER_INDEX_URL,
                  index_kind='bounded_listing_sample_amd_only', minimum_index_count=5,
                  district_index=_district_index(rows), database_destination=destination,
                  imported=len(rows), quarantine_count=len(quarantined),
                  quarantine_reasons=dict(Counter(item['reason'] for item in quarantined)),
                  field_completeness={field: sum(getattr(row, field) is not None for row in rows)
                                      for field in ('district', 'area_sqm', 'rooms', 'floor', 'total_floors', 'condition', 'original_currency')},
                  foreign_currency_pending_fx=sum(row.asking_currency != 'AMD' for row in rows),
                  **{key: batch[key] for key in ('catalog_pages', 'requests', 'discovered', 'duplicate_links',
                                                 'unprocessed', 'stop_reason', 'coverage')})
    connection.execute('PRAGMA foreign_keys=ON')
    connection.execute('BEGIN IMMEDIATE')
    try:
        marker = connection.execute('PRAGMA application_id').fetchone()[0]
        schema = tuple(row[0] for row in connection.execute(
            "SELECT sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY rowid"
        ))
        if marker == 0 and not schema:
            for ddl in _DDL:
                connection.execute(ddl)
            connection.execute(f'PRAGMA application_id={expected_marker}')
        elif marker != expected_marker or schema != _DDL:
            raise ValueError('unrecognized_staging_database')
        old = connection.execute('SELECT sha,report FROM pilot_runs WHERE id=?', (run_id,)).fetchone()
        if old:
            if old[0] != digest:
                raise ValueError('run_identity_conflict')
            report = json.loads(old[1])
            connection.commit()
            return dict(report, replayed=True, newly_imported=0)
        connection.execute('INSERT INTO pilot_runs VALUES (?,?,?)', (run_id, digest, _json(report)))
        connection.executemany('INSERT INTO pilot_observations VALUES (?,?,?,?)',
                               [(run_id, row.source_id, row.observed_at, _json(asdict(row))) for row in rows])
        connection.executemany('INSERT INTO pilot_quarantine VALUES (?,?,?)',
                               [(run_id, row['source_id'], row['reason']) for row in quarantined])
        connection.commit()
        return dict(report, replayed=False, newly_imported=len(rows))
    except BaseException:
        connection.rollback()
        raise


def staging_path(destination):
    path = Path(destination).expanduser()
    if not path.is_absolute() or not STAGE_NAME.fullmatch(path.name) or path.resolve() != path:
        raise ValueError('invalid_staging_destination')
    repo = Path(__file__).resolve().parents[3]
    if path.is_relative_to(repo) or any(part in ('incoming', 'raw', 'processed', 'research') for part in path.parts):
        raise ValueError('invalid_staging_destination')
    if not path.parent.is_dir():
        raise ValueError('missing_staging_directory')
    return path


def store_pilot(destination, run_id, batch):
    if batch['input_kind'] == 'real_data':
        decisions = authorize_catalog(run_id)
        if any(decision.decision != 'allow' for decision in decisions.values()):
            raise ValueError('staging_authorization_denied')
        listings = batch['listings']
        if (batch['coverage'] != 'bounded_partial_sample' or len(listings) > 30
                or any(type(row) is not Listing or not isinstance(row.source_url, str)
                       or not row.source_url.startswith('https://wse.am/snyat/')
                       or detail_id(row.source_url) != row.source_id or row.condition is not None
                       or row.location_precision != 'district' or row.listing_status != 'listed_in_catalog'
                       for row in listings)):
            raise ValueError('invalid_real_staging_batch')
        ids = [row.source_id for row in listings]
        if len(ids) != len(set(ids)) or set(ids) & {row['source_id'] for row in batch['quarantine']}:
            raise ValueError('ambiguous_real_staging_identity')
    path = staging_path(destination)
    # Exclusive creation gives a private initial file and prevents replacing another database.
    try:
        path.touch(mode=0o600, exist_ok=False)
    except FileExistsError:
        if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
            raise ValueError('invalid_staging_destination') from None
    connection = sqlite3.connect(path.as_uri() + '?mode=rw', uri=True, timeout=5)
    try:
        return _write(connection, run_id, batch, str(path))
    finally:
        connection.close()
