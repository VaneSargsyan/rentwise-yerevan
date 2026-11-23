"""Explicit Step 3 operations; no ingestion hook, migrations, or feature eligibility."""
import hashlib
import json
from datetime import date, datetime
from decimal import Decimal

from .wse_pilot_scope import district_pilot, DISTRICT_CHECKLIST_VERSION
from .permission_repository import permission_connection, _exact
from ..governance.permission_policy import opaque, utc, digest
from ..ingestion.exchange_rates import decimal_number, ExchangeRate
from ..ingestion.validation import normalize_record

SNAPSHOT_VERSION = CHECKLIST_VERSION = 1
NUMBERS = ('area_sqm', 'rooms', 'floor', 'total_floors', 'latitude', 'longitude', 'monthly_rent_amd')
EVIDENCE = ('original_price', 'original_currency', 'fx_rate', 'fx_unit', 'fx_date', 'fx_source')
FIELDS = ('source', 'source_id', 'district') + NUMBERS + EVIDENCE


def canonical(snapshot):
    if set(snapshot) != set(FIELDS):
        raise ValueError('Snapshot fields do not match privacy allowlist')
    result = dict(snapshot)
    for key in NUMBERS + ('original_price', 'fx_rate', 'fx_unit'):
        if result[key] is not None:
            value = decimal_number(result[key])
            if abs(value) > Decimal('1e12'):
                raise ValueError('Numeric overflow')
            result[key] = format(value.normalize(), 'f') if value else '0'
    if result['source'] != 'wse' or not isinstance(result['source_id'], str) or not result['source_id'].isascii() or not result['source_id'].isdigit() or int(result['source_id']) <= 0:
        raise ValueError('Invalid source identity')
    # Only controlled vocabulary text can enter the snapshot.
    from ..ingestion.districts import DISTRICTS
    from ..ingestion.exchange_rates import CBA_URL
    if result['district'] not in DISTRICTS.values() or result['original_currency'] not in ('AMD', 'USD'):
        raise ValueError('Invalid district or currency')
    if result['fx_source'] not in (None, CBA_URL):
        raise ValueError('Unsupported currency provenance')
    if result['fx_date'] is not None:
        result['fx_date'] = date.fromisoformat(result['fx_date']).isoformat()
    return result


