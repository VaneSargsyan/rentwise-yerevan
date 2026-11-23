"""Offline synthetic cohort preparation; policy is delegated to Phase 5 enforcement."""
from collections import Counter,defaultdict
from dataclasses import dataclass,field
from datetime import datetime
from typing import Optional

from .preparation_contracts import (PreparationRequest,Candidate,PreparationReport,CandidateDecision,CohortRow,CurrencyEvidence,
    AuthorizationAudit,PropertyGroup,ReviewItem,Count)
from .synthetic_geometry import coordinate_sha256,_verification_issue
from ..governance.enforcement import EnforcementBoundary,SyntheticCallback
from ..governance.enforcement_contracts import AuthorizationDecision
from ..governance.readiness import fingerprint
from ..governance.permission_policy import utc
from ..ingestion.validation import QualityPolicy
from ..ingestion.districts import normalize_district,DISTRICTS
from ..analytics.rental_risk import _currency,RiskRules


def _parse(cls,value):
    return cls.model_validate(value.model_dump(warnings=False) if isinstance(value,cls) else value)


def content_sha256(value):
    """New synthetic payload hash scope, NOT a redefinition of WSE material_hash v1."""
    candidate=_parse(Candidate,value)
    data=candidate.model_dump()
    data.pop('authorization_context_id')
    data['member'].pop('material_sha256')
    return fingerprint(data)


def preparation_input_sha256(batch):
    data=batch.model_dump()
    for context in data['contexts']:
        if context['request']:context['request'].pop('evaluated_at')
    return fingerprint(data)


def _membership(dataset_id,dataset_version,prepared_at,rules_sha256,dependency_sha256,rows):
    return fingerprint(dict(dataset_id=dataset_id,dataset_version=dataset_version,prepared_at=prepared_at,
        rules_sha256=rules_sha256,dependency_sha256=dependency_sha256,
        members=[dict(member=r.member.model_dump(),property_group_id=r.property_group_id) for r in rows]))


def verify_prepared_report(value):
    """Content consistency only, never proof of permission or a reusable capability."""
    try:
        report=_parse(PreparationReport,value)
        membership=_membership(report.dataset_id,report.dataset_version,report.prepared_at,report.rules_sha256,report.dependency_sha256,report.rows)
        data=report.model_dump();data['report_sha256']=None
        return (report.membership_sha256==membership and report.report_sha256==fingerprint(data)
                and report.included_count==len(report.rows)
                and len({r.member.observation_id for r in report.rows})==len(report.rows)
                and len({r.property_group_id for r in report.rows})==len(report.rows))
    except Exception:return False


def _callback(inputs):
    return dict(schema_version='1.0.0',input_kind='synthetic_only',id='synthetic-preparation-result',operation=inputs.operation,
        input_sha256=inputs.input_sha256,observation_ids=[m.observation_id for m in inputs.members],processed_count=len(inputs.members))


def _identity(candidate,at):
    proof=candidate.property_evidence
    if proof is None or proof.verification_status!='synthetic_verified':return False
    keys=[(k.source_identity,k.listing_id) for k in proof.covered_listings]
    return (proof.verified_at<=at<proof.valid_until and proof.verified_at<proof.valid_until
            and len(keys)==len(set(keys)) and (candidate.source_identity,candidate.listing_id) in keys)


def _structural(candidate):
    return (normalize_district(candidate.district),candidate.area_sqm,candidate.rooms,candidate.floor,candidate.total_floors)


