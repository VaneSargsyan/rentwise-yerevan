"""Offline synthetic observation contracts and conservative lifecycle policy v1."""
from datetime import datetime, timedelta
from typing import Annotated, Literal
from pydantic import Field, model_validator
from .preparation_contracts import ListingKey
from .weekly_contracts import RetirementPolicy
from ..api.synthetic_schemas import StrictSchema
from ..governance.permission_policy import utc
from ..governance.readiness import fingerprint
from ..ingestion.districts import DISTRICTS
from ..analytics.synthetic_risk import fixture

SOURCE='synthetic-inventory-demo'
VERSION='1.0.0'
STATUSES=('active','temporarily_unavailable','stale_candidate','archived')
POLICY=RetirementPolicy(version=VERSION,minimum_complete_absences=3,require_complete_authorized_coverage=True)
SOURCE_ID=Annotated[str,Field(pattern=r'^[1-9][0-9]{0,15}$')]
TOKEN=Annotated[str,Field(pattern=r'^synthetic-[a-zA-Z0-9_-]{1,100}$')]
Number=Annotated[float,Field(gt=0,allow_inf_nan=False)]


def listing_key(source_id):
    key=ListingKey(source_identity=SOURCE,listing_id='synthetic:'+source_id)
    return 'synthetic-inventory-'+fingerprint(key)


class Observation(StrictSchema):
    source: Literal['synthetic']='synthetic'
    source_identity: Literal['synthetic-inventory-demo']=SOURCE
    source_listing_id: SOURCE_ID
    district: str
    monthly_rent_amd: Number
    area_sqm: Number
    availability: Literal['available','temporarily_unavailable']='available'

    @model_validator(mode='after')
    def district_check(self):
        if self.district not in DISTRICTS.values():raise ValueError('Unsupported district')
        return self


class Removal(StrictSchema):
    source_listing_id: SOURCE_ID
    evidence_reference: TOKEN
    reason: Literal['explicit_synthetic_removal']='explicit_synthetic_removal'


class Batch(StrictSchema):
    schema_version: Literal['1.0.0']=VERSION
    input_kind: Literal['synthetic_only']='synthetic_only'
    source_identity: Literal['synthetic-inventory-demo']=SOURCE
    coverage_id: Literal['synthetic-inventory-all']='synthetic-inventory-all'
    coverage_version: Literal['1.0.0']=VERSION
    id: TOKEN
    operation_id: TOKEN
    captured_at: str
    evidence_reference: TOKEN
    outcome: Literal['complete','partial','failed','temporary_error']
    observations: tuple[Observation,...]=Field(max_length=50)
    removals: tuple[Removal,...]=Field(default=(),max_length=50)
    expected_revisions: dict[str,Annotated[int,Field(ge=0)]]=Field(default_factory=dict,max_length=1000)

    @model_validator(mode='after')
    def evidence_check(self):
        utc(self.captured_at)
        if self.outcome in ('failed','temporary_error') and (self.observations or self.removals):raise ValueError('Failed run cannot supply observations')
        if self.removals and self.outcome!='complete':raise ValueError('Removal requires complete evidence')
        seen={}
        for obs in self.observations:
            raw=obs.model_dump(mode='json')
            if obs.source_listing_id in seen and seen[obs.source_listing_id]!=raw:raise ValueError('Conflicting duplicate observation')
            seen[obs.source_listing_id]=raw
        removals=[r.source_listing_id for r in self.removals]
        if len(set(removals))!=len(removals) or set(removals)&set(seen):raise ValueError('Conflicting removal')
        return self


def initial_batch():
    rows=fixture().to_dict('records')[:3]
    return Batch(id='synthetic-inventory-seed-v1',operation_id='synthetic-inventory-seed-v1',
        captured_at='2026-11-01T12:00:00Z',evidence_reference='synthetic-inventory-seed-evidence',outcome='complete',
        observations=tuple(Observation(source_listing_id=str(i),district=row['district'],
            monthly_rent_amd=float(row['monthly_rent_amd']),area_sqm=float(row['area_sqm'])) for i,row in enumerate(rows,1)))


def advance(previous,observation,batch,*,now):
    """One immutable state revision per accepted batch; absence is not removal proof."""
    state=dict(previous) if previous else {}
    stamp=utc(batch.captured_at);at=utc(now);evidence=batch.evidence_reference
    if observation:
        strong=batch.outcome=='complete'
        target='active' if observation.availability=='available' else 'temporarily_unavailable'
        if previous and previous['status']=='archived' and not (strong and target=='active'):
            target='archived';reason='insufficient_restoration_evidence'
        else:reason='listing_restored' if previous and previous['status']=='archived' else 'listing_observed' if target=='active' else 'explicit_temporary_unavailability'
        key=listing_key(observation.source_listing_id)
        state.update(id=key,source='synthetic',source_identity=SOURCE,source_listing_id=observation.source_listing_id,
            input_kind='synthetic_only',district=observation.district,monthly_rent_amd=observation.monthly_rent_amd,
            area_sqm=observation.area_sqm,original_currency='AMD',original_amount=observation.monthly_rent_amd,
            status=target,created_at=previous['created_at'] if previous else at,last_seen_at=stamp,
            last_successful_observation_id='synthetic-observation-'+fingerprint(dict(batch=batch.id,key=key)),
            last_successful_batch_id=batch.id,material_sha256=fingerprint(observation),absence_dates=[],
            explicit_removal=False,last_cleanup_evidence=None)
    else:
        if not previous:raise ValueError('Unknown observation target')
        removal=next((r for r in batch.removals if r.source_listing_id==previous['source_listing_id']),None)
        if batch.outcome=='complete':
            dates=list(previous['absence_dates']);day=stamp[:10]
            if not dates or day>dates[-1]:dates.append(day)
            state['absence_dates']=dates
            state['explicit_removal']=bool(removal) or previous['explicit_removal']
            if removal:evidence=removal.evidence_reference
            reason='explicit_synthetic_removal' if removal else 'complete_snapshot_absence'
        else:
            state.update(absence_dates=[],explicit_removal=False)
            reason={'partial':'partial_snapshot_no_retirement','failed':'failed_snapshot_no_retirement','temporary_error':'temporary_error_no_retirement'}[batch.outcome]
    state.update(updated_at=at,last_evidence_at=stamp,last_batch_id=batch.id,
        last_evidence_reference=evidence,revision=(previous['revision']+1 if previous else 0),
        last_reason=reason,policy_version=VERSION)
    return state


def cleanup_target(state,*,at):
    if state['last_cleanup_evidence']==state['last_batch_id']:return None
    count=len(state['absence_dates']);status=state['status']
    if status in ('active','temporarily_unavailable') and (count>=2 or state['explicit_removal']):
        return 'stale_candidate','repeated_complete_absence' if count>=2 else 'explicit_removal_requires_review'
    if status=='stale_candidate' and count>=POLICY.minimum_complete_absences and datetime.fromisoformat(utc(at))>=datetime.fromisoformat(utc(state['last_seen_at']))+timedelta(days=7):
        return 'archived','qualified_absences_and_minimum_age'
    return None
