"""Invented historical weekly captures and authority, entirely in memory."""
import json
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from .synthetic_preparation import candidate,register,proof,SOURCE
from .weekly_contracts import WeeklyJob,SourceSnapshot
from .preparation_contracts import AuthorizationContext,Candidate
from .weekly_orchestration import dependency_sha256,payload_sha256,WeeklyEngine
from ..governance.readiness import membership_sha256,manifest_sha256,fingerprint


class SyntheticAuthority:
    synthetic_only=True
    def __init__(self,contexts):self.contexts=deepcopy(contexts)
    def snapshot(self,at):
        contexts=deepcopy(self.contexts)
        for c in contexts:c['request']['evaluated_at']=at
        return contexts
    def adverse_event(self,kind='withdrawn',at='2026-11-03T06:00:00Z'):
        for c in self.contexts:
            old=deepcopy(c['manifest']);m=c['manifest']
            m['revision']+=1;m['previous_sha256']=manifest_sha256(old);c['previous_manifest']=old
            c['request']['grant_revision']=m['revision']
            if kind=='revoked':
                m['observation_events'].append(dict(id='synthetic-revocation-'+str(m['revision']),observation_id=m['observations'][0]['id'],
                    event_type='revoked',effective_at=at,recorded_at=at))
            else:
                m['permission_events'].append(dict(id='synthetic-withdrawal-'+str(m['revision']),grant_id='synthetic-grant-1',event_type=kind,
                    effective_at=at,recorded_at=at,replacement_grant_id=None))


class SyntheticSource:
    synthetic_only=True
    def __init__(self,snapshot):self.snapshot=deepcopy(snapshot);self.read_count=0;self.fail=False
    def read(self):
        self.read_count+=1
        if self.fail:raise ValueError('Invented source failure')
        return deepcopy(self.snapshot)