def _quality(candidate,batch,at):
    reasons=[];policy=QualityPolicy()
    if candidate.city!='Yerevan':reasons.append('not_explicitly_yerevan')
    if candidate.property_type!='apartment':reasons.append('not_apartment')
    if candidate.rental_term!='long_term':reasons.append('unknown_rental_duration' if candidate.rental_term=='unknown' else 'short_term_rental')
    elif candidate.long_term_evidence_id is None:reasons.append('missing_long_term_evidence')
    if candidate.rent_period!='monthly':reasons.append('not_monthly_rent')
    if candidate.status!='active':reasons.append('listing_not_active')
    district=normalize_district(candidate.district)
    evidence=candidate.district_evidence
    if district is None:reasons.append('unknown_district')
    if evidence is None or evidence.verification_status!='synthetic_verified':reasons.append('missing_district_consistency_evidence')
    elif district!=normalize_district(evidence.district):reasons.append('district_evidence_mismatch')
    if not batch.window_start<=candidate.observed_at<=batch.window_end or candidate.observed_at>at:reasons.append('observation_outside_snapshot')
    age=(datetime.fromisoformat(at)-datetime.fromisoformat(candidate.observed_at)).total_seconds()/86400
    if age>batch.rules.freshness_days:reasons.append('stale_observation')
    for name,value,low,high in (('area_sqm',candidate.area_sqm,policy.min_area,policy.max_area),
                               ('monthly_rent_amd',candidate.monthly_rent_amd,policy.min_rent,policy.max_rent)):
        if value is None or not low<=value<=high:reasons.append('invalid_'+name)
    if candidate.rooms is None or not 1<=candidate.rooms<=policy.max_rooms:reasons.append('invalid_rooms')
    if candidate.total_floors is None or not 1<=candidate.total_floors<=policy.max_floors:reasons.append('invalid_total_floors')
    if candidate.floor is None:
        if not batch.rules.allow_missing_floor:reasons.append('missing_floor')
    elif candidate.floor<0 or candidate.floor>policy.max_floors or (candidate.total_floors is not None and candidate.floor>candidate.total_floors):
        reasons.append('inconsistent_floor')
    if candidate.area_sqm and candidate.area_sqm>0 and candidate.monthly_rent_amd is not None:
        if not policy.min_rent_sqm<=candidate.monthly_rent_amd/candidate.area_sqm<=policy.max_rent_sqm:reasons.append('outside_quality_policy_rent_per_sqm')
    def currency_issue(code,category,effect,**evidence):reasons.append(code)
    provenance=_currency(candidate.model_dump(),candidate.observed_at,RiskRules(),currency_issue)
    coordinate=candidate.coordinate
    coordinate_state='missing';coordinate_hash=None
    if coordinate:
        if coordinate_sha256(coordinate.latitude,coordinate.longitude)!=coordinate.provenance.coordinate_sha256 or _verification_issue(coordinate.verification,coordinate.provenance.recorded_at):
            reasons.append('invalid_coordinate_provenance')
        if coordinate.provenance.recorded_at>at or (coordinate.verification.verified_at and coordinate.verification.verified_at>at):
            reasons.append('future_coordinate_evidence')
        if not policy.min_lat<=coordinate.latitude<=policy.max_lat or not policy.min_lon<=coordinate.longitude<=policy.max_lon:
            reasons.append('coordinate_outside_yerevan_envelope')
        coordinate_state=coordinate.verification.status
        if coordinate_state=='synthetic_verified':coordinate_hash=coordinate.provenance.coordinate_sha256
    return sorted(set(reasons)),provenance,coordinate_state,coordinate_hash


def _unavailable(codes):
    return any(code.startswith('missing_') or code in ('invalid_enforcement_input','enforcement_evaluation_failed','readiness_evaluation_failed',
        'history_predecessor_required','invalid_evaluation_context') for code in codes)


def _invalid(code):
    return PreparationReport(status='invalid_input',reason_codes=(code,))


