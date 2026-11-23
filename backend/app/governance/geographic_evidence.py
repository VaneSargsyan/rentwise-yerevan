"""Offline evidence consistency and append-only synthetic approval workflow."""
import hashlib
import json
from pydantic import ValidationError,TypeAdapter

from .geographic_evidence_contracts import (Asset,IndependentVerification,Review,Event,EvidenceBundle,
    CoverageRequirements,Identity,Use)
from .readiness_manifest import Manifest
from .readiness import evaluate_readiness,PRIORITY
from .permission_policy import utc
from ..datasets.synthetic_geometry import boundary_sha256,coordinate_sha256

COLLECTIONS=('assets','verifications','reviews','events')
STAGES=('withdrawn','superseded','rejected','pending_evidence','pending_verification','pending_review','approved')
FEATURE_KINDS=dict(administrative_district='district_boundary',nearest_metro='metro',nearest_university='university',city_center='city_center')


def _hash(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def _parse(cls,value):
    return cls.model_validate(value.model_dump() if isinstance(value,cls) else value)


def asset_content_sha256(value):
    asset=_parse(Asset,value)
    geometry=boundary_sha256(asset.boundary) if asset.boundary is not None else None
    position=coordinate_sha256(asset.coordinate.latitude,asset.coordinate.longitude) if asset.coordinate is not None else None
    return _hash(dict(reference_id=asset.reference_id,reference_type=asset.reference_type,dataset_id=asset.dataset_id,
        dataset_version=asset.dataset_version,record_version=asset.record_version,crs=asset.crs,axis_order=asset.axis_order,
        semantics=asset.semantics,coordinate_sha256=position,boundary_sha256=geometry))


def bundle_sha256(value):
    bundle=_parse(EvidenceBundle,value)
    data=bundle.model_dump()
    for collection in COLLECTIONS:data[collection]=sorted(data[collection],key=lambda r:r['id'])
    for asset in data['assets']:
        if asset['license']:asset['license']['permitted_uses']=sorted(asset['license']['permitted_uses'])
    return _hash(data)


def _catalog(bundle):
    catalog={kind:{} for kind in ('asset','verification','review','source','license')}
    for kind,records in (('asset',bundle.assets),('verification',bundle.verifications),('review',bundle.reviews)):
        for record in records:
            if record.id in catalog[kind]:raise ValueError('duplicate_record_identity')
            catalog[kind][record.id]=record
    for asset in bundle.assets:
        for kind,record in (('source',asset.source),('license',asset.license)):
            if record:
                if record.id in catalog[kind] and record!=catalog[kind][record.id]:raise ValueError('conflicting_evidence_identity')
                catalog[kind][record.id]=record
    for verification in bundle.verifications:
        record=verification.source
        if record.id in catalog['source'] and record!=catalog['source'][record.id]:raise ValueError('conflicting_evidence_identity')
        catalog['source'][record.id]=record
    all_ids=[identifier for records in catalog.values() for identifier in records]
    if len(all_ids)!=len(set(all_ids)):raise ValueError('conflicting_record_kinds')
    if len({e.id for e in bundle.events})!=len(bundle.events) or any(e.id in all_ids for e in bundle.events):
        raise ValueError('duplicate_event_identity')
    for verification in bundle.verifications:
        if verification.asset_id not in catalog['asset']:raise ValueError('orphan_verification')
        if verification.supersedes_id:
            prior=catalog['verification'].get(verification.supersedes_id)
            if (not prior or prior.asset_id!=verification.asset_id or prior.id==verification.id
                    or prior.verified_at>verification.verified_at):raise ValueError('invalid_verification_supersession')
    for review in bundle.reviews:
        if review.asset_id not in catalog['asset'] or (review.verification_id is not None and review.verification_id not in catalog['verification']):
            raise ValueError('orphan_review')
    for event in bundle.events:
        targets=catalog[event.target_kind]
        target=targets.get(event.target_id)
        if target is None:raise ValueError('orphan_lifecycle_event')
        if (event.event_type=='superseded')!=(event.replacement_id is not None):raise ValueError('invalid_lifecycle_event')
        if event.replacement_id:
            replacement=targets.get(event.replacement_id)
            if replacement is None or replacement.id==target.id:raise ValueError('invalid_replacement')
            if event.target_kind in ('verification','review') and replacement.asset_id!=target.asset_id:
                raise ValueError('replacement_reference_mismatch')
            if event.target_kind=='review' and replacement.purpose!=target.purpose:
                raise ValueError('replacement_reference_mismatch')
            if event.target_kind=='asset' and (replacement.reference_id!=target.reference_id or replacement.reference_type!=target.reference_type):
                raise ValueError('replacement_reference_mismatch')
    return catalog


def _validated(value,previous=None):
    bundle=_parse(EvidenceBundle,value)
    _catalog(bundle)
    if previous is None:
        if bundle.revision!=1 or bundle.previous_sha256 is not None:raise ValueError('history_predecessor_required')
    else:
        prior=_parse(EvidenceBundle,previous)
        _catalog(prior)
        if bundle.id!=prior.id or bundle.revision!=prior.revision+1 or bundle.previous_sha256!=bundle_sha256(prior):
            raise ValueError('invalid_history_link')
        for name in COLLECTIONS:
            records={r.id:r for r in getattr(bundle,name)}
            if any(r.id not in records or r!=records[r.id] for r in getattr(prior,name)):
                raise ValueError('append_only_history_changed')
    return bundle


def _active_events(bundle,kind,identifier,at):
    return [e for e in bundle.events if e.target_kind==kind and e.target_id==identifier and e.effective_at<=at]


def _source_complete(source):
    return source is not None and source.identity_evidence_sha256 is not None and source.authority_evidence_sha256 is not None


def _latest_verification(bundle,asset_id):
    records=[v for v in bundle.verifications if v.asset_id==asset_id]
    superseded={v.supersedes_id for v in records if v.supersedes_id is not None}
    latest=[v for v in records if v.id not in superseded]
    return latest[0] if len(latest)==1 else None


def review_evidence_sha256(asset,verification):
    return _hash(dict(asset=asset.model_dump(),verification=verification.model_dump() if verification is not None else None))


def _record_report(bundle,asset,at,purpose,*,require_review=True):
    reasons=set();states=set();lifecycle=[]
    complete=True;independent=False;licensed=False;reviewed=False
    def block(state,code):states.add(state);reasons.add(code)
    if asset.crs!='EPSG:4326':block('rejected','unsupported_crs')
    point=asset.reference_type!='district_boundary'
    semantics={'district_boundary':('district_polygon',),'metro':('station_representative','station_entrance'),
               'university':('campus_representative','campus_entrance'),'city_center':('project_defined_center',)}
    if asset.semantics not in semantics[asset.reference_type]:block('rejected','incompatible_location_semantics')
    if (point and (asset.coordinate is None or asset.boundary is not None)) or (not point and (asset.boundary is None or asset.coordinate is not None)):
        block('rejected','incompatible_geometry_type')
    try:
        if asset_content_sha256(asset)!=asset.content_sha256:block('rejected','content_hash_mismatch')
        if not point and asset.boundary is not None:
            if len(asset.boundary.districts)!=1 or asset.boundary.districts[0].id!=asset.reference_id:
                block('rejected','unsupported_administrative_boundary')
    except (ValueError,TypeError):block('rejected','unsupported_administrative_boundary')
    if asset.retrieved_at>at:block('pending_evidence','source_not_yet_retrieved')
    if not _source_complete(asset.source):complete=False;block('pending_evidence','missing_source_identity_or_authority_evidence')
    if asset.source and asset.source.retrieved_at>asset.retrieved_at:
        block('pending_evidence','source_retrieval_chronology_mismatch')
    license=asset.license
    if license is None or license.evidence_sha256 is None:
        complete=False;block('pending_evidence','missing_license_evidence')
    else:
        if asset.source is None:
            pass # Missing source is evidence incompleteness, not a fabricated license rejection.
        elif (license.source_id!=asset.source.id or license.content_sha256!=asset.content_sha256
                or not license.effective_at<=license.reviewed_at<=at or license.expires_at<=license.effective_at
                or license.reviewed_at<asset.retrieved_at):block('rejected','license_provenance_or_time_mismatch')
        elif at>=license.expires_at:block('pending_evidence','license_expired')
        elif len(license.permitted_uses)!=len(set(license.permitted_uses)) or purpose not in license.permitted_uses:
            block('rejected','license_purpose_incompatible')
        else:licensed=True
    verification=_latest_verification(bundle,asset.id)
    verification_status='missing'
    if verification is None:block('pending_verification','missing_or_ambiguous_independent_verification')
    else:
        valid=True
        def fail(code):
            nonlocal valid
            valid=False;block('pending_verification',code)
        if not _source_complete(asset.source) or not _source_complete(verification.source) or verification.independence_evidence_sha256 is None:
            fail('missing_independent_source_evidence')
        if verification.crs!=asset.crs or verification.axis_order!=asset.axis_order:
            fail('independent_crs_or_axis_mismatch')
        if verification.source.retrieved_at>verification.verified_at:
            fail('independent_source_retrieval_after_verification')
        if (asset.source and (verification.source.id==asset.source.id or verification.source.authority_id==asset.source.authority_id)) or verification.verifier_id==asset.retrieved_by:
            fail('independent_verification_not_independent')
        if (verification.dataset_id!=asset.dataset_id or verification.dataset_version!=asset.dataset_version
                or verification.record_version!=asset.record_version or verification.content_sha256!=asset.content_sha256):
            fail('verification_version_or_hash_mismatch')
        if not asset.retrieved_at<=verification.verified_at<=at or verification.expires_at<=verification.verified_at or at>=verification.expires_at:
            fail('verification_missing_stale_or_future')
            verification_status='stale'
        try:
            if point:
                if (verification.method!='independent_exact_coordinate_match' or verification.coordinate!=asset.coordinate
                        or verification.coordinate is None or verification.boundary is not None):fail('independent_coordinate_mismatch')
            else:
                if (verification.method!='independent_boundary_crosscheck' or verification.coordinate is not None
                        or verification.boundary is None or asset.boundary is None
                        or boundary_sha256(verification.boundary)!=boundary_sha256(asset.boundary)):
                    fail('independent_boundary_mismatch')
        except (ValueError,TypeError):fail('independent_boundary_mismatch')
        independent=valid
        if verification_status!='stale':verification_status='synthetic_consistent' if valid else 'invalid'
    targets=[('asset',asset.id)]
    if asset.source:targets.append(('source',asset.source.id))
    if license:targets.append(('license',license.id))
    if verification:targets.extend([('verification',verification.id),('source',verification.source.id)])
    for kind,identifier in targets:lifecycle.extend(_active_events(bundle,kind,identifier,at))
    reviews=[r for r in bundle.reviews if r.asset_id==asset.id and r.purpose==purpose]
    if len(reviews)>1:block('rejected','ambiguous_reviewer_decisions')
    elif reviews:
        review=reviews[0]
        lifecycle.extend(_active_events(bundle,'review',review.id,at))
        lifecycle.extend(_active_events(bundle,'verification',review.verification_id,at))
        if review.decision=='rejected':block('rejected','reviewer_rejected')
        elif (verification is None or review.verification_id!=verification.id or review.evidence_sha256!=review_evidence_sha256(asset,verification)
                or not verification.verified_at<=review.decided_at<=at or (license and license.reviewed_at>review.decided_at)
                or review.reviewer_id in (asset.retrieved_by,verification.verifier_id)):
            block('pending_review','reviewer_decision_incompatible_or_not_independent')
        else:reviewed=True
    elif require_review:block('pending_review','missing_reviewer_approval')
    for event in lifecycle:block(event.event_type,'evidence_'+event.event_type)
    if lifecycle:
        independent=False;licensed=False;reviewed=False
    state=next((s for s in STAGES if s in states),'approved')
    return dict(asset_id=asset.id,reference_id=asset.reference_id,reference_type=asset.reference_type,state=state,
        reason_codes=sorted(reasons),evidence_complete=complete,source_authentication='synthetic_evidence_asserted' if _source_complete(asset.source) else 'missing',
        independent_verification_status=verification_status,synthetic_independent_verification_passed=independent,
        license_authorized=licensed,reviewer_approved=reviewed,operational_eligibility=False)


def _requirements(value):
    req=_parse(CoverageRequirements,value)
    if not req.expected or not req.features:raise ValueError('empty_coverage_requirements')
    if len({r.reference_id for r in req.expected})!=len(req.expected) or len({r.asset_id for r in req.expected})!=len(req.expected):
        raise ValueError('duplicate_expected_reference')
    if len({f.name for f in req.features})!=len(req.features):raise ValueError('duplicate_feature_requirement')
    expected={r.reference_id:r for r in req.expected}
    for feature in req.features:
        required={r.reference_id for r in req.expected if r.reference_type==FEATURE_KINDS[feature.name]}
        if not required or len(feature.reference_ids)!=len(set(feature.reference_ids)) or set(feature.reference_ids)!=required:
            raise ValueError('incompatible_feature_coverage')
    if any(r.reference_type not in {FEATURE_KINDS[f.name] for f in req.features} for r in req.expected):
        raise ValueError('unscoped_expected_reference')
    return req


def dependency_hashes(bundle,requirements):
    """Approval-snapshot fingerprints, not a replacement for live status checks."""
    bundle=_parse(EvidenceBundle,bundle);req=_requirements(requirements)
    selected={r.asset_id for r in req.expected}
    result={}
    for name,is_boundary in (('boundary',True),('reference',False)):
        assets=sorted((a for a in bundle.assets if a.id in selected and (a.reference_type=='district_boundary')==is_boundary),key=lambda a:a.id)
        asset_ids={a.id for a in assets}
        verifications=sorted((v for v in bundle.verifications if v.asset_id in asset_ids),key=lambda r:r.id)
        reviews=sorted((r for r in bundle.reviews if r.asset_id in asset_ids),key=lambda r:r.id)
        data=dict(assets=[a.model_dump() for a in assets],verifications=[v.model_dump() for v in verifications],reviews=[r.model_dump() for r in reviews])
        for asset in data['assets']:
            if asset['license']:asset['license']['permitted_uses']=sorted(asset['license']['permitted_uses'])
        result[name]=_hash(data)
    return result


def evaluate_geographic_dataset(value,requirements,*,evaluated_at,purpose,previous_bundle=None):
    try:
        at=utc(evaluated_at)
        TypeAdapter(Use).validate_python(purpose,strict=True)
        bundle=_validated(value,previous_bundle)
        req=_requirements(requirements)
    except (ValueError,TypeError,ValidationError) as error:
        codes={'duplicate_record_identity','conflicting_evidence_identity','conflicting_record_kinds','duplicate_event_identity',
               'orphan_verification','invalid_verification_supersession','orphan_review','orphan_lifecycle_event','invalid_lifecycle_event',
               'invalid_replacement','replacement_reference_mismatch','history_predecessor_required','invalid_history_link','append_only_history_changed',
               'empty_coverage_requirements','duplicate_expected_reference','duplicate_feature_requirement','incompatible_feature_coverage','unscoped_expected_reference'}
        code=str(error) if type(error) is ValueError and str(error) in codes else 'invalid_evidence_schema_coordinate_or_context'
        return _refusal(code)
    reasons=set();reports=[];feature_reports=[]
    def block(code):reasons.add(code)
    if req.purpose!=purpose:block('requirement_purpose_mismatch')
    assets={a.id:a for a in bundle.assets}
    for expected in sorted(req.expected,key=lambda r:r.reference_id):
        asset=assets.get(expected.asset_id)
        if asset is None:
            block('missing_required_reference');continue
        report=_record_report(bundle,asset,at,purpose)
        reports.append(report)
        if (asset.reference_id!=expected.reference_id or asset.reference_type!=expected.reference_type
                or asset.dataset_id!=req.dataset_id or asset.dataset_version!=req.dataset_version or asset.record_version!=expected.record_version
                or asset.content_sha256!=expected.content_sha256):
            report['state']=min((report['state'],'rejected'),key=STAGES.index);report['reason_codes']=sorted(set(report['reason_codes'])|{'dataset_record_version_or_hash_mismatch'})
        alternatives=[a for a in bundle.assets if a.reference_id==expected.reference_id and a.id!=asset.id
                      and not _active_events(bundle,'asset',a.id,at)]
        if alternatives:
            report['state']=min((report['state'],'rejected'),key=STAGES.index);report['reason_codes']=sorted(set(report['reason_codes'])|{'conflicting_active_reference_ids'})
        if report['state']!='approved':reasons.update(report['reason_codes'])
    hashes=dependency_hashes(bundle,req)
    for name,binding in (('boundary',req.boundary_artifact),('reference',req.reference_artifact)):
        if binding.version!=req.dataset_version or binding.sha256!=hashes[name]:block('dependency_'+name+'_version_or_hash_mismatch')
    by_reference={r['reference_id']:r for r in reports}
    for feature in sorted(req.features,key=lambda f:f.name):
        blocked=[ref for ref in sorted(feature.reference_ids) if ref not in by_reference or by_reference[ref]['state']!='approved']
        artifact_kind='boundary' if feature.name=='administrative_district' else 'reference'
        feature_reasons=[]
        if blocked:feature_reasons.append('required_references_not_approved')
        if 'dependency_'+artifact_kind+'_version_or_hash_mismatch' in reasons:feature_reasons.append('dependency_artifact_mismatch')
        if req.purpose!=purpose:feature_reasons.append('requirement_purpose_mismatch')
        feature_reports.append(dict(name=feature.name,state='blocked' if feature_reasons else 'synthetic_ready',
                                    blocked_reference_ids=blocked,reason_codes=feature_reasons))
    states={r['state'] for r in reports}
    if len(reports)!=len(req.expected):states.add('pending_evidence')
    if reasons and not any(s!='approved' for s in states):states.add('rejected')
    stage=next((s for s in STAGES if s in states),'approved')
    ready=('withdrawn' if stage=='withdrawn' else 'stale_dependency' if stage=='superseded' else
           'expired' if any('expired' in r or 'stale' in r for r in reasons) else
           'eligible' if stage=='approved' and not reasons else 'insufficient_evidence' if stage.startswith('pending_') else 'unsupported_geography')
    normalized=req.model_dump();normalized['expected']=sorted(normalized['expected'],key=lambda r:r['reference_id'])
    normalized['features']=sorted(normalized['features'],key=lambda f:f['name'])
    for feature in normalized['features']:feature['reference_ids']=sorted(feature['reference_ids'])
    return dict(schema_version='1.0.0',input_kind='synthetic_only',state=stage,readiness_state=ready,
        dataset_id=req.dataset_id,dataset_version=req.dataset_version,purpose=purpose,evaluated_at=at,
        bundle_sha256=bundle_sha256(bundle),requirements_sha256=_hash(normalized),dependency_hashes=hashes,
        reason_codes=sorted(reasons),expected_count=len(req.expected),present_count=len(reports),records=reports,features=feature_reports,
        operational_authorization=False,real_data_eligible=False,coordinate_valuation_enabled=False,real_coordinates_verified=False,
        database_accessed=False,network_accessed=False,files_written=False)


def append_review(value,*,review_id,asset_id,reviewer_id,decision,purpose,decided_at,previous_bundle=None):
    """Explicit in-memory action only. Cannot approve incomplete evidence."""
    bundle=_validated(value,previous_bundle)
    at=utc(decided_at);TypeAdapter(Use).validate_python(purpose,strict=True)
    asset=next((a for a in bundle.assets if a.id==asset_id),None)
    if asset is None:raise ValueError('Missing asset')
    verification=_latest_verification(bundle,asset.id)
    if verification is None and decision=='approved':raise ValueError('Independent verification required')
    if any(r.asset_id==asset.id and r.purpose==purpose for r in bundle.reviews):raise ValueError('Create a new asset revision for a new review')
    if decision=='approved':
        report=_record_report(bundle,asset,at,purpose,require_review=False)
        if report['state']!='approved' or reviewer_id in (asset.retrieved_by,verification.verifier_id):
            raise ValueError('Approval prerequisites not satisfied')
    review=Review(id=review_id,asset_id=asset.id,verification_id=verification.id if verification else None,purpose=purpose,decision=decision,
                  reviewer_id=reviewer_id,decided_at=at,evidence_sha256=review_evidence_sha256(asset,verification))
    data=bundle.model_dump();data['reviews'].append(review.model_dump())
    data.update(revision=bundle.revision+1,previous_sha256=bundle_sha256(bundle))
    return _validated(data,bundle)


def append_event(value,event,*,previous_bundle=None):
    bundle=_validated(value,previous_bundle)
    event=_parse(Event,event)
    data=bundle.model_dump();data['events'].append(event.model_dump())
    data.update(revision=bundle.revision+1,previous_sha256=bundle_sha256(bundle))
    return _validated(data,bundle)


def integrate_geographic_readiness(value,requirements,readiness_manifest,*,evaluated_at,purpose='public_prediction_serving',
                                  previous_bundle=None,previous_readiness_manifest=None):
    geographic=evaluate_geographic_dataset(value,requirements,evaluated_at=evaluated_at,purpose=purpose,previous_bundle=previous_bundle)
    dependency=evaluate_readiness(readiness_manifest,evaluated_at=evaluated_at,purpose=purpose,coordinate_based=True,previous_manifest=previous_readiness_manifest)
    findings=[]
    if geographic['readiness_state']!='eligible':findings.append((geographic['readiness_state'],geographic['reason_codes']))
    if dependency['state']!='eligible':findings.append((dependency['state'],dependency['reason_codes']))
    try:
        req=_requirements(requirements);manifest=_parse(Manifest,readiness_manifest)
        bundle=_parse(EvidenceBundle,value)
        at=utc(evaluated_at)
        if {f.name for f in req.features}!=set(FEATURE_KINDS):
            findings.append(('unsupported_geography',['valuation_feature_coverage_incomplete']))
        cohort=next((c for c in manifest.cohorts if c.id=='synthetic-cohort-1'),None)
        binding=cohort.geography if cohort else None
        for prefix,artifact,records in (('boundary',req.boundary_artifact,manifest.boundaries),('reference',req.reference_artifact,manifest.references)):
            record=next((r for r in records if r.id==artifact.id),None)
            if (not binding or not record or artifact.version!=record.version or artifact.sha256!=record.sha256 or artifact.evidence_id!=record.evidence_id
                    or artifact.id!=getattr(binding,prefix+'_id') or artifact.version!=getattr(binding,prefix+'_version')
                    or artifact.sha256!=getattr(binding,prefix+'_sha256')):
                findings.append(('stale_dependency',['readiness_'+prefix+'_binding_mismatch']))
            if record:
                selected_ids={e.asset_id for e in req.expected if (e.reference_type=='district_boundary')==(prefix=='boundary')}
                checks=[v for v in bundle.verifications if v.asset_id in selected_ids]
                reviews=[r for r in bundle.reviews if r.asset_id in selected_ids and r.purpose==purpose]
                if (record.verified_at is None or any(v.verified_at>record.verified_at for v in checks)
                        or (cohort and any(r.decided_at>cohort.created_at for r in reviews))):
                    findings.append(('stale_dependency',['geographic_approval_chronology_mismatch']))
    except (ValueError,TypeError,ValidationError):findings.append(('insufficient_evidence',['missing_readiness_geography_binding']))
    state=next((s for s in PRIORITY if s in {f[0] for f in findings}),'eligible')
    return dict(input_kind='synthetic_only',state=state,reason_codes=sorted({r for _,rs in findings for r in rs}),
        geographic_report=geographic,dependency_state=dependency['state'],
        operational_authorization=False,real_data_eligible=False,coordinate_valuation_enabled=False,real_coordinates_verified=False)


def _refusal(code):
    return dict(schema_version='1.0.0',input_kind='synthetic_only',state='rejected',readiness_state='unsupported_geography',
        reason_codes=[code],records=[],features=[],operational_authorization=False,real_data_eligible=False,
        coordinate_valuation_enabled=False,real_coordinates_verified=False,database_accessed=False,network_accessed=False,files_written=False)
