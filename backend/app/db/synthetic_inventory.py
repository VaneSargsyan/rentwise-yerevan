"""Separate append-only synthetic inventory journal, never a listing database."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
import re
from pathlib import Path
import sqlite3
from .permission_repository import database_path, DB_PATH
from .synthetic_reviews import ReviewStoreError
from ..datasets.synthetic_inventory import Batch, SOURCE, VERSION, STATUSES, listing_key, initial_batch, advance, cleanup_target
from ..governance.permission_policy import utc
from ..governance.readiness import fingerprint

DEFAULT_PATH=Path(__file__).resolve().parents[3]/'data/research/synthetic_inventory.sqlite3'
APPLICATION_ID=0x5253494e
DDL=[
 'CREATE TABLE inventory_schema (version INTEGER PRIMARY KEY CHECK(version=1), checksum TEXT NOT NULL)',
 "CREATE TABLE inventory_listings (id TEXT PRIMARY KEY, source TEXT NOT NULL CHECK(source='synthetic-inventory-demo'), source_id TEXT NOT NULL, UNIQUE(source,source_id))",
 'CREATE TABLE inventory_batches (id TEXT PRIMARY KEY, captured_at TEXT NOT NULL UNIQUE, sha256 TEXT NOT NULL, payload TEXT NOT NULL)',
 'CREATE TABLE inventory_operations (id TEXT PRIMARY KEY, sha256 TEXT NOT NULL, result TEXT NOT NULL)',
 "CREATE TABLE inventory_events (id TEXT PRIMARY KEY, listing_id TEXT NOT NULL REFERENCES inventory_listings(id), revision INTEGER NOT NULL CHECK(revision>=0), previous_status TEXT CHECK(previous_status IN ('active','temporarily_unavailable','stale_candidate','archived')), new_status TEXT NOT NULL CHECK(new_status IN ('active','temporarily_unavailable','stale_candidate','archived')), reason TEXT NOT NULL, occurred_at TEXT NOT NULL, evidence_reference TEXT NOT NULL, operation_id TEXT NOT NULL, state_json TEXT NOT NULL, UNIQUE(listing_id,revision))",
]
for table in ('inventory_schema','inventory_listings','inventory_batches','inventory_operations','inventory_events'):
    for op in ('UPDATE','DELETE'):
        DDL.append(f"CREATE TRIGGER immutable_{table}_{op.lower()} BEFORE {op} ON {table} BEGIN SELECT RAISE(ABORT,'append_only'); END")
CHECKSUM=fingerprint(DDL)
Error=ReviewStoreError


def _path(value,existing=True):
    if value is None:raise Error('inventory_unavailable')
    path=Path(value).expanduser().resolve()
    if not(path.name=='synthetic_inventory.sqlite3' or path.name.startswith('synthetic-inventory-') and path.suffix=='.sqlite3'):raise Error('inventory_unavailable')
    for target in [DB_PATH]+[Path(os.environ[k]) for k in ('RENTWISE_STAGE_DB','RENTWISE_REPLAY_DB') if os.environ.get(k)]:
        if path==target.expanduser().resolve():raise Error('inventory_unavailable')
    if path.exists():
        try:return database_path(path,write=True)
        except (ValueError,OSError):raise Error('inventory_unavailable') from None
    if existing:raise Error('inventory_unavailable')
    return path


def _verify(c):
    if c.execute('PRAGMA application_id').fetchone()[0]!=APPLICATION_ID or c.execute('PRAGMA user_version').fetchone()[0]!=1:raise Error('inventory_unavailable')
    expected={(sql.split()[1].lower(),sql.split()[2]):' '.join(sql.split()) for sql in DDL}
    actual={(r[0],r[1]):' '.join(r[2].split()) for r in c.execute("SELECT type,name,sql FROM sqlite_master WHERE type IN ('table','trigger','view') AND name NOT LIKE 'sqlite_%'")}
    if actual!=expected or [tuple(r) for r in c.execute('SELECT version,checksum FROM inventory_schema')]!=[(1,CHECKSUM)]:raise Error('inventory_unavailable')


@contextmanager
def connection(path,write=False):
    path=_path(path);c=sqlite3.connect(path.as_uri()+('?mode=rw' if write else '?mode=ro'),uri=True,timeout=5);c.row_factory=sqlite3.Row
    try:
        c.execute('PRAGMA foreign_keys=ON')
        if not write:c.execute('PRAGMA query_only=ON')
        c.execute('BEGIN IMMEDIATE' if write else 'BEGIN');_verify(c)
        yield c
        if write:c.commit()
    except BaseException:c.rollback();raise
    finally:c.close()


def initialize(path):
    path=_path(path,False)
    if path.exists():
        with connection(path):return dict(initialized=False,schema_version=VERSION)
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(str(path),os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    c=sqlite3.connect(str(path))
    try:
        c.execute('BEGIN IMMEDIATE')
        for sql in DDL:c.execute(sql)
        c.execute('INSERT INTO inventory_schema VALUES (?,?)',(1,CHECKSUM))
        c.execute(f'PRAGMA application_id={APPLICATION_ID}');c.execute('PRAGMA user_version=1');c.commit()
    except BaseException:c.rollback();raise
    finally:c.close()
    return dict(initialized=True,schema_version=VERSION)


def _json(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,allow_nan=False)


def _states(c):
    rows=c.execute('SELECT e.state_json FROM inventory_events e WHERE e.revision=(SELECT MAX(revision) FROM inventory_events WHERE listing_id=e.listing_id) ORDER BY e.listing_id').fetchall()
    return {s['id']:s for s in (json.loads(r[0]) for r in rows)}


def _append(c,previous,state,operation_id,reason,evidence,at):
    identity='synthetic-inventory-event-'+fingerprint(dict(operation=operation_id,listing=state['id']))
    c.execute('INSERT INTO inventory_events VALUES (?,?,?,?,?,?,?,?,?,?)',(identity,state['id'],state['revision'],previous['status'] if previous else None,state['status'],reason,at,evidence,operation_id,_json(state)))


def _operation(c,operation_id,sha):
    old=c.execute('SELECT sha256,result FROM inventory_operations WHERE id=?',(operation_id,)).fetchone()
    if old:
        if old[0]!=sha:raise Error('conflict')
        return dict(json.loads(old[1]),replayed=True)


@contextmanager
def _using(path,write,provided=None):
    # Trusted internal coordinator only; ordinary callers keep existing transactions.
    if provided is not None:
        yield provided
    else:
        with connection(path,write) as c:yield c


def apply_batch(path,value,*,at=None,_connection=None):
    batch=Batch.model_validate(value.model_dump() if isinstance(value,Batch) else value)
    now=utc(at or datetime.now(timezone.utc).isoformat());stamp=utc(batch.captured_at)
    if stamp>now:raise Error('future_observation')
    observations={o.source_listing_id:o for o in batch.observations}
    payload=batch.model_dump(mode='json',exclude={'expected_revisions'})
    payload['observations']=[observations[k].model_dump(mode='json') for k in sorted(observations)]
    payload['removals']=sorted(payload['removals'],key=lambda r:r['source_listing_id'])
    sha=fingerprint(payload)
    with _using(path,True,_connection) as c:
        old=_operation(c,batch.operation_id,sha)
        if old:return old
        if c.execute('SELECT 1 FROM inventory_batches WHERE id=?',(batch.id,)).fetchone():raise Error('conflict')
        last=c.execute('SELECT MAX(captured_at) FROM inventory_batches').fetchone()[0]
        if last and stamp<=last:raise Error('out_of_order_observation')
        previous=_states(c)
        if batch.expected_revisions!={k:s['revision'] for k,s in previous.items()}:raise Error('conflict')
        if any(now<s['updated_at'] for s in previous.values()):raise Error('out_of_order_observation')
        if batch.outcome!='complete' and any(listing_key(k) not in previous for k in observations):raise Error('insufficient_evidence')
        if any(listing_key(r.source_listing_id) not in previous for r in batch.removals):raise Error('unknown_removal')
        c.execute('INSERT INTO inventory_batches VALUES (?,?,?,?)',(batch.id,stamp,sha,_json(payload)))
        identities=set(previous)|{listing_key(k) for k in observations}
        by_key={listing_key(k):v for k,v in observations.items()}
        changes=[]
        for key in sorted(identities):
            before=previous.get(key);obs=by_key.get(key)
            state=advance(before,obs,batch,now=now)
            if before is None:c.execute('INSERT INTO inventory_listings VALUES (?,?,?)',(key,SOURCE,obs.source_listing_id))
            _append(c,before,state,batch.operation_id,state['last_reason'],state['last_evidence_reference'],now)
            changes.append(dict(listing_id=key,previous_status=before['status'] if before else None,new_status=state['status'],reason_code=state['last_reason']))
        result=dict(input_kind='synthetic_only',operation_id=batch.operation_id,batch_id=batch.id,observed=len(observations),duplicate_observations=len(batch.observations)-len(observations),records=len(identities),changes=changes,replayed=False)
        c.execute('INSERT INTO inventory_operations VALUES (?,?,?)',(batch.operation_id,sha,_json(result)))
        return result


def seed(path):
    batch=initial_batch();return apply_batch(path,batch,at=batch.captured_at)


def revisions(path):
    with connection(path) as c:return {k:s['revision'] for k,s in _states(c).items()}


def cleanup(path,*,at,operation_id=None,expected_revisions=None,dry_run=True,_connection=None):
    now=utc(at)
    if not dry_run and (not isinstance(operation_id,str) or not re.fullmatch(r'synthetic-[A-Za-z0-9_-]{1,100}',operation_id)):raise Error('invalid_operation')
    with _using(path,not dry_run,_connection) as c:
        sha=fingerprint(dict(kind='cleanup',at=now))
        if not dry_run:
            old=_operation(c,operation_id,sha)
            if old:return old
        states=_states(c)
        if not dry_run and expected_revisions!={k:s['revision'] for k,s in states.items()}:raise Error('conflict')
        if any(now<s['updated_at'] or now<s['last_evidence_at'] for s in states.values()):raise Error('out_of_order_cleanup')
        changes=[];retentions=[]
        for key,s in states.items():
            target=cleanup_target(s,at=now)
            if not target:
                reason=('already_archived' if s['status']=='archived' else 'unchanged_evidence' if s['last_cleanup_evidence']==s['last_batch_id'] else 'minimum_age_not_met' if s['status']=='stale_candidate' and len(s['absence_dates'])>=3 else 'insufficient_qualifying_absences')
                retentions.append(dict(listing_id=key,status=s['status'],reason_code=reason,qualifying_absences=len(s['absence_dates'])))
                continue
            status,reason=target
            changes.append(dict(listing_id=key,previous_status=s['status'],new_status=status,reason_code=reason))
            if not dry_run:
                updated=dict(s,status=status,last_reason=reason,updated_at=now,revision=s['revision']+1,last_cleanup_evidence=s['last_batch_id'])
                _append(c,s,updated,operation_id,reason,s['last_evidence_reference'],now)
        result=dict(input_kind='synthetic_only',dry_run=dry_run,evaluated_at=now,changes=changes,retained=len(states)-len(changes),retentions=retentions,replayed=False)
        if not dry_run:c.execute('INSERT INTO inventory_operations VALUES (?,?,?)',(operation_id,sha,_json(result)))
        return result


def _event(row):return {k:row[k] for k in ('id','listing_id','revision','previous_status','new_status','reason','occurred_at','evidence_reference','operation_id')}


def listing(path,*,status=None,limit=20,offset=0):
    with connection(path) as c:
        rows=[s for s in _states(c).values() if status is None or s['status']==status]
        return dict(listings=rows[offset:offset+limit],total=len(rows),limit=limit,offset=offset)


def detail(path,identity):
    with connection(path) as c:
        row=c.execute('SELECT state_json FROM inventory_events WHERE listing_id=? ORDER BY revision DESC LIMIT 1',(identity,)).fetchone()
        if not row:raise Error('not_found')
        return dict(listing=json.loads(row[0]))


def history(path,identity,*,limit=20,offset=0):
    with connection(path) as c:
        total=c.execute('SELECT COUNT(*) FROM inventory_events WHERE listing_id=?',(identity,)).fetchone()[0]
        if not total:raise Error('not_found')
        rows=c.execute('SELECT * FROM inventory_events WHERE listing_id=? ORDER BY revision LIMIT ? OFFSET ?',(identity,limit,offset)).fetchall()
        return dict(listing_id=identity,events=[_event(r) for r in rows],total=total,limit=limit,offset=offset)