def _prepare_report(batch,at,gates):
    entries=[];audits=[];audit_by_context={};contexts={c.id:c for c in batch.contexts}
    for context in sorted(batch.contexts,key=lambda c:c.id):
        gate=gates.get(context.id)
        decision=gate.report.get('decision') if gate else None
        codes=tuple(gate.report['reason_codes']) if gate else ('authorization_evidence_unavailable',)
        allowed=bool(gate and gate.report['outcome'] in ('executed','reused') and decision['decision']=='allow')
        state='allowed' if allowed else 'unavailable' if gate is None or _unavailable(codes) else 'denied'
        reference='synthetic-auth-'+fingerprint(dict(context=context.id,decision=decision,codes=codes))
        audit=AuthorizationAudit(id=reference,context_id=context.id,state=state,
            decision_sha256=fingerprint(decision) if decision else None,input_sha256=decision.get('input_sha256') if decision else None,
            manifest_sha256=decision.get('manifest_sha256') if decision else None,source_binding_sha256=decision.get('source_binding_sha256') if decision else None,
            grant_id=decision.get('grant_id') if decision else None,grant_revision=decision.get('grant_revision') if decision else None,
            run_id=decision.get('run_id') if decision else None,evaluated_at=decision.get('evaluated_at') if decision else None,reason_codes=codes)
        audit_by_context[context.id]=audit;audits.append(audit)
    occurrences=Counter(fingerprint(c) for c in batch.candidates)
    unique={fingerprint(c):c for c in batch.candidates}
    for token,candidate in sorted(unique.items()):
        audit=audit_by_context.get(candidate.authorization_context_id)
        context=contexts.get(candidate.authorization_context_id)
        auth_state=audit.state if audit else 'unavailable'
        reasons=[]
        if auth_state!='allowed':reasons=list(audit.reason_codes) if audit else ['authorization_context_unavailable']
        else:
            if (candidate.source_identity!=context.request.source_identity or candidate.source!=context.request.source
                    or candidate.member.run_id!=context.request.run_id):reasons.append('candidate_source_or_run_mismatch')
            observed=next((o for o in context.manifest.observations if o.id==candidate.member.observation_id),None)
            if (observed is None or observed.source_id!=candidate.source_id or observed.listing_id!=candidate.listing_id
                    or observed.observed_at!=candidate.observed_at or candidate.listing_id!='synthetic:'+candidate.source_id):
                reasons.append('candidate_observation_binding_mismatch')
            if candidate.member.material_sha256!=content_sha256(candidate):reasons.append('candidate_content_hash_mismatch')
            if fingerprint(candidate.member) not in {fingerprint(m) for m in context.request.members}:reasons.append('candidate_membership_not_authorized')
            if reasons:auth_state='denied'
        entry=dict(candidate=candidate,id='synthetic-candidate-'+token,occurrences=occurrences[token],authorization_state=auth_state,
            authorization_reference=audit.id if audit else None,reasons=reasons,decision='withheld_authorization',group=None,classification=None,
            provenance=None,coordinate_state='missing',coordinate_hash=None)
        if auth_state=='allowed':
            quality,provenance,geo_state,geo_hash=_quality(candidate,batch,at)
            entry.update(reasons=quality,decision='excluded' if quality else 'included',provenance=provenance,coordinate_state=geo_state,coordinate_hash=geo_hash)
        entries.append(entry)
    groups=[];queue=[]
    def make_group(items,classification,category,codes,selected=None,key=None):
        observations=tuple(sorted({e['candidate'].member.observation_id for e in items}))
        group_id='synthetic-property-group-'+fingerprint(key if key is not None else dict(observations=observations,classification=classification))
        group=PropertyGroup(id=group_id,classification=classification,evidence_category=category,observation_ids=observations,
            listing_keys=tuple(sorted({e['candidate'].source_identity+'|'+e['candidate'].listing_id for e in items})),
            selected_observation_id=selected['candidate'].member.observation_id if selected else None,
            evidence_ids=tuple(sorted({e['candidate'].property_evidence.evidence_id for e in items if e['candidate'].property_evidence})),reason_codes=tuple(codes))
        groups.append(group)
        for entry in items:entry.update(group=group_id,classification=classification)
        if selected is None and any(e['decision']=='review_required' for e in items):
            queue.append(ReviewItem(group_id=group_id,observation_ids=observations,reason_codes=tuple(codes)))
        return group_id
    authorized=[e for e in entries if e['authorization_state']=='allowed']
    by_obs=defaultdict(list)
    for e in authorized:by_obs[e['candidate'].member.observation_id].append(e)
    for items in by_obs.values():
        if sum(e['occurrences'] for e in items)>1:
            for e in items:e.update(decision='excluded',reasons=sorted(set(e['reasons'])|{'duplicate_observation_no_selection'}))
            make_group(items,'repeated_observation','same_listing_chronology',['duplicate_observation_no_selection'])
    by_listing=defaultdict(list)
    for e in authorized:by_listing[(e['candidate'].source_identity,e['candidate'].listing_id)].append(e)
    for items in by_listing.values():
        if len({e['candidate'].member.observation_id for e in items})<2:continue
        latest=max(e['candidate'].observed_at for e in items)
        newest=[e for e in items if e['candidate'].observed_at==latest]
        proofs=[e['candidate'].property_evidence for e in items]
        consistent=(all(_identity(e['candidate'],at) for e in items) and len({p.property_key for p in proofs if p})==1
                    and len({_structural(e['candidate']) for e in items})==1)
        if not consistent or len(newest)!=1:
            for e in items:
                if e['decision']=='included':e.update(decision='review_required',reasons=['conflicting_repeated_listing_identity' if not consistent else 'ambiguous_latest_observation'])
            make_group(items,'repeated_observation','conflicting',['conflicting_repeated_listing_identity' if not consistent else 'ambiguous_latest_observation'])
        elif newest[0]['decision']!='included':
            for e in items:
                if e['decision']=='included':e.update(decision='excluded',reasons=['latest_listing_ineligible_no_older_fallback'])
            make_group(items,'repeated_observation','same_listing_chronology',['latest_listing_ineligible_no_older_fallback'])
        else:
            selected=newest[0]
            for e in items:
                if e is not selected and e['decision']=='included':e.update(decision='excluded',reasons=['older_listing_observation'])
            make_group(items,'repeated_observation','same_listing_chronology',['latest_unique_listing_observation'],selected)
    # Strong links require an explicit, consistent invented registry certificate.
    strong=defaultdict(list)
    for e in entries:
        if e['decision']=='included' and _identity(e['candidate'],at):strong[e['candidate'].property_evidence.property_key].append(e)
    assigned=set()
    for property_key,items in sorted(strong.items()):
        certificates={fingerprint(e['candidate'].property_evidence) for e in items}
        structural={_structural(e['candidate']) for e in items}
        prices={e['candidate'].monthly_rent_amd for e in items}
        verified_positions={e['coordinate_hash'] for e in items if e['coordinate_hash'] is not None}
        all_keys={(e['candidate'].source_identity,e['candidate'].listing_id) for e in items}
        proof=items[0]['candidate'].property_evidence
        covered={(k.source_identity,k.listing_id) for k in proof.covered_listings}
        group_items=items+[e for e in authorized if e not in items and e['classification']=='repeated_observation'
                            and e['candidate'].property_evidence and e['candidate'].property_evidence.property_key==property_key]
        if len(certificates)>1 or len(structural)>1 or len(prices)>1 or len(verified_positions)>1 or not all_keys<=covered:
            for e in items:e.update(decision='review_required',reasons=['conflicting_property_identity_or_material'])
            make_group(group_items,'possible_duplicate','conflicting',['conflicting_property_identity_or_material'],key=property_key)
        else:
            selected=min(items,key=lambda e:(-datetime.fromisoformat(e['candidate'].observed_at).timestamp(),e['candidate'].source_identity,e['candidate'].listing_id,e['candidate'].member.observation_id))
            for e in items:
                if e is not selected:e.update(decision='excluded',reasons=['duplicate_physical_property_representative'])
            classification='strong_duplicate' if len({(e['candidate'].source_identity,e['candidate'].listing_id) for e in group_items})>1 else 'repeated_observation' if len(group_items)>1 else 'distinct_property'
            group_codes=['explicit_synthetic_registry_link']+(['latest_unique_listing_observation'] if classification=='repeated_observation' else [])
            group_id=make_group(group_items,classification,'explicit_synthetic_identity',group_codes,selected,key=property_key)
            # Older observations retain the same known physical group for auditing.
            for old in authorized:
                p=old['candidate'].property_evidence
                if p and p.property_key==property_key and old['classification']=='repeated_observation':old['group']=group_id
        assigned.update(e['id'] for e in items)
    # Weak similarity never merges properties. Review connected candidates instead.
    remaining=[e for e in entries if e['decision']=='included']
    links={e['id']:set() for e in remaining}
    for i,first in enumerate(remaining):
        for second in remaining[i+1:]:
            if _identity(first['candidate'],at) and _identity(second['candidate'],at):continue
            a=_structural(first['candidate']);b=_structural(second['candidate'])
            if a==b and all(v is not None for v in a):
                links[first['id']].add(second['id']);links[second['id']].add(first['id'])
    done=set()
    for entry in remaining:
        if entry['id'] in done or (not links[entry['id']] and entry['id'] in assigned):continue
        pending=[entry['id']];component=set()
        while pending:
            key=pending.pop()
            if key in component:continue
            component.add(key);pending.extend(links[key]-component)
        done.update(component)
        items=[e for e in remaining if e['id'] in component]
        code='possible_duplicate_structural_match_not_identity' if len(items)>1 else 'insufficient_property_identity_evidence'
        for e in items:e.update(decision='review_required',reasons=[code])
        make_group(items,'possible_duplicate' if len(items)>1 else 'insufficient_evidence',
            'structural_similarity_only' if len(items)>1 else 'insufficient',[code])
    denied=any(e['authorization_state']=='denied' for e in entries)
    unavailable=any(e['authorization_state']=='unavailable' for e in entries)
    # A context can fail even when no candidate points to it: never hide a failed
    # declared authorization from a supposedly complete preparation batch.
    denied|=any(a.state=='denied' for a in audits);unavailable|=any(a.state=='unavailable' for a in audits)
    if denied or unavailable:
        for e in entries:
            if e['decision']=='included':e.update(decision='withheld_batch',reasons=['batch_authorization_not_complete'])
    rows=[]
    for e in sorted(entries,key=lambda e:(e['candidate'].member.observation_id,e['id'])):
        if e['decision']!='included':continue
        c=e['candidate']
        rows.append(CohortRow(member=c.member,source_identity=c.source_identity,source_id=c.source_id,listing_id=c.listing_id,
            observed_at=c.observed_at,district=normalize_district(c.district),area_sqm=c.area_sqm,rooms=c.rooms,floor=c.floor,total_floors=c.total_floors,
            monthly_rent_amd=c.monthly_rent_amd,currency_provenance=CurrencyEvidence(**e['provenance']),coordinate_state=e['coordinate_state'],
            coordinate_sha256=e['coordinate_hash'],authorization_reference=e['authorization_reference'],property_group_id=e['group'],
            identity_evidence_id=c.property_evidence.evidence_id))
    final_groups={}
    for group in groups:
        assigned_items=[e for e in entries if e['group']==group.id]
        if not assigned_items:continue
        included_ids={e['candidate'].member.observation_id for e in assigned_items if e['decision']=='included'}
        selected=group.selected_observation_id if group.selected_observation_id in included_ids else None
        final_groups[group.id]=PropertyGroup.model_validate(group.model_dump()|dict(
            observation_ids=tuple(sorted({e['candidate'].member.observation_id for e in assigned_items})),
            listing_keys=tuple(sorted({e['candidate'].source_identity+'|'+e['candidate'].listing_id for e in assigned_items})),
            selected_observation_id=selected))
    groups=list(final_groups.values())
    queue=[q for q in queue if q.group_id in final_groups]
    decisions=tuple(CandidateDecision(candidate_id=e['id'],observation_id=e['candidate'].member.observation_id,source_identity=e['candidate'].source_identity,
        listing_id=e['candidate'].listing_id,run_id=e['candidate'].member.run_id,content_sha256=e['candidate'].member.material_sha256,occurrences=e['occurrences'],
        authorization_state=e['authorization_state'],authorization_reference=e['authorization_reference'],decision=e['decision'],reason_codes=tuple(e['reasons']),
        property_group_id=e['group'],classification=e['classification']) for e in sorted(entries,key=lambda e:e['id']))
    sources=Counter(r.source_identity for r in rows);districts=Counter(r.district for r in rows)
    reason_counts=Counter()
    for d in decisions:
        for code in d.reason_codes:reason_counts[code]+=d.occurrences
    input_hash=preparation_input_sha256(batch);rule_hash=fingerprint(batch.rules)
    dependency_hash=fingerprint([dict(context=a.context_id,manifest=a.manifest_sha256,source_binding=a.source_binding_sha256,input=a.input_sha256) for a in audits])
    membership=_membership(batch.dataset_id,batch.dataset_version,batch.prepared_at,rule_hash,dependency_hash,rows)
    report=PreparationReport(dataset_id=batch.dataset_id,dataset_version=batch.dataset_version,prepared_at=batch.prepared_at,evaluated_at=at,
        operation=batch.operation,purpose=batch.purpose,status='blocked_authorization' if denied else 'authorization_unavailable' if unavailable else 'internally_consistent' if rows else 'empty',
        reason_codes=('batch_authorization_not_complete',) if denied or unavailable else (),input_sha256=input_hash,rules_sha256=rule_hash,
        membership_sha256=membership,dependency_sha256=dependency_hash,input_count=len(batch.candidates),included_count=len(rows),
        excluded_occurrences=sum(d.occurrences for d in decisions if d.decision=='excluded'),review_occurrences=sum(d.occurrences for d in decisions if d.decision=='review_required'),
        withheld_occurrences=sum(d.occurrences for d in decisions if d.decision.startswith('withheld')),rows=tuple(rows),decisions=decisions,
        authorizations=tuple(audits),groups=tuple(sorted(set(groups),key=lambda g:(g.id,g.classification))),review_queue=tuple(sorted(queue,key=lambda q:q.group_id)),
        counts_by_source=tuple(Count(key=k,count=v) for k,v in sorted(sources.items())),counts_by_district=tuple(Count(key=k,count=districts[k]) for k in sorted(DISTRICTS.values())),
        reason_counts=tuple(Count(key=k,count=v) for k,v in sorted(reason_counts.items())))
    return PreparationReport.model_validate(report.model_dump()|dict(report_sha256=fingerprint(report)))


