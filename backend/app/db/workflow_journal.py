"""Append-only attempt journal, separate from inventory and reviewer state."""
from contextlib import contextmanager
import json,os,re,sqlite3
from pathlib import Path
from .permission_repository import database_path,DB_PATH
from .synthetic_reviews import ReviewStoreError
from ..governance.readiness import fingerprint
from ..governance.permission_policy import utc

DEFAULT_PATH=Path(__file__).resolve().parents[3]/'data/research/synthetic_workflow.sqlite3'
APPLICATION_ID=0x52535746
Error=ReviewStoreError
STATUSES=('started','succeeded','failed','interrupted')
ATTEMPT=re.compile(r'^synthetic-attempt-[A-Za-z0-9_-]{1,70}$')
DDL=[
 'CREATE TABLE workflow_schema (version INTEGER PRIMARY KEY CHECK(version=1), checksum TEXT NOT NULL, inventory_id TEXT NOT NULL)',
 'CREATE TABLE workflow_operations (id TEXT PRIMARY KEY, period_id TEXT NOT NULL UNIQUE, fixture_name TEXT NOT NULL, fixture_sha256 TEXT NOT NULL, manifest_json TEXT NOT NULL, intent_json TEXT NOT NULL)',
 'CREATE TABLE workflow_attempts (id TEXT PRIMARY KEY, operation_id TEXT NOT NULL REFERENCES workflow_operations(id), retry_of TEXT REFERENCES workflow_attempts(id), started_at TEXT NOT NULL)',
 "CREATE TABLE workflow_events (attempt_id TEXT NOT NULL REFERENCES workflow_attempts(id), revision INTEGER NOT NULL CHECK(revision>=0), status TEXT NOT NULL CHECK(status IN ('started','succeeded','failed','interrupted')), at TEXT NOT NULL, error_category TEXT, summary_json TEXT, reconciled INTEGER NOT NULL CHECK(reconciled IN (0,1)), PRIMARY KEY(attempt_id,revision))",
]
for table in ('workflow_schema','workflow_operations','workflow_attempts','workflow_events'):
    for op in ('UPDATE','DELETE'):DDL.append(f"CREATE TRIGGER immutable_{table}_{op.lower()} BEFORE {op} ON {table} BEGIN SELECT RAISE(ABORT,'append_only'); END")
CHECKSUM=fingerprint(DDL)


def _path(value,existing=True):
    if value is None:raise Error('workflow_unavailable')
    path=Path(value).expanduser().resolve()
    if not(path.name=='synthetic_workflow.sqlite3' or path.name.startswith('synthetic-workflow-') and path.suffix=='.sqlite3'):raise Error('workflow_unavailable')
    for target in [DB_PATH]+[Path(os.environ[k]) for k in ('RENTWISE_STAGE_DB','RENTWISE_REPLAY_DB') if os.environ.get(k)]:
        if path==target.expanduser().resolve():raise Error('workflow_unavailable')
    if path.exists():
        try:return database_path(path,write=True)
        except (ValueError,OSError):raise Error('workflow_unavailable') from None
    if existing:raise Error('workflow_unavailable')
    return path


def _verify(c):
    if c.execute('PRAGMA application_id').fetchone()[0]!=APPLICATION_ID or c.execute('PRAGMA user_version').fetchone()[0]!=1:raise Error('workflow_unavailable')
    expected={(s.split()[1].lower(),s.split()[2]):' '.join(s.split()) for s in DDL}
    actual={(r[0],r[1]):' '.join(r[2].split()) for r in c.execute("SELECT type,name,sql FROM sqlite_master WHERE type IN ('table','trigger','view') AND name NOT LIKE 'sqlite_%'")}
    rows=c.execute('SELECT version,checksum FROM workflow_schema').fetchall()
    if actual!=expected or [tuple(r) for r in rows]!=[(1,CHECKSUM)]:raise Error('workflow_unavailable')


@contextmanager
def connection(path,write=False):
    c=sqlite3.connect(_path(path).as_uri()+('?mode=rw' if write else '?mode=ro'),uri=True,timeout=5);c.row_factory=sqlite3.Row
    try:
        c.execute('PRAGMA foreign_keys=ON')
        if not write:c.execute('PRAGMA query_only=ON')
        c.execute('BEGIN IMMEDIATE' if write else 'BEGIN');_verify(c);yield c
        if write:c.commit()
    except sqlite3.Error:
        try:c.rollback()
        except sqlite3.Error:pass
        raise Error('workflow_unavailable') from None
    except BaseException:c.rollback();raise
    finally:c.close()


