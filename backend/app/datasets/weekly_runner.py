"""Manually invoked coordinator with proof-based reconciliation; never a scheduler."""
from datetime import datetime,timezone
import json,sqlite3
from ..db import workflow_journal as journal,workflow_inventory as inventory
from .weekly_runner_contracts import fixture,validate_fixture
from ..governance.permission_policy import utc


class SimulatedCrash(BaseException):
    """Test-only crash hook: transaction contexts roll back, durable start survives."""


def initialize(journal_path,inventory_path):
    # Reject an unrelated journal path before any enrollment metadata write.
    path=journal._path(journal_path,False)
    if path.exists():
        with journal.connection(path):pass
        return journal.initialize(path,inventory.identity(inventory_path))
    return journal.initialize(journal_path,inventory.identity(inventory_path,create=True))


def _clock(value):return utc(value if value is not None else datetime.now(timezone.utc).isoformat())


def _context(journal_path,inventory_path,name,period,at):
    selected=validate_fixture(fixture(name,period));now=_clock(at)
    if utc(selected['manifest']['batch']['captured_at'])>now:raise journal.Error('future_fixture')
    try:identity=inventory.identity(inventory_path)
    except sqlite3.Error:raise journal.Error('inventory_unavailable') from None
    with journal.connection(journal_path) as c:
        if journal.binding(c)!=identity:raise journal.Error('inventory_identity_mismatch')
    value=inventory.intent(identity,selected)
    return selected,value,now


def preview(journal_path,inventory_path,*,fixture_name,period,at):
    selected,value,now=_context(journal_path,inventory_path,fixture_name,period,at)
    with journal.connection(journal_path) as c:
        row=c.execute('SELECT fixture_sha256 FROM workflow_operations WHERE period_id=?',(period,)).fetchone()
        if row and row[0]!=selected['fixture_sha256']:raise journal.Error('period_fixture_conflict')
    result=inventory.preview(inventory_path,selected,value)
    return dict(schema_version='1.0.0',input_kind='synthetic_only',dry_run=True,period=selected['manifest']['period'],
        fixture_name=fixture_name,fixture_sha256=selected['fixture_sha256'],operation_id=inventory.operation_id(value),summary=result['summary'],
        projected_status=result['status'],operational_authorization=False)


def _claim(path,selected,value,attempt_id,retry_of,at):
    if not isinstance(attempt_id,str) or not journal.ATTEMPT.fullmatch(attempt_id):raise journal.Error('invalid_attempt_id')
    if retry_of is not None and (not isinstance(retry_of,str) or not journal.ATTEMPT.fullmatch(retry_of)):raise journal.Error('invalid_retry')
    op=inventory.operation_id(value);m=selected['manifest']
    with journal.connection(path,True) as c:
        if journal.binding(c)!=value['inventory_id']:raise journal.Error('inventory_identity_mismatch')
        existing=c.execute('SELECT * FROM workflow_operations WHERE period_id=?',(value['period_id'],)).fetchone()
        if existing and (existing['id']!=op or existing['fixture_sha256']!=selected['fixture_sha256']):raise journal.Error('period_fixture_conflict')
        if c.execute('SELECT 1 FROM workflow_attempts WHERE id=?',(attempt_id,)).fetchone():
            record=journal._record(c,attempt_id)
            if record['operation_id']!=op or record['retry_of']!=retry_of:raise journal.Error('attempt_identity_conflict')
            if record['status']=='started':raise journal.Error('reconcile_required')
            return record
        latest=c.execute('SELECT id FROM workflow_attempts WHERE operation_id=? ORDER BY started_at DESC,rowid DESC LIMIT 1',(op,)).fetchone()
        if latest:
            record=journal._record(c,latest[0])
            if record['status']=='succeeded':
                if retry_of is not None and retry_of != record['retry_of']:
                    raise journal.Error('invalid_retry')
                return record
            if record['status']=='started' or record['error_category']=='inventory_evidence_unavailable':raise journal.Error('reconcile_required')
            if retry_of!=record['id']:raise journal.Error('explicit_retry_required')
            if at<record['finished_at']:raise journal.Error('invalid_attempt_clock')
        elif retry_of is not None:raise journal.Error('invalid_retry')
        active=c.execute("SELECT 1 FROM workflow_events e WHERE e.revision=(SELECT MAX(revision) FROM workflow_events WHERE attempt_id=e.attempt_id) AND (e.status='started' OR e.error_category='inventory_evidence_unavailable')").fetchone()
        if active:raise journal.Error('reconcile_required')
        last_time=c.execute('SELECT MAX(at) FROM workflow_events').fetchone()[0]
        if last_time and at<last_time:raise journal.Error('invalid_attempt_clock')
        if not existing:
            c.execute('INSERT INTO workflow_operations VALUES (?,?,?,?,?,?)',(op,value['period_id'],m['fixture_name'],selected['fixture_sha256'],json.dumps(m,sort_keys=True),json.dumps(value,sort_keys=True)))
        c.execute('INSERT INTO workflow_attempts VALUES (?,?,?,?)',(attempt_id,op,retry_of,at))
        journal._append(c,attempt_id,'started',at)
        return None