@dataclass(frozen=True)
class PreparationLease:
    _owner: object = field(repr=False)
    _token: object = field(repr=False)


@dataclass(frozen=True)
class PreparationResult:
    report: PreparationReport
    lease: Optional[PreparationLease] = field(default=None,repr=False)


class DatasetPreparer:
    def __init__(self):
        self._boundary=EnforcementBoundary();self._owner=object();self._issued={};self._invalid=set()

    def _validate(self,value,evaluated_at):
        batch=_parse(PreparationRequest,value);at=utc(evaluated_at)
        if (not batch.window_start<=batch.window_end<=batch.prepared_at<=at or len({c.id for c in batch.contexts})!=len(batch.contexts)):
            raise ValueError('Invalid snapshot')
        return batch,at

    def _gates(self,batch,at,*,receipts=None):
        gates={};new_receipts={}
        by_context=defaultdict(set)
        for candidate in batch.candidates:by_context[candidate.authorization_context_id].add(fingerprint(candidate.member))
        for context in batch.contexts:
            if context.request is None or context.manifest is None or context.source_binding is None:continue
            if (context.request.operation!=batch.operation or context.request.purpose!=batch.purpose or context.request.evaluated_at!=at
                    or by_context[context.id]!={fingerprint(m) for m in context.request.members}):
                decision=AuthorizationDecision(decision='deny',reason_codes=['candidate_set_or_operation_context_mismatch'])
                from ..governance.enforcement import Execution
                gates[context.id]=Execution(dict(decision=decision.model_dump(),outcome='denied',reason_codes=decision.reason_codes))
                continue
            args=dict(request=context.request,manifest=context.manifest,source_binding=context.source_binding,previous_manifest=context.previous_manifest)
            if receipts is None:
                gate=getattr(self._boundary,batch.operation)(callback=SyntheticCallback(_callback),**args)
            else:gate=self._boundary.reuse(receipts.get(context.id),**args)
            gates[context.id]=gate
            if gate.receipt:new_receipts[context.id]=gate.receipt
        return gates,new_receipts

    def prepare(self,value,*,evaluated_at):
        try:
            batch,at=self._validate(value,evaluated_at)
            if batch.prepared_at!=at:raise ValueError('Initial preparation cannot be backdated')
        except Exception:return PreparationResult(_invalid('preparation_schema_or_snapshot_invalid'))
        try:
            gates,receipts=self._gates(batch,at)
            report=_prepare_report(batch,at,gates)
        except Exception:return PreparationResult(_invalid('preparation_failed_closed'))
        lease=None
        if report.status=='internally_consistent':
            token=object();self._issued[token]=(report,dict(receipts))
            lease=PreparationLease(self._owner,token)
        return PreparationResult(report,lease)

    def reuse(self,lease,value,*,evaluated_at):
        if type(lease) is not PreparationLease or lease._owner is not self._owner or lease._token not in self._issued:
            return dict(state='invalid',reason_codes=['unknown_preparation_lease'],report=None,operational_authorization=False,real_data_eligible=False,coordinate_valuation_enabled=False)
        token=lease._token;original,receipts=self._issued[token]
        reasons=[]
        try:
            batch,at=self._validate(value,evaluated_at)
            gates,_=self._gates(batch,at,receipts=receipts)
            current=_prepare_report(batch,at,gates)
            if current.status!='internally_consistent':reasons.append('preparation_dependencies_ineligible')
            if current.input_sha256!=original.input_sha256:reasons.append('preparation_inputs_or_rules_changed')
            if current.membership_sha256!=original.membership_sha256:reasons.append('prepared_membership_changed')
        except Exception:
            current=None;reasons.append('preparation_revalidation_failed')
        if token in self._invalid:reasons.append('preparation_lease_invalidated')
        if reasons:self._invalid.add(token)
        return dict(state='invalid' if reasons else 'valid_synthetic_snapshot',reason_codes=sorted(set(reasons)),
            report=original.model_dump(mode='json') if not reasons else None,
            revalidation=current.model_dump(mode='json') if current and not reasons else None,
            revalidation_status=current.status if current else None,operational_authorization=False,real_data_eligible=False,coordinate_valuation_enabled=False)