def initialize(path,inventory_id):
    path=_path(path,False)
    if path.exists():
        with connection(path) as c:
            if binding(c)!=inventory_id:raise Error('inventory_identity_mismatch')
        return dict(initialized=False,schema_version='1.0.0')
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(str(path),os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    c=sqlite3.connect(str(path))
    try:
        c.execute('BEGIN IMMEDIATE')
        for sql in DDL:c.execute(sql)
        c.execute('INSERT INTO workflow_schema VALUES (?,?,?)',(1,CHECKSUM,inventory_id))
        c.execute(f'PRAGMA application_id={APPLICATION_ID}');c.execute('PRAGMA user_version=1');c.commit()
    except BaseException:c.rollback();raise
    finally:c.close()
    return dict(initialized=True,schema_version='1.0.0')


def binding(c):return c.execute('SELECT inventory_id FROM workflow_schema').fetchone()[0]


def _record(c,attempt_id):
    row=c.execute('''SELECT a.id,a.operation_id,a.retry_of,a.started_at,o.period_id,o.fixture_name,o.fixture_sha256,o.manifest_json,
        e.status,e.at,e.error_category,e.summary_json,e.reconciled FROM workflow_attempts a
        JOIN workflow_operations o ON o.id=a.operation_id JOIN workflow_events e ON e.attempt_id=a.id
        AND e.revision=(SELECT MAX(revision) FROM workflow_events WHERE attempt_id=a.id) WHERE a.id=?''',(attempt_id,)).fetchone()
    if row is None:raise Error('not_found')
    m=json.loads(row['manifest_json'])
    return dict(id=row['id'],operation_id=row['operation_id'],retry_of=row['retry_of'],period=m['period'],fixture_name=row['fixture_name'],
        fixture_version=m['fixture_version'],fixture_sha256=row['fixture_sha256'],fixture_batch_id=m['batch']['id'],
        observation_at=m['batch']['captured_at'],evaluation_at=m['evaluation_at'],status=row['status'],started_at=row['started_at'],
        finished_at=None if row['status']=='started' else row['at'],error_category=row['error_category'],
        summary=json.loads(row['summary_json']) if row['summary_json'] else None,reconciled=bool(row['reconciled']),schema_version='1.0.0',input_kind='synthetic_only')


def _append(c,attempt_id,status,at,*,error=None,summary=None,reconciled=False):
    old=c.execute('SELECT revision,status,at FROM workflow_events WHERE attempt_id=? ORDER BY revision DESC LIMIT 1',(attempt_id,)).fetchone()
    allowed={'started':('succeeded','failed','interrupted'),'interrupted':('succeeded','failed','interrupted'),'succeeded':(),'failed':()}
    if old and (status not in allowed[old['status']] or utc(at)<old['at']):raise Error('invalid_attempt_transition')
    if not old and status!='started':raise Error('invalid_attempt_transition')
    raw=json.dumps(summary,sort_keys=True,allow_nan=False) if summary is not None else None
    if raw and len(raw)>2000:raise Error('summary_too_large')
    c.execute('INSERT INTO workflow_events VALUES (?,?,?,?,?,?,?)',(attempt_id,old['revision']+1 if old else 0,status,utc(at),error,raw,int(reconciled)))


def listing(path,*,status=None,limit=20,offset=0):
    with connection(path) as c:
        sql='''FROM workflow_attempts a JOIN workflow_events e ON e.attempt_id=a.id
          AND e.revision=(SELECT MAX(revision) FROM workflow_events WHERE attempt_id=a.id)
          WHERE (? IS NULL OR e.status=?)'''
        total=c.execute('SELECT COUNT(*) '+sql,(status,status)).fetchone()[0]
        rows=c.execute('SELECT a.id '+sql+' ORDER BY a.started_at,a.id LIMIT ? OFFSET ?',(status,status,limit,offset)).fetchall()
        return dict(attempts=[_record(c,r[0]) for r in rows],total=total,limit=limit,offset=offset)


def detail(path,attempt_id):
    with connection(path) as c:return dict(attempt=_record(c,attempt_id))


def history(path, attempt_id, *, limit=20, offset=0):
    with connection(path) as c:
        attempt = _record(c, attempt_id)
        total = c.execute('SELECT COUNT(*) FROM workflow_events WHERE attempt_id=?', (attempt_id,)).fetchone()[0]
        rows = c.execute(
            'SELECT revision,status,at,error_category,reconciled FROM workflow_events '
            'WHERE attempt_id=? ORDER BY revision LIMIT ? OFFSET ?', (attempt_id, limit, offset),
        )
        events = [dict(row) | {'reconciled': bool(row['reconciled'])} for row in rows]
        return dict(attempt=attempt, events=events, total=total, limit=limit, offset=offset)


def summary(path):
    with connection(path) as c:
        counts={s:0 for s in STATUSES}
        for r in c.execute('SELECT status,COUNT(*) FROM workflow_events e WHERE revision=(SELECT MAX(revision) FROM workflow_events WHERE attempt_id=e.attempt_id) GROUP BY status'):counts[r[0]]=r[1]
        return dict(status_counts=counts,total=sum(counts.values()))


def latest_success(path):
    """Latest completed success in the actual local journal, if one exists."""
    with connection(path) as c:
        row = c.execute(
            "SELECT attempt_id, at FROM workflow_events WHERE status='succeeded' "
            "ORDER BY at DESC, attempt_id DESC LIMIT 1"
        ).fetchone()
        return dict(row) if row else None
