"""Step 4: auditable run eligibility only; no cleaning, feature generation or export."""
import json

from .wse_pilot_scope import district_pilot, DISTRICT_PURPOSES, DISTRICT_CHECKLIST_VERSION
from .permission_repository import permission_connection, _exact
from .observation_repository import _current, checklist, material_hash, SNAPSHOT_VERSION, CHECKLIST_VERSION, _insert
from ..governance.permission_policy import evaluate_permission, opaque, utc

POLICY_VERSION = 1
PURPOSES = ('statistical_analysis', 'ml_training', 'educational_presentation')


def _evaluate(c, data, *, check_identity=True):
    _exact(data, ('id', 'ingestion_run_id', 'purpose', 'evaluated_at', 'noncommercial', 'excludes_personal_data'), ('attribution',))
    identity = opaque(data['id'])
    run_id = opaque(data['ingestion_run_id'])
    at = utc(data['evaluated_at'])
    if data['purpose'] not in PURPOSES:
        raise ValueError('Unsupported educational build purpose')
    for key in ('noncommercial', 'excludes_personal_data', 'attribution'):
        if key in data and type(data[key]) is not bool:
            raise ValueError('Use conditions must be explicit booleans')
    if check_identity and c.execute('SELECT 1 FROM feature_build_authorizations WHERE id=?', (identity,)).fetchone():
        raise ValueError('Authorization identity already exists')
    run = c.execute('SELECT * FROM ingestion_runs WHERE id=?', (run_id,)).fetchone()
    if not run or run['source'] != 'wse' or run['status'] != 'completed':
        raise ValueError('A completed WSE ingestion run is required')
    observed = utc(run['observed_at'])
    if not utc(run['started_at']) <= utc(run['completed_at']) <= at or observed > utc(run['completed_at']):
        raise ValueError('Incompatible run timestamps')
    evidence = [dict(r) for r in c.execute('SELECT * FROM source_permission_evidence ORDER BY id')]
    grants = [dict(r) for r in c.execute('SELECT * FROM source_permission_grants ORDER BY id')]
    events = [dict(r) for r in c.execute('SELECT * FROM source_permission_events ORDER BY id')]
    permission = evaluate_permission(evidence, grants, events, source='wse', purpose=data['purpose'],
        observed_at=observed, evaluated_at=at, noncommercial=data['noncommercial'],
        excludes_personal_data=data['excludes_personal_data'], attribution=data.get('attribution', False))
    reasons = set()
    if permission['outcome'] != 'allowed':
        reasons.update('permission_' + reason for reason in permission['reason_codes'])
    pairs, excluded = [], []
    incompatible = False
    provenance = c.execute('SELECT * FROM listing_provenance WHERE run_id=? ORDER BY listing_id', (run_id,)).fetchall()
    summary = json.loads(run['summary_json'])
    if not isinstance(summary, dict):
        raise ValueError('Malformed ingestion summary')
    pilot = district_pilot(run, summary)
    version = DISTRICT_CHECKLIST_VERSION if pilot else CHECKLIST_VERSION
    if pilot and data['purpose'] not in DISTRICT_PURPOSES:
        reasons.add('district_only_purpose_denied')
    if type(summary.get('accepted')) is not int or summary['accepted'] != len(provenance):
        incompatible = True
        reasons.add('run_provenance_count_mismatch')
    for p in provenance:
        review = c.execute('SELECT 1 FROM listing_review_items WHERE run_id=? AND source_id=?', (run_id, p['source_id'])).fetchone()
        if review:
            excluded.append({'reason_code': 'rejected_or_quarantined'})
            continue
        try:
            current, current_at = _current(c, p['listing_id'], run_id)
            # Same-time replays must not make an older run silently current.
            newer = c.execute('SELECT r.completed_at FROM listing_provenance p JOIN ingestion_runs r ON r.id=p.run_id '
                              'WHERE p.listing_id=? AND p.run_id<>?', (p['listing_id'], run_id)).fetchall()
            if any(utc(r[0]) > utc(run['completed_at']) for r in newer):
                raise ValueError('Later ingestion exists')
            if not all(checklist(current, current_at, district_only=pilot).values()):
                raise ValueError('Current quality flags')
        except (ValueError, TypeError, KeyError):
            incompatible = True
            excluded.append({'reason_code': 'current_run_incompatible'})
            continue
        o = c.execute('SELECT * FROM listing_observations WHERE listing_id=? AND ingestion_run_id=?', (p['listing_id'], run_id)).fetchone()
        if not o:
            excluded.append({'reason_code': 'missing_observation'})
            continue
        try:
            snapshot = json.loads(o['snapshot_json'])
            if (o['snapshot_schema_version'] != SNAPSHOT_VERSION or o['source_id'] != p['source_id']
                    or utc(o['observed_at']) != current_at or material_hash(snapshot) != o['material_sha256']
                    or material_hash(current) != o['material_sha256']):
                raise ValueError('Observation mismatch')
        except (ValueError, TypeError, KeyError):
            incompatible = True
            excluded.append({'reason_code': 'observation_material_mismatch'})
            continue
        decisions = c.execute('SELECT * FROM observation_verifications WHERE observation_id=? AND id NOT IN '
            '(SELECT supersedes_id FROM observation_verifications WHERE supersedes_id IS NOT NULL)', (o['id'],)).fetchall()
        expected = dict(checklist(snapshot, current_at, district_only=pilot), current_material_matches=True, observation_identity=True)
        valid = False
        if len(decisions) == 1:
            v = decisions[0]
            try:
                checks = json.loads(v['checks_json'])
                valid = (v['outcome'] == 'passed' and v['checklist_version'] == version
                    and v['material_sha256'] == o['material_sha256'] and v['decision_method'] == 'automated'
                    and utc(run['completed_at']) <= utc(v['decided_at']) <= at
                    and (not pilot or evaluate_permission(
                        evidence, grants, events, source='wse', purpose=data['purpose'],
                        observed_at=current_at, evaluated_at=at, noncommercial=data['noncommercial'],
                        excludes_personal_data=data['excludes_personal_data'],
                        attribution=data.get('attribution', False),
                    )['grant_id'] == permission['grant_id'] is not None)
                    and set(checks) == set(expected) and all(checks[k] is True and expected[k] is True for k in expected))
            except (ValueError, TypeError, KeyError):
                pass
        if not valid:
            excluded.append({'reason_code': 'missing_or_incompatible_verification'})
            continue
        # IDs are operational opaque tokens, never source text or private references.
        pairs.append(dict(observation_id=opaque(o['id']), verification_id=opaque(v['id']),
                          material_sha256=o['material_sha256']))
    if incompatible:
        reasons.add('selected_run_incompatible')
    if not pairs:
        reasons.add('no_eligible_observations')
    allowed = not reasons
    reasons.update('excluded_' + item['reason_code'] for item in excluded)
    if allowed:
        reasons.add('eligible_observations_authorized')
    # The v1 schema requires a grant FK even for denied decisions. A sole rejected
    # candidate may be audited; missing/ambiguous grants cannot be persisted honestly.
    grant_id = permission['grant_id']
    if grant_id is None and len(grants) == 1:
        grant_id = grants[0]['id']
    if grant_id is not None:
        grant_id = opaque(grant_id)
    return dict(id=identity, ingestion_run_id=run_id, permission_grant_id=grant_id,
                purpose=data['purpose'], evaluated_at=at, policy_version=POLICY_VERSION,
                outcome='allowed' if allowed else 'denied', reason_codes=sorted(reasons),
                members=pairs if allowed else [], excluded=excluded,
                permission=permission, export_performed=False)


def authorize_features(db_path, data, *, commit=False):
    """Preview by default; recompute and atomically append decision/members on commit."""
    if type(commit) is not bool:
        raise ValueError('Explicit boolean required')
    with permission_connection(db_path, write=commit) as c:
        report = _evaluate(c, data)
        if commit:
            if report['permission_grant_id'] is None:
                raise ValueError('Cannot persist decision without an unambiguous grant reference; preview remains available')
            row = {k: report[k] for k in ('id', 'ingestion_run_id', 'permission_grant_id', 'purpose', 'evaluated_at', 'policy_version', 'outcome')}
            row['reason_codes_json'] = json.dumps(report['reason_codes'])
            _insert(c, 'feature_build_authorizations', row)
            for pair in report['members']:
                _insert(c, 'feature_build_members', dict(authorization_id=report['id'],
                    observation_id=pair['observation_id'], verification_id=pair['verification_id'],
                    ingestion_run_id=report['ingestion_run_id']))
        return dict(mode='commit' if commit else 'report-only', **report)
