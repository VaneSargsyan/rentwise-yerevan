"""Read-only extraction of exact authorized observation/verification memberships."""
from collections import Counter
import json

from ..db.wse_pilot_scope import district_pilot, DISTRICT_PURPOSES
from ..db.permission_repository import permission_connection
from ..db.feature_authorization_repository import _evaluate, POLICY_VERSION
from ..db.observation_repository import FIELDS, material_hash
from ..governance.permission_policy import opaque, utc
from .rental_cleaning import clean_records, dataset_digest, VERSION, COLUMNS


def extract_dataset(db_path, *, ingestion_run_id, authorization_id, purpose, evaluated_at,
                    noncommercial=False, excludes_personal_data=False, attribution=False, required_origin=None, district_pilot_only=False):
    """Return (DataFrame, safe report), using one mode=ro/query_only transaction.

    No database mutation, CSV export, collection, permission or verification action.
    """
    opaque(ingestion_run_id)
    opaque(authorization_id)
    at = utc(evaluated_at)
    if required_origin not in (None, 'fixture', 'live'):
        raise ValueError('unsupported_ingestion_origin')
    excluded = Counter()
    records = []
    reasons = []
    receipt_sha = None
    pilot = False
    with permission_connection(db_path) as c:
        auth = c.execute('SELECT * FROM feature_build_authorizations WHERE id=?', (authorization_id,)).fetchone()
        run = c.execute('SELECT * FROM ingestion_runs WHERE id=?', (ingestion_run_id,)).fetchone()
        summary = json.loads(run['summary_json']) if run else {}
        pilot = bool(run and district_pilot(run, summary))
        if pilot != district_pilot_only or (pilot and purpose not in DISTRICT_PURPOSES):
            reasons = ['unsupported_verification_profile']
        elif not auth:
            reasons = ['missing_authorization']
        elif required_origin is not None and not c.execute(
                'SELECT 1 FROM ingestion_runs WHERE id=? AND origin=?', (ingestion_run_id, required_origin)).fetchone():
            reasons = ['ingestion_origin_mismatch']
        elif (auth['ingestion_run_id'] != ingestion_run_id or auth['purpose'] != purpose
              or auth['outcome'] != 'allowed' or auth['policy_version'] != POLICY_VERSION
              or utc(auth['evaluated_at']) > at):
            reasons = ['incompatible_authorization']
        else:
            request = dict(id=authorization_id, ingestion_run_id=ingestion_run_id, purpose=purpose,
                evaluated_at=at, noncommercial=noncommercial, excludes_personal_data=excludes_personal_data,
                attribution=attribution)
            # Same snapshot, same Step 4 policy, no new authorization identity/write.
            current = _evaluate(c, request, check_identity=False)
            if current['outcome'] != 'allowed':
                reasons = current['reason_codes']
            elif current['permission_grant_id'] != auth['permission_grant_id']:
                reasons = ['authorization_grant_no_longer_current']
            else:
                live = {(p['observation_id'], p['verification_id'], p['material_sha256']) for p in current['members']}
                members = c.execute('SELECT * FROM feature_build_members WHERE authorization_id=? ORDER BY observation_id', (authorization_id,)).fetchall()
                if not members:
                    reasons = ['authorization_has_no_members']
                for member in members:
                    o = c.execute('SELECT * FROM listing_observations WHERE id=?', (member['observation_id'],)).fetchone()
                    v = c.execute('SELECT * FROM observation_verifications WHERE id=?', (member['verification_id'],)).fetchone()
                    if (not o or not v or member['ingestion_run_id'] != ingestion_run_id
                            or o['ingestion_run_id'] != ingestion_run_id or v['observation_id'] != o['id']
                            or v['material_sha256'] != o['material_sha256']):
                        reasons = ['authorization_membership_mismatch']
                        break
                    if (o['id'], v['id'], o['material_sha256']) not in live:
                        excluded['membership_not_currently_eligible'] += 1
                        continue
                    snapshot = json.loads(o['snapshot_json'])
                    if material_hash(snapshot) != o['material_sha256']:
                        reasons = ['observation_hash_mismatch']
                        break
                    # Snapshot allowlist is validated by Step 3 hashing; do not read
                    # arbitrary optional text from mutable listings.
                    records.append(dict({k: snapshot[k] for k in FIELDS},
                        authorization_id=authorization_id, ingestion_run_id=ingestion_run_id,
                        observation_id=opaque(o['id']), verification_id=opaque(v['id']),
                        listing_id='wse:' + snapshot['source_id'], observed_at=utc(o['observed_at']),
                        material_sha256=o['material_sha256'], condition=None, source_url=None))
                run_observations = c.execute('SELECT id FROM listing_observations WHERE ingestion_run_id=?', (ingestion_run_id,)).fetchall()
                member_ids = {m['observation_id'] for m in members}
                excluded['not_in_authorization'] += sum(o['id'] not in member_ids for o in run_observations)
                review = c.execute('SELECT outcome,COUNT(*) AS n FROM listing_review_items WHERE run_id=? GROUP BY outcome', (ingestion_run_id,)).fetchall()
                for row in review:
                    excluded['run_' + row['outcome']] += row['n']
                for entry in current['excluded']:
                    excluded['eligibility_' + entry['reason_code']] += 1
    if reasons:
        records = []
    if pilot and not reasons:
        receipt_sha = summary.get('receipt_sha256')
    frame, cleaning = clean_records(records, district_only=pilot and district_pilot_only)
    excluded.update(cleaning)
    if frame.empty and not reasons:
        reasons = ['no_eligible_authorized_records']
    report = dict(mode='report-only', cleaning_version=VERSION, authorization_policy_version=POLICY_VERSION,
        authorization_id=authorization_id, ingestion_run_id=ingestion_run_id, purpose=purpose,
        evaluated_at=at, outcome='ready' if not reasons else 'denied', reason_codes=sorted(set(reasons)),
        excluded_reason_counts=dict(sorted((k, v) for k, v in excluded.items() if v)),
        row_count=len(frame), columns=list(COLUMNS), dataset_sha256=dataset_digest(frame),
        database_modified=False, csv_exported=False)
    if receipt_sha is not None:
        report['pilot_receipt_sha256'] = receipt_sha
    return frame, report
