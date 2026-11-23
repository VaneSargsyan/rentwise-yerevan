"""Offline exact-input enforcement over existing readiness; no live integrations."""
from dataclasses import dataclass,field
from threading import RLock
from typing import Callable,Optional

from .enforcement_contracts import (SourceBinding,OperationRequest,AuthorizationDecision,Dependency,SyntheticResult)
from .readiness_manifest import Manifest,Member
from .readiness import evaluate_readiness,fingerprint,manifest_sha256

OPERATIONS=dict(collection='public_api_collection',ingestion='public_api_collection',public_api_collection='public_api_collection',
                storage='local_analytical_storage',analysis='statistical_analysis',training='ml_training',serving='public_prediction_serving')


def _parse(cls,value):
    return cls.model_validate(value.model_dump(warnings=False) if isinstance(value,cls) else value)


def input_sha256(request):
    data=request.model_dump()
    # Evaluation time belongs to the fresh decision, not a reusable operation's
    # semantic inputs. All fields actually supplied to the callback remain bound.
    data.pop('evaluated_at')
    return fingerprint(data)


def evaluate_enforcement(request,manifest,source_binding,*,previous_manifest=None):
    """No issued decision is a bearer token; wrappers always call this afresh."""
    try:
        req=_parse(OperationRequest,request)
        current=_parse(Manifest,manifest)
        binding=_parse(SourceBinding,source_binding)
    except Exception:
        return AuthorizationDecision(decision='deny',reason_codes=['invalid_enforcement_input'])
    info=dict(request_id=req.id,source=req.source,source_identity=req.source_identity,operation=req.operation,purpose=req.purpose,
        grant_id=req.grant_id,grant_revision=req.grant_revision,manifest_revision=current.revision,
        manifest_sha256=manifest_sha256(current),input_sha256=input_sha256(req),source_binding_sha256=fingerprint(binding),
        run_id=req.run_id,members=sorted(req.members,key=lambda m:(m.observation_id,m.verification_id)),cohort_id=req.cohort_id,
        model_id=req.model_id,evaluated_at=req.evaluated_at)
    reasons=set();dependencies=[];starts=[];ends=[]
    if OPERATIONS[req.operation]!=req.purpose:reasons.add('operation_purpose_mismatch')
    if binding.source!=req.source or binding.source_identity!=req.source_identity or binding.manifest_id!=current.id:
        reasons.add('source_binding_mismatch')
    if req.grant_revision!=current.revision:reasons.add('grant_revision_mismatch')
    run=next((r for r in current.runs if r.id==req.run_id),None)
    if run is None or run.source!=req.source:reasons.add('source_or_run_mismatch')
    elif run.status!='completed' or not run.started_at<=run.completed_at<=req.evaluated_at or run.observed_at>run.completed_at:
        reasons.add('incompatible_run')
    cohort=next((c for c in current.cohorts if c.id==req.cohort_id),None)
    model=next((m for m in current.models if m.id==req.model_id),None)
    grant=next((g for g in current.permissions if g.id==req.grant_id),None)
    if grant is None:reasons.add('missing_bound_grant')
    else:
        info['grant_sha256']=fingerprint(grant)
        if grant.evidence_id!=binding.evidence_id:reasons.add('source_permission_evidence_mismatch')
        if req.purpose not in grant.uses:reasons.add('grant_purpose_mismatch')
    if req.operation in ('collection','ingestion','public_api_collection'):
        if req.members:reasons.add('collection_cannot_accept_observation_payloads')
    else:
        if cohort is None or cohort.run_id!=req.run_id:reasons.add('cohort_run_mismatch')
        expected=[fingerprint(m) for m in cohort.members] if cohort else []
        supplied=[fingerprint(m) for m in req.members]
        if not supplied or len(set(supplied))!=len(supplied) or sorted(supplied)!=sorted(expected):
            reasons.add('exact_operation_membership_mismatch')
        if any(m.run_id!=req.run_id for m in req.members):reasons.add('member_run_mismatch')
        authorization=next((a for a in current.authorizations if cohort and a.id==cohort.authorization_id),None)
        if authorization is None or authorization.grant_id!=req.grant_id:reasons.add('authorization_grant_mismatch')
        if req.operation=='serving' and (model is None or model.cohort_id!=req.cohort_id):reasons.add('model_cohort_mismatch')
    try:
        readiness=evaluate_readiness(current,evaluated_at=req.evaluated_at,purpose=req.purpose,
            cohort_id=req.cohort_id,model_id=req.model_id or 'synthetic-unused-model',
            coordinate_based=req.coordinate_based,previous_manifest=previous_manifest)
        info['dependency_state']=readiness['state']
        if readiness['state']!='eligible':reasons.update(readiness['reason_codes'])
        nodes={n['key']:n for n in readiness['dependencies']}
        if req.members:
            cohort_node=nodes.get('cohort')
            if cohort_node is None:reasons.add('missing_cohort_dependency')
            elif cohort_node['state']!='eligible':reasons.update(cohort_node['reason_codes'])
        selected=nodes.get('permission:'+req.purpose)
        if selected is None or selected['id']!=req.grant_id:reasons.add('selected_grant_not_current')
        visited=set()
        def visit(key):
            if key in visited:return
            visited.add(key)
            node=nodes.get(key)
            if node is None:return
            for dependency in node['depends_on']:visit(dependency)
            dependencies.append(Dependency(kind=node['kind'],id=node['id'],version=None,sha256=fingerprint(node),state=node['state']))
            if node['kind']=='permission':
                record=next((g for g in current.permissions if g.id==node['id']),None)
                if record:
                    starts.extend([record.effective_at,record.decided_at]);ends.append(record.expires_at)
                    dependencies.append(Dependency(kind='permission_record',id=record.id,version=str(record.policy_version),sha256=fingerprint(record),state=node['state']))
                    evidence=next((e for e in current.evidence if e.id==record.evidence_id),None)
                    if evidence:
                        dependencies.append(Dependency(kind='source_evidence',id=evidence.id,version='1',sha256=fingerprint(evidence),state=node['state']))
            elif node['kind']=='geography':
                if req.coordinate_based or (cohort and cohort.geography):
                    ids=(cohort.geography.reference_id,cohort.geography.boundary_id) if cohort and cohort.geography else ()
                    for record in current.references+current.boundaries:
                        if record.id in ids:
                            if record.verified_at:starts.append(record.verified_at)
                            ends.append(record.valid_until)
                            dependencies.append(Dependency(kind='geography_version',id=record.id,version=record.version,sha256=fingerprint(record),state=node['state']))
        visit('operation:'+req.purpose)
        if req.members:visit('cohort')
        # Run IDs are required even for fixture collection; this does not model an
        # unregistered future live run or provide a real collection capability.
        if run:
            dependencies.append(Dependency(kind='run',id=run.id,version='1',sha256=fingerprint(run),state='completed'))
            starts.append(run.completed_at)
        if grant:
            dependencies.append(Dependency(kind='grant',id=grant.id,version=str(current.revision),sha256=fingerprint(grant),state=readiness['state']))
            starts.extend([grant.decided_at,grant.effective_at]);ends.append(grant.expires_at)
        if req.operation not in ('collection','ingestion','public_api_collection') and cohort:
            starts.append(cohort.created_at);ends.append(cohort.valid_until)
            dependencies.append(Dependency(kind='cohort',id=cohort.id,version='1',sha256=fingerprint(cohort),state=readiness['state']))
            auth=next((a for a in current.authorizations if a.id==cohort.authorization_id),None)
            if auth:
                starts.append(auth.evaluated_at);ends.append(auth.valid_until)
                dependencies.append(Dependency(kind='authorization',id=auth.id,version=str(auth.policy_version),sha256=fingerprint(auth),state=readiness['state']))
            for member in req.members:
                verification=next((v for v in current.verifications if v.id==member.verification_id),None)
                if verification:
                    starts.append(verification.decided_at);ends.append(verification.valid_until)
                    dependencies.append(Dependency(kind='verification',id=verification.id,version=str(verification.checklist_version),sha256=fingerprint(verification),state=readiness['state']))
            if req.operation=='serving' and model:
                starts.append(model.trained_at);ends.append(model.valid_until)
                dependencies.append(Dependency(kind='model',id=model.id,version=model.version,sha256=fingerprint(model),state=readiness['state']))
        info['valid_from']=max(starts) if starts else None
        info['valid_until']=min(ends) if ends else None
        if not starts or not ends or not max(starts)<=req.evaluated_at<min(ends):reasons.add('invalid_permission_validity_interval')
    except Exception:
        reasons.add('readiness_evaluation_failed')
    dependencies=list({fingerprint(d):d for d in dependencies}.values())
    return AuthorizationDecision(decision='deny' if reasons else 'allow',reason_codes=sorted(reasons),
        dependencies=sorted(dependencies,key=lambda d:(d.kind,d.id or '',d.sha256)),**info)


