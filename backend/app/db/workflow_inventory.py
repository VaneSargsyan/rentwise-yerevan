"""Inventory-side atomic workflow receipts; reuses all Step 9 mutation policies."""
from contextlib import contextmanager
import json,sqlite3
from uuid import uuid4
from . import synthetic_inventory as inventory
from ..datasets.synthetic_inventory import Batch
from ..datasets.weekly_runner_contracts import validate_fixture
from ..governance.readiness import fingerprint

BINDING='synthetic-workflow-inventory-binding-v1'


def _identity(c):
    row=c.execute('SELECT sha256,result FROM inventory_operations WHERE id=?',(BINDING,)).fetchone()
    if not row:raise inventory.Error('inventory_not_enrolled')
    value=json.loads(row[1])
    if row[0]!=fingerprint(value) or set(value)!={'inventory_id','schema_version','input_kind'} or value['schema_version']!='1.0.0' or value['input_kind']!='synthetic_only':raise inventory.Error('inventory_identity_mismatch')
    return value['inventory_id']


def identity(path,create=False):
    with inventory.connection(path,create) as c:
        if not c.execute("SELECT 1 FROM inventory_operations WHERE id='synthetic-inventory-seed-v1'").fetchone():raise inventory.Error('explicit_inventory_seed_required')
        if create and not c.execute('SELECT 1 FROM inventory_operations WHERE id=?',(BINDING,)).fetchone():
            value=dict(inventory_id='synthetic-inventory-instance-'+uuid4().hex,schema_version='1.0.0',input_kind='synthetic_only')
            c.execute('INSERT INTO inventory_operations VALUES (?,?,?)',(BINDING,fingerprint(value),inventory._json(value)))
        return _identity(c)


def intent(inventory_id,selected):
    selected=validate_fixture(selected);m=selected['manifest']
    return dict(inventory_id=inventory_id,period_id=m['period']['id'],fixture_sha256=selected['fixture_sha256'],evaluation_at=m['evaluation_at'],schema_version='1.0.0')


def operation_id(value):return 'synthetic-workflow-'+fingerprint(value)


def receipt(path,value):
    with inventory.connection(path) as c:return _receipt(c,value)


def _receipt(c,value):
    if _identity(c)!=value['inventory_id']:raise inventory.Error('inventory_identity_mismatch')
    row=c.execute('SELECT sha256,result FROM inventory_operations WHERE id=?',(operation_id(value),)).fetchone()
    if not row:return None
    if row[0]!=fingerprint(value):raise inventory.Error('receipt_mismatch')
    result=json.loads(row[1])
    if result.get('intent')!=value:raise inventory.Error('receipt_mismatch')
    return result


def _commit(c,selected,value,hook,attempt_id):
    if _identity(c)!=value['inventory_id']:raise inventory.Error('inventory_identity_mismatch')
    cached=_receipt(c,value)
    if cached:return cached
    m=validate_fixture(selected)['manifest'];op=operation_id(value)
    slot='synthetic-weekly-slot-'+fingerprint(value['period_id'])
    row=c.execute('SELECT sha256 FROM inventory_operations WHERE id=?',(slot,)).fetchone()
    if row and row[0]!=fingerprint(value):raise inventory.Error('period_fixture_conflict')
    batch=Batch.model_validate_json(json.dumps(m['batch']))
    before=inventory._states(c)
    batch=batch.model_copy(update={'expected_revisions':{k:s['revision'] for k,s in before.items()},'operation_id':op+'-observe'})
    observed=inventory.apply_batch(None,batch,at=m['evaluation_at'],_connection=c)
    hook('after_observations')
    current=inventory._states(c)
    cleaned=inventory.cleanup(None,at=m['evaluation_at'],operation_id=op+'-cleanup',
        expected_revisions={k:s['revision'] for k,s in current.items()},dry_run=False,_connection=c)
    hook('after_cleanup')
    summary=dict(processed_observations=observed['observed'],duplicate_observations=observed['duplicate_observations'],
        created_inventory=sum(e['previous_status'] is None for e in observed['changes']),
        updated_inventory=sum(e['previous_status'] is not None for e in observed['changes']),
        stale_listings=sum(e['new_status']=='stale_candidate' for e in cleaned['changes']),
        archived_listings=sum(e['new_status']=='archived' for e in cleaned['changes']),
        restored_listings=sum(e['previous_status']=='archived' and e['new_status']=='active' for e in observed['changes']),
        source_outcome=batch.outcome)
    source_failed=batch.outcome in ('failed','temporary_error')
    result=dict(intent=value,committed_by=attempt_id,summary=summary,status='failed' if source_failed else 'succeeded',error_category='synthetic_source_failed' if source_failed else None)
    c.execute('INSERT INTO inventory_operations VALUES (?,?,?)',(op,fingerprint(value),inventory._json(result)))
    if not row:c.execute('INSERT INTO inventory_operations VALUES (?,?,?)',(slot,fingerprint(value),inventory._json(value)))
    hook('before_inventory_commit')
    return result


def commit(path,selected,value,*,attempt_id,hook=lambda stage:None):
    if intent(value['inventory_id'],selected)!=value:raise inventory.Error('receipt_mismatch')
    with inventory.connection(path,True) as c:return _commit(c,selected,value,hook,attempt_id)


def preview(path,selected,value):
    # Only a query-only connection to disk; mutations run in an ephemeral RAM copy.
    memory=sqlite3.connect(':memory:');memory.row_factory=sqlite3.Row
    try:
        with inventory.connection(path) as c:c.backup(memory)
        memory.execute('PRAGMA foreign_keys=ON')
        memory.execute('BEGIN IMMEDIATE')
        return _commit(memory,selected,value,lambda stage:None,'synthetic-attempt-preview')
    finally:memory.rollback();memory.close()
