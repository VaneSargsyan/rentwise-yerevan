"""Offline synthetic dependency consistency only; never an operational authorization."""
import hashlib
import json
from pydantic import ValidationError

from .readiness_manifest import Manifest, Member, COLLECTIONS
from .permission_policy import utc

VERSION = '1.0.0'
USES = ('public_api_collection','local_analytical_storage','statistical_analysis','ml_training','public_prediction_serving')
PRIORITY = ('withdrawn','expired','denied','stale_dependency','unsupported_geography','insufficient_evidence','eligible')


def canonical(value):
    """Collections are logical sets, never an order-dependent choice of winner."""
    if hasattr(value,'model_dump'):
        value=value.model_dump()
    if isinstance(value,dict):
        return {k:canonical(v) for k,v in sorted(value.items())}
    if isinstance(value,list):
        return sorted((canonical(v) for v in value),key=lambda v:json.dumps(v,sort_keys=True,separators=(',',':')))
    return value


def fingerprint(value):
    return hashlib.sha256(json.dumps(canonical(value),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def membership_sha256(members):
    return fingerprint([Member.model_validate(m).model_dump() for m in members])


def _state(findings):
    return next(s for s in PRIORITY if s in {f['state'] for f in findings}) if findings else 'eligible'


def _parse(value):
    # Revalidate instances too: nested Python containers are not trusted/frozen.
    return Manifest.model_validate(value.model_dump() if isinstance(value,Manifest) else value)


def manifest_sha256(value):
    return fingerprint(_parse(value))


def evaluate_readiness(value, *, evaluated_at, purpose='public_prediction_serving',
                       cohort_id='synthetic-cohort-1',model_id='synthetic-model-1',
                       coordinate_based=True,previous_manifest=None):
    """Pure report, with independent use rights and conservative downstream dependencies.

    Eligible means internally consistent INVENTED evidence only. No real grant,
    coordinate verification, training result or authorization is authenticated.
    """
    from .readiness_manifest import Identity
    from pydantic import TypeAdapter
    try:
        at=utc(evaluated_at)
        if purpose not in USES or type(coordinate_based) is not bool:
            raise ValueError()
        TypeAdapter(Identity).validate_python(cohort_id,strict=True)
        TypeAdapter(Identity).validate_python(model_id,strict=True)
    except (ValueError,TypeError):
        return _refusal('invalid_evaluation_context')
    try:
        manifest=_parse(value)
        previous=_parse(previous_manifest) if previous_manifest is not None else None
    except (ValidationError,ValueError,TypeError):
        return _refusal('manifest_schema_invalid')
    tables={name:{r.id:r for r in getattr(manifest,name)} for name in COLLECTIONS}
    ids=[r.id for name in COLLECTIONS for r in getattr(manifest,name)]
    if len(ids)!=len(set(ids)):
        return _refusal('ambiguous_dependency_identity')
    if previous:
        if (manifest.id!=previous.id or manifest.revision!=previous.revision+1
                or manifest.previous_sha256!=fingerprint(previous)):
            return _refusal('invalid_history_link')
        for name in COLLECTIONS:
            for old in getattr(previous,name):
                if old.id not in tables[name] or canonical(old)!=canonical(tables[name][old.id]):
                    return _refusal('append_only_history_changed')
    elif manifest.revision!=1 or manifest.previous_sha256 is not None:
        return _refusal('history_predecessor_required','insufficient_evidence')
    for event in manifest.permission_events:
        if (event.grant_id not in tables['permissions'] or
            (event.event_type=='superseded') != (event.replacement_grant_id is not None) or
            (event.replacement_grant_id is not None and (event.replacement_grant_id not in tables['permissions'] or event.replacement_grant_id==event.grant_id))):
            return _refusal('invalid_permission_event')
    if any(e.observation_id not in tables['observations'] for e in manifest.observation_events):
        return _refusal('invalid_observation_event')
    nodes={}
    def node(key,kind,identity,findings,dependencies=()):
        all_findings=list(findings)
        for dependency in dependencies:
            all_findings.extend(nodes[dependency]['findings'])
        unique={json.dumps(f,sort_keys=True):f for f in all_findings}
        entry=dict(key=key,kind=kind,id=identity,state=_state(all_findings),
            findings=[unique[k] for k in sorted(unique)],depends_on=sorted(dependencies))
        entry['reason_codes']=sorted({f['reason_code'] for f in all_findings})
        nodes[key]=entry
        return key
    def finding(state,code):
        return dict(state=state,reason_code=code)
    def evidence(eid,kind,when):
        e=tables['evidence'].get(eid)
        if not e:
            return [finding('insufficient_evidence','missing_'+kind+'_evidence')]
        if e.kind!=kind or e.review!='synthetic_reviewed':
            return [finding('denied','incompatible_'+kind+'_evidence')]
        if e.recorded_at>when:
            return [finding('stale_dependency','evidence_not_available_at_decision')]
        return []
    cohort=tables['cohorts'].get(cohort_id)
    run=tables['runs'].get(cohort.run_id) if cohort else None
    # Each purpose is independently evaluated. A later purpose never supplies an
    # earlier missing right. No mapping of presentation to public serving exists.
    for use in USES:
        candidates=[]
        for grant in sorted(manifest.permissions,key=lambda r:r.id):
            if use not in grant.uses:
                continue
            f=evidence(grant.evidence_id,'permission',grant.decided_at)
            if len(grant.uses)!=len(set(grant.uses)) or grant.coverage_end<grant.coverage_start or grant.expires_at<=grant.effective_at:
                f.append(finding('denied','invalid_permission_bounds_or_scope'))
            if grant.decided_at>at or grant.effective_at>at:
                f.append(finding('stale_dependency','permission_not_yet_effective'))
            if grant.outcome!='allowed':
                f.append(finding('denied','permission_decision_denied'))
            if at>=grant.expires_at:
                f.append(finding('expired','permission_expired'))
            if run and not grant.coverage_start<=run.observed_at<=grant.coverage_end:
                f.append(finding('denied','outside_observation_coverage'))
            for event in manifest.permission_events:
                if event.grant_id==grant.id:
                    if event.recorded_at<grant.decided_at:
                        f.append(finding('denied','inconsistent_permission_event_time'))
                    # All known effective events apply, even if recorded later.
                    if event.effective_at<=at:
                        f.append(finding('withdrawn' if event.event_type=='withdrawn' else 'stale_dependency',
                                         'permission_'+event.event_type))
            candidates.append((grant,f))
        valid=[g for g,f in candidates if not f]
        findings=[]
        if len(valid)>1:
            findings=[finding('denied','ambiguous_permission_grants')]
        elif not valid:
            findings=[f for _,fs in candidates for f in fs] or [finding('insufficient_evidence','missing_permission_for_'+use)]
        # A selected cohort's original grant is not silently replaced by a new one.
        permission_id=valid[0].id if len(valid)==1 else None
        node('permission:'+use,'permission',permission_id,findings)
    run_findings=[]
    if not run:
        run_findings.append(finding('insufficient_evidence','missing_completed_run'))
    elif run.status!='completed' or not run.started_at<=run.completed_at<=at or run.observed_at>run.completed_at:
        run_findings.append(finding('stale_dependency','incompatible_run'))
    if run:
        for field in ('observation_id','listing_id','source_id'):
            values=[getattr(m,field) for m in run.accepted_members]
            if len(values)!=len(set(values)):
                run_findings.append(finding('denied','duplicate_run_member'))
    node('run','run',run.id if run else None,run_findings)
    membership=cohort.members if cohort else []
    observation_keys=[]
    for member in sorted(membership,key=lambda m:(m.observation_id,m.verification_id)):
        key='observation:'+member.observation_id
        f=[]
        o=tables['observations'].get(member.observation_id)
        v=tables['verifications'].get(member.verification_id)
        if not o:
            f.append(finding('insufficient_evidence','missing_observation'))
        else:
            expected=next((r for r in run.accepted_members if r.observation_id==o.id),None) if run else None
            if (not run or o.run_id!=run.id or member.run_id!=run.id or o.observation_id!=o.id
                    or o.observed_at!=run.observed_at or o.listing_id!='synthetic:'+o.source_id):
                f.append(finding('denied','cross_run_or_identity_mismatch'))
            if (expected is None or any(getattr(expected,k)!=getattr(o,k) for k in ('source_id','listing_id','material_sha256'))
                    or o.material_sha256!=member.material_sha256 or o.current_material_sha256!=o.material_sha256):
                f.append(finding('stale_dependency','observation_material_mismatch'))
            if o.outcome!='accepted':
                f.append(finding('denied','rejected_or_quarantined_observation'))
            for event in manifest.observation_events:
                if event.observation_id==o.id and event.effective_at<=at:
                    f.append(finding('withdrawn','observation_revoked'))
        if not v:
            f.append(finding('insufficient_evidence','missing_verification'))
        else:
            decisions=[d for d in manifest.verifications if d.observation_id==member.observation_id]
            superseded={d.supersedes_id for d in decisions if d.supersedes_id is not None}
            latest=[d.id for d in decisions if d.id not in superseded]
            if latest!=[v.id] or (v.supersedes_id and v.supersedes_id not in {d.id for d in decisions}):
                f.append(finding('stale_dependency','superseded_or_ambiguous_verification'))
            if (v.observation_id!=member.observation_id or not run or v.run_id!=run.id or v.material_sha256!=member.material_sha256):
                f.append(finding('denied','verification_membership_mismatch'))
            if v.outcome!='passed' or v.checks_passed is not True:
                f.append(finding('denied','verification_not_passing'))
            if not run or not run.completed_at<=v.decided_at<=at or v.valid_until<=v.decided_at or at>=v.valid_until:
                f.append(finding('stale_dependency','stale_verification'))
        node(key,'observation',member.observation_id,f,['run','permission:public_api_collection','permission:local_analytical_storage'])
        observation_keys.append(key)
    # Geographic approval is synthetic evidence only, never a real coordinate claim.
    geography_findings=[]
    binding=cohort.geography if cohort else None
    if coordinate_based or binding is not None:
        if binding is None:
            geography_findings.append(finding('unsupported_geography','missing_geography_binding'))
        else:
            for collection,prefix,kind in (('references','reference','reference'),('boundaries','boundary','boundary')):
                record=tables[collection].get(getattr(binding,prefix+'_id'))
                if not record:
                    geography_findings.append(finding('unsupported_geography','missing_'+prefix))
                    continue
                if record.coordinate_status!='synthetic_verified' or record.verified_at is None:
                    geography_findings.append(finding('unsupported_geography','unverified_'+prefix))
                else:
                    geography_findings.extend(evidence(record.evidence_id,kind,record.verified_at))
                    if (record.verified_at>at or record.valid_until<=record.verified_at or at>=record.valid_until
                            or (cohort and record.verified_at>cohort.created_at)):
                        geography_findings.append(finding('stale_dependency','stale_'+prefix))
                if record.version!=getattr(binding,prefix+'_version') or record.sha256!=getattr(binding,prefix+'_sha256'):
                    geography_findings.append(finding('stale_dependency','changed_'+prefix+'_version_or_hash'))
    node('geography','geography',None,geography_findings)
    auth=tables['authorizations'].get(cohort.authorization_id) if cohort else None
    cf=[]
    dependencies=observation_keys+['permission:statistical_analysis','run']
    if not cohort:
        cf.append(finding('insufficient_evidence','missing_cohort'))
    else:
        if not membership:
            cf.append(finding('insufficient_evidence','empty_cohort'))
        if len({m.observation_id for m in membership})!=len(membership):
            cf.append(finding('denied','duplicate_cohort_member'))
        if cohort.membership_sha256!=membership_sha256([m.model_dump() for m in membership]):
            cf.append(finding('stale_dependency','cohort_membership_hash_mismatch'))
        if cohort.created_at>at or at>=cohort.valid_until or cohort.valid_until<=cohort.created_at:
            cf.append(finding('stale_dependency','stale_cohort'))
        if binding is not None or coordinate_based:
            dependencies.append('geography')
    if not auth:
        cf.append(finding('insufficient_evidence','missing_feature_authorization'))
    else:
        grant=tables['permissions'].get(auth.grant_id)
        if (not cohort or auth.run_id!=cohort.run_id or auth.purpose!=cohort.purpose or auth.outcome!='allowed'
                or (grant is not None and cohort.purpose not in grant.uses)):
            cf.append(finding('denied','authorization_purpose_or_run_mismatch'))
        elif grant is None:
            cf.append(finding('insufficient_evidence','missing_bound_permission_grant'))
        else:
            if grant.decided_at>auth.evaluated_at or grant.effective_at>auth.evaluated_at:
                cf.append(finding('stale_dependency','authorization_precedes_permission'))
            # Reevaluate the explicitly bound grant, not merely any replacement.
            own_events=[e for e in manifest.permission_events if e.grant_id==grant.id and e.effective_at<=at]
            if own_events:
                cf.extend(finding('withdrawn' if e.event_type=='withdrawn' else 'stale_dependency','bound_permission_'+e.event_type) for e in own_events)
            if nodes['permission:'+cohort.purpose]['id'] is not None and nodes['permission:'+cohort.purpose]['id']!=grant.id:
                cf.append(finding('stale_dependency','authorization_grant_not_current'))
        authorized=[fingerprint(m) for m in auth.members]
        if len(authorized)!=len(set(authorized)):
            cf.append(finding('denied','duplicate_authorization_member'))
        if any(fingerprint(m) not in authorized for m in membership):
            cf.append(finding('denied','exact_authorization_membership_mismatch'))
        if (not run or not run.completed_at<=auth.evaluated_at<=at or at>=auth.valid_until
                or auth.valid_until<=auth.evaluated_at or (cohort and auth.evaluated_at>cohort.created_at)):
            cf.append(finding('stale_dependency','stale_authorization'))
        if any((tables['verifications'].get(m.verification_id) is not None and
                tables['verifications'][m.verification_id].decided_at>auth.evaluated_at) for m in membership):
            cf.append(finding('stale_dependency','authorization_precedes_verification'))
    if cohort and cohort.purpose=='ml_training':
        dependencies.append('permission:ml_training')
    node('cohort','cohort',cohort_id,cf,dependencies)
    model=tables['models'].get(model_id)
    mf=[]
    if not model:
        mf.append(finding('insufficient_evidence','missing_model'))
    elif not cohort or model.cohort_id!=cohort.id or cohort.purpose!='ml_training':
        mf.append(finding('denied','model_cohort_or_purpose_mismatch'))
    else:
        if (model.dataset_sha256!=cohort.dataset_sha256 or model.cohort_membership_sha256!=cohort.membership_sha256
                or model.geography!=cohort.geography):
            mf.append(finding('stale_dependency','model_training_provenance_mismatch'))
        if not cohort.created_at<=model.trained_at<=at or at>=model.valid_until or model.valid_until<=model.trained_at:
            mf.append(finding('stale_dependency','stale_model'))
    node('model','model',model_id,mf,['cohort','permission:ml_training'])
    operation_dependencies={
        USES[0]:['permission:'+USES[0]],
        USES[1]:['permission:'+u for u in USES[:2]],
        USES[2]:['cohort'],
        USES[3]:['cohort','permission:ml_training'],
        USES[4]:['model','permission:public_prediction_serving']}
    operations={}
    for use,deps in operation_dependencies.items():
        extra=[]
        if use in ('ml_training','statistical_analysis') and cohort and cohort.purpose!=use:
            extra=[finding('denied','cohort_purpose_mismatch')]
        key=node('operation:'+use,'operation',None,extra,deps)
        operations[use]=dict(state=nodes[key]['state'],reason_codes=nodes[key]['reason_codes'])
    selected=operations[purpose]
    return dict(mode='offline-report-only',evaluator_version=VERSION,input_kind='synthetic_only',
        manifest_id=manifest.id,manifest_revision=manifest.revision,manifest_sha256=fingerprint(manifest),
        evaluated_at=at,requested_purpose=purpose,coordinate_based=coordinate_based,
        state=selected['state'],reason_codes=selected['reason_codes'],operations=operations,
        dependencies=[nodes[k] for k in sorted(nodes)],
        operational_authorization=False,real_data_eligible=False,real_coordinates_verified=False,
        database_accessed=False,network_accessed=False,files_written=False,models_loaded_or_trained=False,
        meaning='Synthetic dependency consistency only; no real permission, coordinate approval or authorization.')


def _refusal(code,state='denied'):
    return dict(mode='offline-report-only',evaluator_version=VERSION,input_kind='synthetic_only',
        state=state,reason_codes=[code],operations={},dependencies=[],operational_authorization=False,
        real_data_eligible=False,real_coordinates_verified=False,database_accessed=False,
        network_accessed=False,files_written=False,models_loaded_or_trained=False)
