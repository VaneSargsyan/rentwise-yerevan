"""Pure invented local planar geometry. No loaders, real data or valuation services."""
from fractions import Fraction
import hashlib
import json
from pydantic import ValidationError

from .synthetic_geometry_contracts import (Position,Coordinate,BoundaryDataset,GeographicFeatureManifest,
    DistrictResolution,ResolutionEvidence,GeographicReadiness)
from ..governance.readiness import evaluate_readiness,PRIORITY
from ..governance.readiness_manifest import Manifest
from ..governance.permission_policy import utc


def _parse(cls,value):
    return cls.model_validate(value.model_dump() if isinstance(value,cls) else value)


def _hash(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def coordinate_sha256(latitude,longitude):
    # Named axes bind against silent swaps; no numeric coercion is permitted.
    position=Position.model_validate(dict(latitude=latitude,longitude=longitude))
    return _hash(dict(latitude=position.latitude or 0.0,longitude=position.longitude or 0.0,
                      crs='EPSG:4326',axis_order='latitude_longitude'))


def _xy(position):
    return Fraction(str(position.longitude)),Fraction(str(position.latitude))


def _cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def _on(a,b,p):
    return _cross(a,b,p)==0 and min(a[0],b[0])<=p[0]<=max(a[0],b[0]) and min(a[1],b[1])<=p[1]<=max(a[1],b[1])


def _intersect(a,b,c,d):
    if _on(a,b,c) or _on(a,b,d) or _on(c,d,a) or _on(c,d,b):
        return True
    return _cross(a,b,c)*_cross(a,b,d)<0 and _cross(c,d,a)*_cross(c,d,b)<0


def _edges(ring):
    return list(zip(ring,ring[1:]))


def _ring_classify(point,ring):
    inside=False
    for a,b in _edges(ring):
        if _on(a,b,point):return 'boundary'
        if (a[1]>point[1])!=(b[1]>point[1]):
            x=a[0]+(point[1]-a[1])*(b[0]-a[0])/(b[1]-a[1])
            if x>point[0]:inside=not inside
    return 'inside' if inside else 'outside'


def _ring_valid(ring):
    if ring[0]!=ring[-1] or len(set(ring[:-1]))!=len(ring)-1:return False
    if sum(a[0]*b[1]-b[0]*a[1] for a,b in _edges(ring))==0:return False
    edges=_edges(ring)
    for i,(a,b) in enumerate(edges):
        if a==b:return False
        prior=ring[i-1] if i else ring[-2]
        if _cross(prior,a,b)==0 and (prior[0]-a[0])*(b[0]-a[0])+(prior[1]-a[1])*(b[1]-a[1])>0:
            return False
        for j,(c,d) in enumerate(edges):
            if j<=i or j==i+1 or (i==0 and j==len(edges)-1):continue
            if _intersect(a,b,c,d):return False
    return True


def _rings_intersect(first,second):
    return any(_intersect(a,b,c,d) for a,b in _edges(first) for c,d in _edges(second))


def _component_classify(point,component):
    outer,holes=component
    location=_ring_classify(point,outer)
    if location!='inside':return location
    for hole in holes:
        location=_ring_classify(point,hole)
        if location=='boundary':return 'boundary'
        if location=='inside':return 'outside'
    return 'inside'


def _topology(dataset):
    districts={}
    if sum(len(r.vertices) for d in dataset.districts for c in d.components for r in [c.exterior]+c.holes)>1000:
        raise ValueError('synthetic_geometry_complexity_limit')
    if len({d.id for d in dataset.districts})!=len(dataset.districts):raise ValueError('duplicate_district_identity')
    all_positions=[]
    for district in dataset.districts:
        components=[]
        for component in district.components:
            rings=[[ _xy(v) for v in ring.vertices] for ring in [component.exterior]+component.holes]
            all_positions.extend(p for ring in rings for p in ring)
            if not all(_ring_valid(ring) for ring in rings):raise ValueError('invalid_or_self_intersecting_ring')
            outer,holes=rings[0],rings[1:]
            for i,hole in enumerate(holes):
                if _rings_intersect(outer,hole) or _ring_classify(hole[0],outer)!='inside':raise ValueError('hole_not_strictly_inside_exterior')
                for other in holes[:i]:
                    if (_rings_intersect(hole,other) or _ring_classify(hole[0],other)!='outside'
                            or _ring_classify(other[0],hole)!='outside'):raise ValueError('intersecting_or_nested_holes')
            current=(outer,holes)
            for other in components:
                if (any(_rings_intersect(a,b) for a in [outer]+holes for b in [other[0]]+other[1])
                        or _component_classify(outer[0],other)=='inside'
                        or _component_classify(other[0][0],current)=='inside'):
                    raise ValueError('intersecting_components_in_same_district')
            components.append(current)
        districts[district.id]=components
    # This is not a spherical/antimeridian/polar boundary engine.
    xs=[p[0] for p in all_positions];ys=[p[1] for p in all_positions]
    if max(xs)-min(xs)>20 or max(ys)-min(ys)>20 or any(abs(y)>=85 for y in ys):
        raise ValueError('nonlocal_polar_or_antimeridian_geometry_unsupported')
    return districts


def _normal_ring(ring):
    positions=[(v.latitude or 0.0,v.longitude or 0.0) for v in ring.vertices[:-1]]
    # Rotate/reverse without sorting away vertex adjacency.
    candidates=[]
    for sequence in (positions,list(reversed(positions))):
        start=min(range(len(sequence)),key=lambda i:sequence[i])
        candidate=sequence[start:]+sequence[:start]
        candidates.append(candidate+[candidate[0]])
    return min(candidates)


def boundary_sha256(value):
    dataset=_parse(BoundaryDataset,value)
    _topology(dataset)
    normalized=dataset.model_dump()
    normalized['districts']=[]
    for district in sorted(dataset.districts,key=lambda d:d.id):
        components=[dict(exterior=_normal_ring(c.exterior),holes=sorted(_normal_ring(h) for h in c.holes)) for c in district.components]
        normalized['districts'].append(dict(id=district.id,components=sorted(components,key=lambda c:json.dumps(c,sort_keys=True))))
    return _hash(normalized)


def _verification_issue(verification,recorded_at):
    if verification.status=='unverified':
        return 'inconsistent_unverified_evidence' if verification.evidence_id is not None or verification.verified_at is not None else None
    if verification.evidence_id is None or verification.verified_at is None:return 'missing_synthetic_verification_evidence'
    if verification.verified_at<recorded_at:return 'verification_precedes_provenance'
    return None


def resolve_district(coordinate,boundaries,*,require_verified=True):
    """No nearest-center fallback. All boundary points remain unassigned."""
    info={}
    def result(outcome,reason,**extra):
        return DistrictResolution(outcome=outcome,reason_codes=[reason],**info,**extra)
    if type(require_verified) is not bool:return result('invalid_coordinate','invalid_verification_requirement')
    try:
        point=_parse(Coordinate,coordinate)
    except (ValueError,TypeError,ValidationError) as error:
        missing=isinstance(error,ValidationError) and any(e['type']=='missing' and e['loc'][0] in ('provenance','verification') for e in error.errors())
        return result('insufficient_evidence' if missing else 'invalid_coordinate',
                      'missing_coordinate_provenance_or_verification' if missing else 'coordinate_schema_or_crs_invalid')
    info.update(coordinate_syntactically_valid=True,coordinate_verification_status=point.verification.status,
                coordinate_sha256=coordinate_sha256(point.latitude,point.longitude))
    if info['coordinate_sha256']!=point.provenance.coordinate_sha256:
        return result('invalid_coordinate','coordinate_provenance_hash_mismatch')
    issue=_verification_issue(point.verification,point.provenance.recorded_at)
    if issue:return result('insufficient_evidence',issue)
    if require_verified and point.verification.status!='synthetic_verified':
        return result('insufficient_evidence','unverified_coordinate')
    try:
        dataset=_parse(BoundaryDataset,boundaries)
        info.update(geometry_dataset_id=dataset.id,geometry_dataset_version=dataset.version)
        topology=_topology(dataset)
        info['geometry_sha256']=boundary_sha256(dataset)
    except (ValueError,TypeError,ValidationError):
        return result('unsupported_geometry','invalid_or_unsupported_geometry')
    issue=_verification_issue(dataset.provenance.verification,dataset.provenance.recorded_at)
    if issue:return result('insufficient_evidence',issue)
    if dataset.provenance.evidence_id is None:return result('insufficient_evidence','missing_boundary_provenance')
    if (dataset.provenance.verification.status=='synthetic_verified'
            and dataset.provenance.evidence_id!=dataset.provenance.verification.evidence_id):
        return result('insufficient_evidence','boundary_verification_evidence_mismatch')
    if dataset.provenance.verification.status!='synthetic_verified':return result('unsupported_geometry','unverified_boundaries')
    inside=[];edges=[]
    for district,components in sorted(topology.items()):
        classifications=[_component_classify(_xy(point),c) for c in components]
        if 'inside' in classifications:inside.append(district)
        if 'boundary' in classifications:edges.append(district)
    evidence=ResolutionEvidence(interior_district_ids=inside,boundary_district_ids=edges)
    if len(inside)>1:return result('overlapping_districts','multiple_district_interiors',evidence=evidence)
    if edges:return result('ambiguous_boundary','point_on_boundary_no_assignment',evidence=evidence)
    if inside:return result('resolved','unique_polygon_interior',district_id=inside[0],evidence=evidence)
    return result('outside_coverage','no_polygon_interior',evidence=evidence)


def assess_geographic_readiness(coordinate,boundaries,feature_manifest,readiness_manifest,*,evaluated_at,
                                cohort_id='synthetic-cohort-1',model_id='synthetic-model-1',previous_manifest=None):
    """Bridge assertions to existing offline readiness; never enable real valuation."""
    resolution=resolve_district(coordinate,boundaries)
    readiness=evaluate_readiness(readiness_manifest,evaluated_at=evaluated_at,coordinate_based=True,cohort_id=cohort_id,model_id=model_id,previous_manifest=previous_manifest)
    findings=[]
    def add(state,code):findings.append((state,code))
    if readiness['state']!='eligible':
        for code in readiness['reason_codes']:add(readiness['state'],code)
    if resolution.outcome!='resolved':
        add('insufficient_evidence' if resolution.outcome=='insufficient_evidence' else 'unsupported_geography',resolution.reason_codes[0])
    feature_hash=None
    def optional(cls,value):
        try:return _parse(cls,value)
        except (ValueError,TypeError,ValidationError):return None
    features=optional(GeographicFeatureManifest,feature_manifest)
    point=optional(Coordinate,coordinate)
    dataset=optional(BoundaryDataset,boundaries)
    manifest=optional(Manifest,readiness_manifest)
    if features is None:
        add('insufficient_evidence','invalid_or_missing_feature_manifest')
    else:
        normalized=features.model_dump()
        normalized['features']=sorted(normalized['features'],key=lambda f:f['name'])
        normalized['required_dependencies']=sorted(normalized['required_dependencies'])
        feature_hash=_hash(normalized)
        if point is not None:
            if features.coordinate!=point:add('stale_dependency','feature_coordinate_provenance_mismatch')
            try:
                at=utc(evaluated_at)
                if point.provenance.recorded_at>at or (point.verification.verified_at and point.verification.verified_at>at):
                    add('stale_dependency','coordinate_evidence_not_yet_available')
            except (ValueError,TypeError):add('denied','invalid_evaluation_context')
        if dataset is not None:
            try:
                at=utc(evaluated_at)
                if dataset.provenance.recorded_at>at or (dataset.provenance.verification.verified_at and dataset.provenance.verification.verified_at>at):
                    add('stale_dependency','boundary_evidence_not_yet_available')
            except (ValueError,TypeError):add('denied','invalid_evaluation_context')
            try:actual_hash=boundary_sha256(dataset)
            except ValueError:actual_hash=None
            if (features.boundary.id!=dataset.id or features.boundary.version!=dataset.version
                    or (actual_hash is not None and actual_hash!=features.boundary.sha256)):
                add('stale_dependency','feature_boundary_version_or_hash_mismatch')
            if dataset.provenance.evidence_id!=features.boundary.evidence_id:
                add('stale_dependency','boundary_evidence_mismatch')
        cohort=next((c for c in manifest.cohorts if c.id==cohort_id),None) if manifest else None
        binding=cohort.geography if cohort else None
        for artifact,prefix in ((features.boundary,'boundary'),(features.references,'reference')):
            if artifact.verification_status=='withdrawn':add('withdrawn','geographic_dependency_withdrawn')
            elif artifact.verification_status!='synthetic_verified':add('unsupported_geography','unverified_or_incompatible_'+prefix)
            if artifact.coverage_status=='unknown':add('insufficient_evidence','unknown_'+prefix+'_coverage')
            if artifact.evidence_id is None:add('insufficient_evidence','missing_'+prefix+'_evidence')
            records=getattr(manifest,'boundaries' if prefix=='boundary' else 'references') if manifest else []
            record=next((r for r in records if r.id==artifact.id),None)
            if (not binding or not record or artifact.version!=record.version or artifact.sha256!=record.sha256
                    or artifact.id!=getattr(binding,prefix+'_id') or artifact.version!=getattr(binding,prefix+'_version')
                    or artifact.sha256!=getattr(binding,prefix+'_sha256')):
                add('stale_dependency','readiness_'+prefix+'_binding_mismatch')
            if record and artifact.evidence_id!=record.evidence_id:add('stale_dependency','readiness_'+prefix+'_evidence_mismatch')
    state=next((s for s in PRIORITY if s in {f[0] for f in findings}),'eligible')
    return GeographicReadiness(state=state,reason_codes=sorted({f[1] for f in findings}),resolution=resolution,
        feature_manifest_sha256=feature_hash,dependency_state=readiness['state'],dependency_reason_codes=readiness['reason_codes'])