def run(journal_path,inventory_path,*,fixture_name,period,attempt_id,at=None,finished_at=None,retry_of=None,hook=lambda stage:None):
    selected,value,now=_context(journal_path,inventory_path,fixture_name,period,at)
    finish=utc(finished_at) if finished_at is not None else None
    if finish is not None and finish<now:raise journal.Error('invalid_attempt_clock')
    cached=_claim(journal_path,selected,value,attempt_id,retry_of,now)
    if cached:return dict(attempt=cached,replayed=True,input_kind='synthetic_only')
    try:
        hook('after_started')
        start_failed = False
    except Exception:
        # The claim is already durable. Record an ordinary error while retaining
        # the crash/reconciliation path for process termination or lost storage.
        start_failed = True
    with journal.connection(journal_path,True) as c:
        if journal._record(c,attempt_id)['status']!='started':raise journal.Error('attempt_not_started')
        if start_failed:
            status,error,summary = _recover(inventory_path, value, attempt_id, reconciliation=False)
        else:
            try:
                result=inventory.commit(inventory_path,selected,value,attempt_id=attempt_id,hook=hook)
                hook('after_inventory_commit')
                # Finalization failure is handled through durable inventory evidence.
                hook('before_finalize')
                status,error,summary = _outcome(result, attempt_id, reconciliation=False)
            except Exception:
                status,error,summary = _recover(inventory_path, value, attempt_id, reconciliation=False)
        ended=finish or (_clock(None) if at is None else now)
        journal._append(c,attempt_id,status,ended,error=error,summary=summary)
        return dict(attempt=journal._record(c,attempt_id),replayed=False,input_kind='synthetic_only')


def _outcome(receipt, attempt_id, *, reconciliation):
    if receipt is not None:
        summary = dict(receipt['summary'], inventory_commit_reused=receipt['committed_by'] != attempt_id)
        return receipt['status'], receipt['error_category'], summary
    if reconciliation:
        return 'interrupted', 'no_inventory_commit', None
    return 'failed', 'inventory_execution_failed', None


def _recover(path, value, attempt_id, *, reconciliation):
    try:
        return _outcome(inventory.receipt(path, value), attempt_id, reconciliation=reconciliation)
    except Exception:
        return 'interrupted', 'inventory_evidence_unavailable', None


def reconcile(journal_path,inventory_path,*,attempt_id,at=None):
    if not isinstance(attempt_id,str) or not journal.ATTEMPT.fullmatch(attempt_id):raise journal.Error('invalid_attempt_id')
    now=_clock(at)
    with journal.connection(journal_path,True) as c:
        record=journal._record(c,attempt_id)
        if record['status'] in ('succeeded','failed') or record['error_category']=='no_inventory_commit':return dict(attempt=record,replayed=True,input_kind='synthetic_only')
        if now<record['started_at'] or record['finished_at'] and now<record['finished_at']:raise journal.Error('invalid_attempt_clock')
        row=c.execute('SELECT intent_json FROM workflow_operations WHERE id=?',(record['operation_id'],)).fetchone()
        value=json.loads(row[0])
        status,error,summary = _recover(inventory_path, value, attempt_id, reconciliation=True)
        if record['status']==status and record['error_category']==error:return dict(attempt=record,replayed=True,input_kind='synthetic_only')
        journal._append(c,attempt_id,status,now,error=error,summary=summary,reconciled=True)
        return dict(attempt=journal._record(c,attempt_id),replayed=False,input_kind='synthetic_only')