def encoded(snapshot):
    return json.dumps(canonical(snapshot), sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def material_hash(snapshot):
    return hashlib.sha256(encoded(snapshot).encode('utf-8')).hexdigest()


def _current(c, listing_id, run_id):
    listing = c.execute('SELECT * FROM listings WHERE id=?', (listing_id,)).fetchone()
    run = c.execute('SELECT * FROM ingestion_runs WHERE id=?', (run_id,)).fetchone()
    p = c.execute('SELECT * FROM listing_provenance WHERE listing_id=? AND run_id=?', (listing_id, run_id)).fetchone()
    if not listing or not run or not p or run['status'] != 'completed' or run['source'] != 'wse' or listing['source'] != 'wse':
        raise ValueError('Missing completed accepted run provenance')
    summary = json.loads(run['summary_json'])
    pilot = district_pilot(run, summary)
    observed = utc(listing['collected_at'] if pilot else run['observed_at'])
    if (utc(run['started_at']) > utc(run['completed_at']) or observed > utc(run['completed_at'])
            or utc(listing['last_seen']) != observed or utc(listing['collected_at']) != observed
            or (pilot and (utc(run['observed_at']) > observed or listing['source_url'] is not None
                           or listing['condition'] is not None))
            or utc(listing['first_seen']) > observed or listing_id != 'wse:' + p['source_id']):
        raise ValueError('Historical reconstruction mismatch')
    digest(run['fingerprint'])
    if summary.get('quality_policy_version') != 1 or run['origin'] not in ('fixture', 'live'):
        raise ValueError('Unsupported ingestion provenance')
    if c.execute('SELECT 1 FROM listing_review_items WHERE run_id=? AND source_id=?', (run_id, p['source_id'])).fetchone():
        raise ValueError('Rejected or quarantined source record')
    snapshot = {key: listing[key] for key in ('source', 'district') + NUMBERS}
    snapshot.update({key: p[key] for key in EVIDENCE})
    snapshot['source_id'] = p['source_id']
    return canonical(snapshot), observed


def _match_run_artifact(c, data, snapshot, observed):
    """Phase 1 fingerprint binds the exact sanitized run items, including order.

    Timestamps alone cannot detect edits made without updating last_seen. Never
    infer historical material values from timestamps: require the original artifact.
    """
    items = data['run_items']
    if not isinstance(items, list) or not items:
        raise ValueError('Original sanitized run items required')
    fingerprint = hashlib.sha256(json.dumps(items, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    run = c.execute('SELECT fingerprint FROM ingestion_runs WHERE id=?', (data['ingestion_run_id'],)).fetchone()
    if fingerprint != run[0]:
        raise ValueError('Run artifact fingerprint mismatch')
    matches = [item for item in items if item.get('listing', {}).get('id') == snapshot['source_id']]
    if len(matches) != 1:
        raise ValueError('Ambiguous run artifact')
    item = matches[0]
    if item.get('outcome') != 'accepted' or item.get('errors') != [] or item.get('flags') != []:
        raise ValueError('Run artifact was not accepted')
    listing, provenance = item['listing'], item['provenance']
    original = {key: listing.get(key) for key in ('source', 'district') + NUMBERS}
    original.update({key: provenance.get(key) for key in EVIDENCE})
    original['source_id'] = listing['id']
    if utc(listing['collected_at']) != observed or material_hash(original) != material_hash(snapshot):
        raise ValueError('Historical material mismatch')


def checklist(snapshot, observed, *, district_only=False):
    s = canonical(snapshot)
    checks = dict(source_and_rental_scope=True, required_numeric_values=True,
                  district_and_coordinates=True, floor_consistency=True,
                  currency_and_provenance=True, review_flags_and_quarantine=True, privacy=True)
    rate = None
    try:
        if s['original_currency'] == 'USD':
            rate = ExchangeRate(decimal_number(s['fx_rate']), decimal_number(s['fx_unit']),
                                date.fromisoformat(s['fx_date']), s['fx_source'])
            age = (datetime.fromisoformat(utc(observed)).date() - rate.effective_date).days
            if not 0 <= age <= 7:
                raise ValueError('Rate date')
        elif any(s[k] is not None for k in ('fx_rate', 'fx_unit', 'fx_date', 'fx_source')):
            raise ValueError('Unexpected AMD conversion')
        expected = rate.convert(s['original_price']) if rate else decimal_number(s['original_price'])
        if expected != decimal_number(s['monthly_rent_amd']):
            raise ValueError('Conversion mismatch')
    except (ValueError, TypeError):
        checks['currency_and_provenance'] = False
    row = dict(id=int(s['source_id']), district=s['district'], currency=s['original_currency'],
               price=s['original_price'], area=s['area_sqm'], rooms=s['rooms'], floor=s['floor'],
               total_floors=s['total_floors'], latitude=s['latitude'], longitude=s['longitude'])
    _, _, errors, flags = normalize_record(row, rate, district_only=district_only)
    if district_only:
        checks['district_only_amd_scope'] = (
            s['latitude'] is None and s['longitude'] is None and s['original_currency'] == 'AMD'
        )
    checks['required_numeric_values'] = not errors
    geography_check = 'known_district' if district_only else 'district_and_coordinates'
    if district_only:
        del checks['district_and_coordinates']
    checks[geography_check] = not any(x in flags for x in ('unknown_district', 'outside_yerevan_envelope'))
    checks['floor_consistency'] = 'floor_inconsistency' not in flags
    checks['review_flags_and_quarantine'] = not errors and not flags
    return checks


def _insert(c, table, row):
    c.execute(f"INSERT INTO {table} ({','.join(row)}) VALUES ({','.join('?' for _ in row)})", tuple(row.values()))


def manage_observation(db_path, operation, data, *, commit=False):
    if type(commit) is not bool:
        raise ValueError('Explicit boolean required')
    with permission_connection(db_path, write=commit) as c:
        if operation == 'capture':
            _exact(data, ('id', 'listing_id', 'ingestion_run_id', 'run_items'))
            snapshot, observed = _current(c, data['listing_id'], data['ingestion_run_id'])
            _match_run_artifact(c, data, snapshot, observed)
            checks = checklist(snapshot, observed)
            if not all(checks.values()):
                raise ValueError('Current data cannot reconstruct accepted observation')
            row = dict(id=opaque(data['id']), listing_id=data['listing_id'], ingestion_run_id=data['ingestion_run_id'],
                       source_id=snapshot['source_id'], observed_at=observed, snapshot_json=encoded(snapshot),
                       material_sha256=material_hash(snapshot), snapshot_schema_version=SNAPSHOT_VERSION,
                       capture_method='staging_reconstruction')
            table = 'listing_observations'
            if c.execute('SELECT 1 FROM listing_observations WHERE listing_id=? AND ingestion_run_id=?',
                         (data['listing_id'], data['ingestion_run_id'])).fetchone():
                raise ValueError('Observation already captured')
        elif operation == 'verify':
            _exact(data, ('id', 'observation_id', 'decided_at', 'decided_by'), ('supersedes_id',))
            o = c.execute('SELECT * FROM listing_observations WHERE id=?', (data['observation_id'],)).fetchone()
            if not o or o['snapshot_schema_version'] != SNAPSHOT_VERSION:
                raise ValueError('Unsupported or missing observation')
            snapshot = canonical(json.loads(o['snapshot_json']))
            if material_hash(snapshot) != o['material_sha256']:
                raise ValueError('Observation hash mismatch')
            current, observed = _current(c, o['listing_id'], o['ingestion_run_id'])
            checks = checklist(snapshot, o['observed_at'])
            checks['current_material_matches'] = material_hash(current) == o['material_sha256']
            checks['observation_identity'] = observed == utc(o['observed_at']) and snapshot['source_id'] == o['source_id']
            decided = utc(data['decided_at'])
            run = c.execute('SELECT completed_at FROM ingestion_runs WHERE id=?', (o['ingestion_run_id'],)).fetchone()
            if decided < max(observed, utc(run[0])):
                raise ValueError('Decision precedes completed observation')
            previous = c.execute('SELECT * FROM observation_verifications WHERE observation_id=? AND id NOT IN '
                                 '(SELECT supersedes_id FROM observation_verifications WHERE supersedes_id IS NOT NULL)', (o['id'],)).fetchall()
            supersedes = data.get('supersedes_id')
            if previous and (len(previous) != 1 or supersedes != previous[0]['id'] or decided < utc(previous[0]['decided_at'])):
                raise ValueError('Explicit latest decision supersession required')
            if not previous and supersedes is not None:
                raise ValueError('Invalid supersession')
            row = dict(id=opaque(data['id']), observation_id=o['id'], material_sha256=o['material_sha256'],
                       checklist_version=CHECKLIST_VERSION, outcome='passed' if all(checks.values()) else 'failed',
                       checks_json=json.dumps(checks, sort_keys=True), decided_at=decided,
                       decided_by=opaque(data['decided_by']), decision_method='automated', supersedes_id=supersedes)
            table = 'observation_verifications'
        else:
            raise ValueError('Unsupported observation operation')
        if c.execute(f'SELECT 1 FROM {table} WHERE id=?', (row['id'],)).fetchone():
            raise ValueError('Identity exists')
        if commit:
            _insert(c, table, row)
        return dict(mode='commit' if commit else 'report-only', operation=operation, record=row,
                    meaning='Technical consistency only; no proof of ownership, availability, or authenticity; no usage authorization')


def observation_status(db_path, observation_id):
    """Read-only freshness assessment. Old passing audit rows never imply current verification."""
    with permission_connection(db_path) as c:
        o = c.execute('SELECT * FROM listing_observations WHERE id=?', (observation_id,)).fetchone()
        if not o:
            raise ValueError('Missing observation')
        decisions = c.execute('SELECT * FROM observation_verifications WHERE observation_id=? AND id NOT IN '
                             '(SELECT supersedes_id FROM observation_verifications WHERE supersedes_id IS NOT NULL)',
                             (observation_id,)).fetchall()
        try:
            snapshot, observed = _current(c, o['listing_id'], o['ingestion_run_id'])
            run = c.execute('SELECT * FROM ingestion_runs WHERE id=?', (o['ingestion_run_id'],)).fetchone()
            pilot = district_pilot(run, json.loads(run['summary_json']))
            version = DISTRICT_CHECKLIST_VERSION if pilot else CHECKLIST_VERSION
            fresh = (o['snapshot_schema_version'] == SNAPSHOT_VERSION and observed == utc(o['observed_at'])
                     and snapshot['source_id'] == o['source_id']
                     and material_hash(snapshot) == o['material_sha256']
                     and material_hash(json.loads(o['snapshot_json'])) == o['material_sha256']
                     and all(checklist(snapshot, observed, district_only=pilot).values()))
        except (ValueError, TypeError, KeyError):
            fresh = False
            version = CHECKLIST_VERSION
        passed = (fresh and len(decisions) == 1 and decisions[0]['outcome'] == 'passed'
                  and decisions[0]['checklist_version'] == version
                  and decisions[0]['material_sha256'] == o['material_sha256'])
        return dict(mode='report-only', observation_id=observation_id, material_current=fresh,
                    technical_status='passed' if passed else 'renewed_verification_required',
                    usage_authorized=False)
