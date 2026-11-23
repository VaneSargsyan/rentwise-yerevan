"""Append-only source permission management. No migrations or listing updates."""
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .approval_migrations import CHECKSUM, VERSION, _verify_schema
from .database import DB_PATH
from ..governance.permission_policy import (
    RESTRICTIONS, SCOPE, USES, digest, evaluate_permission, opaque, reference, utc,
)


def database_path(db_path, *, write=False):
    if db_path is None or not str(db_path).strip():
        raise ValueError('An explicit existing database path is required')
    path = Path(db_path).expanduser().resolve(strict=True)
    if not path.is_file():
        raise ValueError('An existing database file is required')
    if write:
        protected = [DB_PATH] + [Path(os.environ[k]) for k in
                     ('RENTWISE_STAGE_DB', 'RENTWISE_REPLAY_DB') if os.environ.get(k)]
        for target in protected:
            if path == target.expanduser().resolve() or (target.exists() and path.samefile(target)):
                raise ValueError('Writes to production or protected staging/replay databases are disabled')
    return path


@contextmanager
def permission_connection(db_path, *, write=False):
    path = database_path(db_path, write=write)
    c = sqlite3.connect(path.as_uri() + ('?mode=rw' if write else '?mode=ro'), uri=True)
    c.row_factory = sqlite3.Row
    try:
        c.execute('PRAGMA foreign_keys=ON')
        if not write:
            c.execute('PRAGMA query_only=ON')
        c.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
        try:
            rows = c.execute('SELECT version,checksum FROM governance_schema_versions').fetchall()
            if [tuple(row) for row in rows] != [(VERSION, CHECKSUM)]:
                raise ValueError('Unsupported governance schema')
            _verify_schema(c)
        except sqlite3.DatabaseError:
            raise ValueError('Governance schema is unavailable; no migration was attempted') from None
        yield c
        if write:
            c.commit()
    except BaseException:
        c.rollback()
        raise
    finally:
        c.close()


def _exact(data, required, optional=()):
    if not isinstance(data, dict) or set(data) - set(required) - set(optional) or set(required) - set(data):
        raise ValueError('Unexpected or missing permission metadata fields')


