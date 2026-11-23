"""Explicit logical ISO weeks and server-owned fixture recipes. No scheduler."""
from datetime import date,datetime,timedelta
from zoneinfo import ZoneInfo
import re
from .synthetic_inventory import Batch,initial_batch,VERSION
from .weekly_schedule import _local_slot
from .weekly_contracts import WeeklyPolicy
from ..governance.permission_policy import utc
from ..governance.readiness import fingerprint

ZONE=ZoneInfo('Asia/Yerevan')
NAMES=('positive','complete-absence','partial','failed','duplicates','restore','temporary-error')
POLICY=dict(version=VERSION,stale_absences=2,archive_absences=3,minimum_age_days=7,require_new_evidence=True)


def period(value):
    if not isinstance(value,str) or not re.fullmatch(r'\d{4}-W\d{2}',value):raise ValueError('Invalid ISO period')
    year,week=int(value[:4]),int(value[-2:]);day=date.fromisocalendar(year,week,1)
    policy=WeeklyPolicy(version=VERSION,timezone='Asia/Yerevan',weekday=0,hour=0,minute=0)
    start=_local_slot(day,policy);end=_local_slot(day+timedelta(days=7),policy)
    return dict(id=value,iso_year=year,iso_week=week,timezone='Asia/Yerevan',start_at=start,end_at=end)


def fixture(name,logical_period):
    p=period(logical_period)
    if name not in NAMES:raise ValueError('Fixture not allowlisted')
    # Thursday noon local time; independent of when an attempt executes.
    day=datetime.fromisoformat(p['start_at']).astimezone(ZONE).date()+timedelta(days=3)
    capture=_local_slot(day,WeeklyPolicy(version=VERSION,timezone='Asia/Yerevan',weekday=3,hour=12,minute=0))
    observations=initial_batch().observations
    outcome='complete'
    if name in ('complete-absence','partial'):observations=tuple(o for o in observations if o.source_listing_id!='1')
    if name=='partial':outcome='partial'
    if name in ('failed','temporary-error'):observations=();outcome='failed' if name=='failed' else 'temporary_error'
    if name=='duplicates':observations=observations+(observations[0],)
    tag=fingerprint(dict(period=p,name=name,version=VERSION))
    batch=Batch(id='synthetic-weekly-batch-'+tag,operation_id='synthetic-weekly-observe-'+tag,captured_at=capture,
        evidence_reference='synthetic-weekly-evidence-'+tag,outcome=outcome,observations=observations)
    manifest=dict(schema_version=VERSION,input_kind='synthetic_only',fixture_name=name,fixture_version=VERSION,
        period=p,batch=batch.model_dump(mode='json'),evaluation_at=capture,policy=POLICY)
    return dict(manifest=manifest,fixture_sha256=fingerprint(manifest))


def validate_fixture(value):
    if not isinstance(value,dict) or set(value)!= {'manifest','fixture_sha256'}:raise ValueError('Invalid fixture')
    manifest=value['manifest']
    if not isinstance(manifest,dict):raise ValueError('Invalid fixture')
    expected=fixture(manifest.get('fixture_name'),manifest.get('period',{}).get('id'))
    if value!=expected:raise ValueError('Fixture provenance or version mismatch')
    Batch.model_validate_json(__import__('json').dumps(manifest['batch']))
    return expected