@dataclass(frozen=True)
class ProtectedInputs:
    source: str
    source_identity: str
    operation: str
    purpose: str
    run_id: str
    cohort_id: str
    model_id: Optional[str]
    members: tuple
    input_sha256: str


@dataclass(frozen=True)
class SyntheticCallback:
    function: Callable = field(repr=False)


@dataclass(frozen=True)
class Receipt:
    _owner: object = field(repr=False)
    _token: object = field(repr=False)


@dataclass(frozen=True)
class _Cached:
    input_sha256: str
    manifest_sha256: str
    binding_sha256: str
    evaluated_at: str
    valid_until: str
    result_json: str


@dataclass(frozen=True)
class Execution:
    report: dict
    receipt: Optional[Receipt] = field(default=None,repr=False)


class EnforcementBoundary:
    """Process-local synthetic gate. Trusted callbacks only; not a Python sandbox."""
    def __init__(self):
        self._owner=object();self._issued={};self._invalid=set();self._seen={};self._conflicts=set();self._lock=RLock()

    def _snapshot(self,request,manifest,source_binding,previous_manifest):
        try:
            req=_parse(OperationRequest,request);current=_parse(Manifest,manifest);binding=_parse(SourceBinding,source_binding)
            prior=_parse(Manifest,previous_manifest) if previous_manifest is not None else None
            decision=evaluate_enforcement(req,current,binding,previous_manifest=prior)
            digest=manifest_sha256(current)
            seen=self._seen.get(current.id)
            errors=set(decision.reason_codes)
            if seen and (current.revision<seen[0] or (current.revision==seen[0] and digest!=seen[1])):
                errors.add('manifest_rollback_or_revision_conflict')
                self._conflicts.add(current.id)
            if current.id in self._conflicts:errors.add('manifest_conflict_requires_fresh_boundary')
            if not seen or current.revision>seen[0]:self._seen[current.id]=(current.revision,digest)
            if errors:decision=AuthorizationDecision.model_validate(decision.model_dump()|dict(decision='deny',reason_codes=sorted(errors)))
            return req,current,binding,decision
        except Exception:
            return None,None,None,AuthorizationDecision(decision='deny',reason_codes=['enforcement_evaluation_failed'])

    @staticmethod
    def _execution(decision,*,executed=False,result=None,reasons=(),receipt=None,reused=False):
        return Execution(dict(outcome='reused' if reused else 'executed' if executed and result is not None else 'failed' if executed else 'denied',
            decision=decision.model_dump(),callback_executed=executed,result=result,
            reason_codes=sorted(set(reasons)|set(decision.reason_codes)),reused=reused,
            operational_authorization=False,real_data_eligible=False,coordinate_valuation_enabled=False),receipt)

    def execute(self,request,manifest,source_binding,callback,*,previous_manifest=None,expected_operation=None):
        with self._lock:
            req,current,binding,decision=self._snapshot(request,manifest,source_binding,previous_manifest)
            if expected_operation is not None and (req is None or req.operation!=expected_operation):
                decision=AuthorizationDecision.model_validate(decision.model_dump()|dict(decision='deny',reason_codes=sorted(set(decision.reason_codes)|{'operation_boundary_mismatch'})))
            if decision.decision!='allow':return self._execution(decision)
            if type(callback) is not SyntheticCallback or not callable(callback.function):
                return self._execution(decision,reasons=['synthetic_callback_required'])
            inputs=ProtectedInputs(req.source,req.source_identity,req.operation,req.purpose,req.run_id,req.cohort_id,req.model_id,
                tuple(Member.model_validate(m.model_dump()) for m in decision.members),decision.input_sha256)
            try:
                raw=callback.function(inputs)
            except Exception:
                return self._execution(decision,executed=True,reasons=['protected_callback_failed'])
            try:
                result=_parse(SyntheticResult,raw)
                ids=sorted(m.observation_id for m in inputs.members)
                if (result.operation!=inputs.operation or result.input_sha256!=inputs.input_sha256
                        or sorted(result.observation_ids)!=ids or result.processed_count!=len(ids)):
                    raise ValueError()
            except Exception:
                return self._execution(decision,executed=True,reasons=['protected_result_invalid'])
            token=object()
            self._issued[token]=_Cached(decision.input_sha256,decision.manifest_sha256,decision.source_binding_sha256,
                req.evaluated_at,decision.valid_until,result.model_dump_json())
            return self._execution(decision,executed=True,result=result.model_dump(),receipt=Receipt(self._owner,token))

    def reuse(self,receipt,request,manifest,source_binding,*,previous_manifest=None):
        with self._lock:
            req,current,binding,decision=self._snapshot(request,manifest,source_binding,previous_manifest)
            if type(receipt) is not Receipt or receipt._owner is not self._owner or receipt._token not in self._issued:
                return self._execution(decision,reasons=['unknown_receipt'])
            token=receipt._token;cached=self._issued[token]
            errors=set()
            if token in self._invalid:errors.add('receipt_invalidated')
            if decision.decision!='allow':errors.add('receipt_dependency_ineligible')
            if decision.input_sha256!=cached.input_sha256:errors.add('receipt_input_mismatch')
            if decision.manifest_sha256!=cached.manifest_sha256 or decision.source_binding_sha256!=cached.binding_sha256:
                errors.add('receipt_dependency_changed')
            if req is None or not cached.evaluated_at<=req.evaluated_at<cached.valid_until:errors.add('receipt_time_invalid')
            if errors:
                self._invalid.add(token)
                return self._execution(decision,reasons=errors)
            result=SyntheticResult.model_validate_json(cached.result_json).model_dump()
            return self._execution(decision,result=result,receipt=receipt,reused=True)

    def collection(self,*args,**kw):return self.execute(*args,expected_operation='collection',**kw)
    def ingestion(self,*args,**kw):return self.execute(*args,expected_operation='ingestion',**kw)
    def public_api_collection(self,*args,**kw):return self.execute(*args,expected_operation='public_api_collection',**kw)
    def storage(self,*args,**kw):return self.execute(*args,expected_operation='storage',**kw)
    def analysis(self,*args,**kw):return self.execute(*args,expected_operation='analysis',**kw)
    def training(self,*args,**kw):return self.execute(*args,expected_operation='training',**kw)
    def serving(self,*args,**kw):return self.execute(*args,expected_operation='serving',**kw)