def _prepare(c, operation, data):
    if operation == 'evidence':
        _exact(data, ('id', 'evidence_reference', 'evidence_sha256', 'recorded_at', 'recorded_by'))
        row = dict(id=opaque(data['id']), source='wse', evidence_reference=reference(data['evidence_reference']),
                   evidence_sha256=digest(data['evidence_sha256']), recorded_at=utc(data['recorded_at']),
                   recorded_by=opaque(data['recorded_by']), scope_summary=SCOPE)
        table = 'source_permission_evidence'
        if c.execute('SELECT 1 FROM source_permission_evidence WHERE source=? AND evidence_sha256=?',
                     ('wse', row['evidence_sha256'])).fetchone():
            raise ValueError('Evidence digest is already registered')
    elif operation == 'grant':
        _exact(data, ('id', 'evidence_id', 'permitted_uses', 'coverage_start', 'effective_at', 'decided_at', 'decided_by'),
               ('coverage_end', 'expires_at'))
        uses = data['permitted_uses']
        if (not isinstance(uses, list) or not uses or
                any(not isinstance(x, str) or x not in USES for x in uses) or len(set(uses)) != len(uses)):
            raise ValueError('Unsupported permitted uses')
        row = {k: opaque(data[k]) for k in ('id', 'evidence_id', 'decided_by')}
        for k in ('coverage_start', 'effective_at', 'decided_at'):
            row[k] = utc(data[k])
        for k in ('coverage_end', 'expires_at'):
            row[k] = utc(data[k]) if data.get(k) is not None else None
        e = c.execute('SELECT * FROM source_permission_evidence WHERE id=?', (row['evidence_id'],)).fetchone()
        if not e or e['source'] != 'wse' or utc(e['recorded_at']) > row['decided_at']:
            raise ValueError('Missing or not-yet-recorded evidence')
        reference(e['evidence_reference']); digest(e['evidence_sha256'])
        if ((row['coverage_end'] and row['coverage_end'] < row['coverage_start']) or
                (row['expires_at'] and row['expires_at'] <= row['effective_at'])):
            raise ValueError('Invalid coverage or expiry bounds')
        row.update(purpose='noncommercial_education', permitted_uses_json=json.dumps(sorted(uses)),
                   restrictions_json=json.dumps(RESTRICTIONS, sort_keys=True),
                   decision_reason='reviewed_educational_authorization')
        table = 'source_permission_grants'
        if c.execute('SELECT 1 FROM source_permission_grants WHERE evidence_id=? AND permitted_uses_json=? '
                     'AND coverage_start=? AND coverage_end IS ? AND effective_at=? AND expires_at IS ?',
                     tuple(row[k] for k in ('evidence_id', 'permitted_uses_json', 'coverage_start',
                                           'coverage_end', 'effective_at', 'expires_at'))).fetchone():
            raise ValueError('Equivalent grant already exists')
    elif operation == 'event':
        _exact(data, ('id', 'grant_id', 'event_type', 'effective_at', 'recorded_at', 'actor'),
               ('replacement_grant_id', 'evidence_id'))
        row = {k: opaque(data[k]) for k in ('id', 'grant_id', 'actor')}
        row.update(effective_at=utc(data['effective_at']), recorded_at=utc(data['recorded_at']))
        row['event_type'] = data['event_type']
        if row['event_type'] not in ('withdrawn', 'superseded'):
            raise ValueError('Unsupported event')
        grant = c.execute('SELECT * FROM source_permission_grants WHERE id=?', (row['grant_id'],)).fetchone()
        if not grant or row['recorded_at'] < utc(grant['decided_at']):
            raise ValueError('Missing grant or invalid event recording time')
        row['replacement_grant_id'] = opaque(data['replacement_grant_id']) if data.get('replacement_grant_id') else None
        row['evidence_id'] = opaque(data['evidence_id']) if data.get('evidence_id') else None
        if (row['event_type'] == 'withdrawn') != (row['replacement_grant_id'] is None):
            raise ValueError('Supersession requires a replacement; withdrawal forbids one')
        if row['replacement_grant_id']:
            if row['replacement_grant_id'] == row['grant_id'] or not c.execute(
                    'SELECT 1 FROM source_permission_grants WHERE id=?', (row['replacement_grant_id'],)).fetchone():
                raise ValueError('Invalid replacement grant')
        if row['evidence_id'] and not c.execute('SELECT 1 FROM source_permission_evidence WHERE id=?',
                                               (row['evidence_id'],)).fetchone():
            raise ValueError('Missing event evidence')
        row['reason'] = 'reviewed_' + row['event_type']
        table = 'source_permission_events'
        if c.execute('SELECT 1 FROM source_permission_events WHERE grant_id=? AND event_type=? AND effective_at=?',
                     (row['grant_id'], row['event_type'], row['effective_at'])).fetchone():
            raise ValueError('Equivalent event already exists')
    else:
        raise ValueError('Unsupported operation')
    if c.execute(f'SELECT 1 FROM {table} WHERE id=?', (row['id'],)).fetchone():
        raise ValueError('Decision identity already exists')
    return table, row


def manage_permission(db_path, operation, data, *, commit=False):
    """Default preview; revalidate in the write transaction on explicit commit."""
    if type(commit) is not bool:
        raise ValueError('commit must be an explicit boolean')
    with permission_connection(db_path, write=commit) as c:
        table, row = _prepare(c, operation, data)
        if commit:
            c.execute(f"INSERT INTO {table} ({','.join(row)}) VALUES ({','.join('?' for _ in row)})", tuple(row.values()))
        return {'mode': 'commit' if commit else 'report-only', 'operation': operation, 'record': row}


def evaluate_database(db_path, **request):
    with permission_connection(db_path) as c:
        evidence = [dict(r) for r in c.execute('SELECT * FROM source_permission_evidence ORDER BY id')]
        grants = [dict(r) for r in c.execute('SELECT * FROM source_permission_grants ORDER BY id')]
        events = [dict(r) for r in c.execute('SELECT * FROM source_permission_events ORDER BY id')]
        return evaluate_permission(evidence, grants, events, **request)