def fixture(week=1,*,small=False,variant='standard'):
    if variant not in ('standard','repeated','identity_conflict','usd','missing_floor'):raise ValueError('Unknown invented variant')
    if type(week) is not int or not 1<=week<=4:raise ValueError('Four invented weekly captures only')
    day=(datetime(2026,11,3,tzinfo=timezone.utc)+timedelta(days=7*(week-1))).strftime('%Y-%m-%d')
    at=day+'T06:00:00Z';capture=day+'T00:00:00Z';run='synthetic-week-run-'+str(week)
    prices={1:1000,2:3800,3:3900,4:4000,5:4100,6:4200,7:4300,8:12000}
    if week>1:
        prices.pop(3);prices.pop(4);prices[2]=4000;prices[9]=4100
    if small:prices={1:4000}
    rows=[]
    def row(listing,**kw):
        c=candidate(week*100+listing,listing=listing,area=50.,rent=prices.get(listing,4000)*50.,**kw)
        c['observed_at']=capture;c['member']['run_id']=run;c['authorization_context_id']='synthetic-week-context-'+str(week)
        return c
    rows=[row(n) for n in prices]
    if week>1 and not small:
        for n in (10,11):
            c=row(n,identity=False);c.update(area_sqm=55.,floor=2,total_floors=8);rows.append(c)
        for n in (12,13):
            c=row(n);c.update(area_sqm=80.,rooms=3,floor=4,total_floors=12,monthly_rent_amd=320000.,original_price='320000.0',property_evidence=proof(12,[12,13]));rows.append(c)
        c=row(14);c.update(monthly_rent_amd=None,original_price=None);rows.append(c)
        c=row(15);rows.extend([c,deepcopy(c)])
    if variant=='repeated':
        c=row(16);c.update(listing_id='synthetic:1',source_id='1',property_evidence=proof(1,[1]));rows.append(c)
    if variant=='identity_conflict' and week>1:next(c for c in rows if c['listing_id']=='synthetic:13')['area_sqm']=81.
    if variant=='usd':rows[1].update(monthly_rent_amd=190000.,original_currency='USD',original_price='500',fx_rate='380',fx_unit='1',fx_date=day,fx_source='synthetic-cba-evidence')
    if variant=='missing_floor':rows[0]['floor']=None
    batch=register(rows)
    batch.update(dataset_id='synthetic-week-dataset-'+str(week),prepared_at=at,window_end=capture)
    for context in batch['contexts']:
        context['manifest']['id']='synthetic-week-authority-'+str(week)
        context['source_binding']['manifest_id']=context['manifest']['id']
        context['manifest']['permissions'][0]['uses']=['public_api_collection','local_analytical_storage','statistical_analysis']
        context['request']['evaluated_at']=at
    context=batch['contexts'][0]
    snapshot=dict(schema_version='1.0.0',input_kind='synthetic_only',source_identity=SOURCE,run_id=run,captured_at=capture,
        coverage_id='synthetic-complete-source-coverage',coverage_version='1.0.0',coverage_evidence_id='synthetic-coverage-evidence-'+str(week),
        complete=True,outcome='available',candidates=deepcopy(batch['candidates']),removals=[])
    if week==2 and not small:snapshot['removals']=[dict(listing_id='synthetic:4',evidence_id='synthetic-source-removal-4',reason='synthetic_source_confirmed_removal')]
    job=dict(schema_version='1.0.0',input_kind='synthetic_only',id='synthetic-week-job-'+str(week),version='1.0.0',source_identity=SOURCE,
        run_id=run,cohort_id=context['request']['cohort_id'],source_membership_sha256=membership_sha256(context['request']['members']),
        source_payload_sha256=payload_sha256([Candidate.model_validate(c) for c in batch['candidates']]),
        source_snapshot_sha256=fingerprint(SourceSnapshot.model_validate_json(json.dumps(snapshot)).model_dump(mode='json')),dependency_sha256=dependency_sha256(AuthorizationContext.model_validate(context)),
        coverage_id=snapshot['coverage_id'],coverage_version='1.0.0',scheduled_at=at,execution_at=at,
        schedule=dict(version='1.0.0',timezone='Asia/Yerevan',weekday=1,hour=10,minute=0),preparation_rules_version='1.0.0',
        analytics=dict(statistics_version=1,outlier_version=1,risk_version=1,minimum_index_records=3,minimum_peers=5,score_threshold=3.5),
        retirement=dict(version='1.0.0',minimum_complete_absences=2,require_complete_authorized_coverage=True),review_policy_version='1.0.0',preparation_template=batch)
    job=WeeklyJob.model_validate(job)
    return job,SyntheticSource(SourceSnapshot.model_validate_json(json.dumps(snapshot)).model_dump(mode='json')),SyntheticAuthority(batch['contexts'])


def preview():
    engine=WeeklyEngine();first,source,authority=fixture();results=[]
    results.append(engine.run(first,source,authority))
    if results[-1]['outcome']!='committed':return dict(results=results,audit=engine.audit())
    review=engine.state.reviews[0]
    engine.review_action(review.item.id,'acknowledge',actor_id='synthetic-reviewer',decided_at=first.execution_at)
    engine.review_action(review.item.id,'resolve',actor_id='synthetic-reviewer',decided_at=first.execution_at)
    results.append(engine.run(first,source,authority))
    second,source2,authority2=fixture(2)
    results.append(engine.run(second,source2,authority2,fail_at='commit'))
    results.append(engine.run(second,source2,authority2))
    third,source3,authority3=fixture(3)
    results.append(engine.run(third,source3,authority3))
    authority3.adverse_event(at=third.execution_at)
    results.append(engine.run(third,source3,authority3))
    control=engine.invalidate_authorization(third,authority3)
    return dict(schema_version='1.0.0',input_kind='synthetic_only',results=results,withdrawal_control=control,audit=engine.audit(),
        operational_authorization=False,real_data_eligible=False,coordinate_valuation_enabled=False)
