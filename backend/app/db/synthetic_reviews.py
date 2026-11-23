"""Dedicated synthetic SQLite event journal. Never opens legacy listing storage."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3

from .permission_repository import database_path
from ..datasets.synthetic_review_queue import seed_candidates, TRANSITIONS, ACTOR
from ..datasets.weekly_contracts import ReviewItem, ReviewEntry, ReviewDecision
from ..datasets.review_lifecycle import reviewer_action
from ..governance.permission_policy import utc
from ..governance.readiness import fingerprint

ROOT=Path(__file__).resolve().parents[3]
DEFAULT_PATH=ROOT/'data/research/synthetic_review_queue.sqlite3'
APPLICATION_ID=0x52535251
VERSION=1
DDL=[
 "CREATE TABLE review_schema (version INTEGER PRIMARY KEY CHECK(version=1), checksum TEXT NOT NULL)",
 "CREATE TABLE reviews (id TEXT PRIMARY KEY CHECK(id LIKE 'synthetic-review-%'), listing_id TEXT NOT NULL UNIQUE CHECK(listing_id LIKE 'synthetic:%'), source TEXT NOT NULL CHECK(source='synthetic'), district TEXT NOT NULL, payload_json TEXT NOT NULL)",
 "CREATE TABLE review_events (id TEXT PRIMARY KEY, review_id TEXT NOT NULL REFERENCES reviews(id), revision INTEGER NOT NULL CHECK(revision>=0), previous_status TEXT CHECK(previous_status IN ('pending','under_review','reviewed','dismissed')), new_status TEXT NOT NULL CHECK(new_status IN ('pending','under_review','reviewed','dismissed')), occurred_at TEXT NOT NULL, actor_id TEXT NOT NULL CHECK(actor_id IN ('synthetic-review-seed','synthetic-local-demo-reviewer')), note TEXT, event_type TEXT NOT NULL CHECK(event_type IN ('created','status_change')), request_id TEXT NOT NULL UNIQUE, request_sha256 TEXT NOT NULL, legacy_decision_json TEXT, UNIQUE(review_id,revision))",
]
for table in ('review_schema','reviews','review_events'):
    for operation in ('UPDATE','DELETE'):
        DDL.append(f"CREATE TRIGGER immutable_{table}_{operation.lower()} BEFORE {operation} ON {table} BEGIN SELECT RAISE(ABORT,'append_only'); END")
CHECKSUM=fingerprint(DDL)


class ReviewStoreError(ValueError):
    def __init__(self,code):self.code=code;super().__init__(code)


def _path(value,*,existing=True):
    if value is None:raise ReviewStoreError('review_store_unavailable')
    path=Path(value).expanduser().resolve()
    if not (path.name=='synthetic_review_queue.sqlite3' or
            path.name.startswith('synthetic-review-') and path.suffix=='.sqlite3'):
        raise ReviewStoreError('review_store_unavailable')
    if path.exists():
        # Reuse production/staging/replay alias/same-inode protection.
        try:path=database_path(path,write=True)
        except (ValueError,OSError):raise ReviewStoreError('review_store_unavailable') from None
    elif existing:raise ReviewStoreError('review_store_unavailable')
    return path


def _verify(c):
    if c.execute('PRAGMA application_id').fetchone()[0]!=APPLICATION_ID or c.execute('PRAGMA user_version').fetchone()[0]!=VERSION:
        raise ReviewStoreError('review_store_unavailable')
    expected={}
    for sql in DDL:
        parts=sql.split();expected[(parts[1].lower(),parts[2])]=' '.join(sql.split())
    actual={(r[0],r[1]):' '.join(r[2].split()) for r in c.execute(
        "SELECT type,name,sql FROM sqlite_master WHERE type IN ('table','trigger','view') AND name NOT LIKE 'sqlite_%'")}
    if actual!=expected or [tuple(r) for r in c.execute('SELECT version,checksum FROM review_schema')]!=[(VERSION,CHECKSUM)]:
        raise ReviewStoreError('review_store_unavailable')


@contextmanager
def connection(path,*,write=False):
    resolved=_path(path)
    c=sqlite3.connect(resolved.as_uri()+('?mode=rw' if write else '?mode=ro'),uri=True,timeout=5)
    c.row_factory=sqlite3.Row
    try:
        c.execute('PRAGMA foreign_keys=ON')
        if not write:c.execute('PRAGMA query_only=ON')
        c.execute('BEGIN IMMEDIATE' if write else 'BEGIN');_verify(c)
        yield c
        if write:c.commit()
    except BaseException:
        c.rollback();raise
    finally:c.close()


def initialize(path):
    resolved=_path(path,existing=False)
    if resolved.exists():
        with connection(resolved):return dict(schema_version=VERSION,initialized=False)
    resolved.parent.mkdir(parents=True,exist_ok=True)
    # Never migrate/replace an existing unrelated database or follow a racing alias.
    fd=os.open(str(resolved),os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    c=sqlite3.connect(str(resolved))
    try:
        c.execute('BEGIN IMMEDIATE')
        for sql in DDL:c.execute(sql)
        c.execute('INSERT INTO review_schema VALUES (?,?)',(VERSION,CHECKSUM))
        c.execute(f'PRAGMA application_id={APPLICATION_ID}');c.execute(f'PRAGMA user_version={VERSION}')
        c.commit()
    except BaseException:c.rollback();raise
    finally:c.close()
    return dict(schema_version=VERSION,initialized=True)


def _insert_event(c,values):
    c.execute('INSERT INTO review_events VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',values)


def seed(path):
    candidates=seed_candidates();added=0
    with connection(path,write=True) as c:
        for payload in candidates:
            item=ReviewItem.model_validate_json(json.dumps(payload['item']))
            e=item.evidence
            if (payload['source']!='synthetic' or payload['input_kind']!='synthetic_only' or len(item.listing_ids)!=1
                or payload['listing_id']!=item.listing_ids[0] or e.classification not in ('unusually_high','unusually_low')
                or e.reference_count<5 or e.peer_mad<=0 or e.score is None or abs(e.score)<=3.5):
                raise ReviewStoreError('invalid_request')
            raw=json.dumps(payload,sort_keys=True,ensure_ascii=False,allow_nan=False)
            old=c.execute('SELECT payload_json FROM reviews WHERE listing_id=?',(payload['listing_id'],)).fetchone()
            if old:
                if old[0]!=raw:raise ReviewStoreError('conflict')
                continue
            c.execute('INSERT INTO reviews VALUES (?,?,?,?,?)',(item.id,payload['listing_id'],'synthetic',payload['district'],raw))
            identifier='synthetic-event-'+fingerprint(dict(review=item.id,created=item.created_at))
            _insert_event(c,(identifier,item.id,0,None,'pending',item.created_at,'synthetic-review-seed',None,
                'created','seed-'+item.id,fingerprint(payload),None))
            added+=1
    return dict(input_kind='synthetic_only',eligible=len(candidates),added=added,existing=len(candidates)-added,
                operational_authorization=False)


def _event(row):
    return {key:row[key] for key in ('id','review_id','previous_status','new_status','revision','occurred_at','actor_id','note','event_type')}


def _record(c,identity):
    base=c.execute('SELECT payload_json FROM reviews WHERE id=?',(identity,)).fetchone()
    if not base:raise ReviewStoreError('not_found')
    data=json.loads(base[0]);item=data['item']
    latest=c.execute('SELECT * FROM review_events WHERE review_id=? ORDER BY revision DESC LIMIT 1',(identity,)).fetchone()
    if latest is None:raise ReviewStoreError('review_store_unavailable')
    return dict(id=identity,listing_id=data['listing_id'],observation_id=item['observation_ids'][0],run_id=item['run_id'],
        source='synthetic',input_kind='synthetic_only',district=data['district'],monthly_rent_amd=data['monthly_rent_amd'],
        area_sqm=data['area_sqm'],monthly_rent_per_sqm_amd=data['monthly_rent_per_sqm_amd'],
        currency_provenance=data['currency_provenance'],comparison_scope=data['comparison_scope'],
        explanation_code=data['explanation_code'],explanation=data['explanation'],indicator_category='statistical_price_anomaly',
        fraud_related_evidence_assessed=False,evidence=item['evidence'],detection_method_version=data['detection_method_version'],
        status=latest['new_status'],revision=latest['revision'],created_at=item['created_at'],updated_at=latest['occurred_at'],
        reviewer_id=latest['actor_id'],note=latest['note'])


def _bundle(c,identity):
    record=_record(c,identity)
    rows=c.execute('SELECT * FROM review_events WHERE review_id=? ORDER BY revision LIMIT 50',(identity,)).fetchall()
    total=c.execute('SELECT COUNT(*) FROM review_events WHERE review_id=?',(identity,)).fetchone()[0]
    return dict(review=record,history=[_event(row) for row in rows],history_total=total)


def detail(path,identity):
    with connection(path) as c:return _bundle(c,identity)


def listing(path,*,status=None,district=None,limit=20,offset=0):
    with connection(path) as c:
        sql="""FROM reviews r JOIN review_events e ON e.review_id=r.id
            AND e.revision=(SELECT MAX(revision) FROM review_events WHERE review_id=r.id)
            WHERE (? IS NULL OR e.new_status=?) AND (? IS NULL OR r.district=?)"""
        values=(status,status,district,district)
        total=c.execute('SELECT COUNT(*) '+sql,values).fetchone()[0]
        rows=c.execute('SELECT r.id '+sql+' ORDER BY r.id LIMIT ? OFFSET ?',values+(limit,offset)).fetchall()
        return dict(reviews=[_record(c,r[0]) for r in rows],total=total,limit=limit,offset=offset)


def history(path,identity,*,limit=20,offset=0):
    with connection(path) as c:
        _record(c,identity)
        total=c.execute('SELECT COUNT(*) FROM review_events WHERE review_id=?',(identity,)).fetchone()[0]
        rows=c.execute('SELECT * FROM review_events WHERE review_id=? ORDER BY revision LIMIT ? OFFSET ?',(identity,limit,offset)).fetchall()
        return dict(review_id=identity,events=[_event(r) for r in rows],total=total,limit=limit,offset=offset)


def update(path,identity,patch,*,at=None):
    # Shared strict body validation also protects direct, non-HTTP callers.
    from ..api.review_schemas import ReviewPatch
    patch=ReviewPatch.model_validate(patch.model_dump() if type(patch) is ReviewPatch else patch)
    timestamp=utc(at if at is not None else datetime.now(timezone.utc).isoformat())
    sha=fingerprint(dict(review_id=identity,patch=patch))
    with connection(path,write=True) as c:
        current=_record(c,identity)
        previous=c.execute('SELECT * FROM review_events WHERE request_id=?',(patch.request_id,)).fetchone()
        if previous:
            if previous['request_sha256']!=sha:raise ReviewStoreError('conflict')
            return dict(**_bundle(c,identity),event=_event(previous),replayed=True)
        if current['revision']!=patch.expected_revision or patch.status not in TRANSITIONS[current['status']]:
            raise ReviewStoreError('conflict')
        if timestamp<utc(current['updated_at']):raise ReviewStoreError('conflict')
        raw=c.execute('SELECT payload_json FROM reviews WHERE id=?',(identity,)).fetchone()[0]
        item=ReviewItem.model_validate_json(json.dumps(json.loads(raw)['item']))
        old=c.execute('SELECT legacy_decision_json FROM review_events WHERE review_id=? AND revision>0 ORDER BY revision',(identity,)).fetchall()
        entry=ReviewEntry(item=item,history=tuple(ReviewDecision.model_validate_json(r[0]) for r in old))
        action='acknowledge' if patch.status=='under_review' else 'resolve'
        decision=reviewer_action((entry,),identity,action,actor_id=ACTOR,decided_at=timestamp)[0].history[-1]
        event_id='synthetic-event-'+fingerprint(dict(request_id=patch.request_id,review_id=identity))
        _insert_event(c,(event_id,identity,current['revision']+1,current['status'],patch.status,timestamp,ACTOR,
                        patch.note,'status_change',patch.request_id,sha,decision.model_dump_json()))
        row=c.execute('SELECT * FROM review_events WHERE id=?',(event_id,)).fetchone()
        return dict(**_bundle(c,identity),event=_event(row),replayed=False)
