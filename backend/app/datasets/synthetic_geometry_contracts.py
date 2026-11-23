"""Versioned invented-coordinate/geometry contracts, never real geographic approval."""
from typing import Annotated, Literal, Optional
from pydantic import Field, model_validator
from ..governance.readiness_manifest import Record, Identity, SHA, Time, Version

VERSION='1.0.0'
Latitude=Annotated[float,Field(ge=-90,le=90,allow_inf_nan=False)]
Longitude=Annotated[float,Field(ge=-180,le=180,allow_inf_nan=False)]
Status=Literal['unverified','synthetic_verified']


class Position(Record):
    latitude: Latitude
    longitude: Longitude


class CoordinateProvenance(Record):
    id: Identity
    source: Literal['invented_fixture']
    method: Literal['synthetic_generation']
    recorded_at: Time
    coordinate_sha256: SHA


class Verification(Record):
    status: Status
    evidence_id: Optional[Identity]
    verified_at: Optional[Time]


class Coordinate(Position):
    schema_version: Literal['1.0.0']
    input_kind: Literal['synthetic_only']
    crs: Literal['EPSG:4326']
    axis_order: Literal['latitude_longitude']
    provenance: CoordinateProvenance
    verification: Verification


class Ring(Record):
    vertices: Annotated[list[Position],Field(min_length=4,max_length=200)]


class Component(Record):
    exterior: Ring
    holes: Annotated[list[Ring],Field(max_length=20)] = Field(default_factory=list)


class District(Record):
    id: Identity
    components: Annotated[list[Component],Field(min_length=1,max_length=20)]


class BoundaryProvenance(Record):
    source: Literal['invented_fixture']
    evidence_id: Optional[Identity]
    recorded_at: Time
    verification: Verification


class BoundaryDataset(Record):
    schema_version: Literal['1.0.0']
    input_kind: Literal['synthetic_only']
    id: Identity
    version: Version
    crs: Literal['EPSG:4326']
    axis_order: Literal['latitude_longitude']
    provenance: BoundaryProvenance
    districts: Annotated[list[District],Field(min_length=1,max_length=30)]


class ArtifactDependency(Record):
    id: Identity
    version: Version
    sha256: SHA
    verification_status: Literal['synthetic_verified','unverified','withdrawn','incompatible']
    coverage_status: Literal['complete_synthetic_fixture','declared_subset','unknown']
    evidence_id: Optional[Identity]


class FeatureDefinition(Record):
    name: Literal['administrative_district','nearest_metro_distance','nearest_university_distance','city_center_distance']
    method: Literal['point_in_polygon','haversine']
    unit: Literal['identifier','km']
    scope: Literal['synthetic_boundary_dataset','selected_synthetic_reference_subset']
    distance_type: Optional[Literal['straight_line']]
    earth_radius_km: Optional[Annotated[float,Field(ge=6371,le=6371,allow_inf_nan=False)]]


DEPENDENCIES=('coordinate_provenance','approved_boundaries','approved_reference_coverage',
              'source_permissions','exact_observation_membership','feature_authorization','eligible_cohort','eligible_model')


class GeographicFeatureManifest(Record):
    schema_version: Literal['1.0.0']
    input_kind: Literal['synthetic_only']
    id: Identity
    coordinate: Coordinate
    boundary: ArtifactDependency
    references: ArtifactDependency
    features: list[FeatureDefinition]
    required_dependencies: list[Literal['coordinate_provenance','approved_boundaries','approved_reference_coverage',
        'source_permissions','exact_observation_membership','feature_authorization','eligible_cohort','eligible_model']]

    @model_validator(mode='after')
    def definitions(self):
        expected={'administrative_district','nearest_metro_distance','nearest_university_distance','city_center_distance'}
        if len(self.features)!=4 or {f.name for f in self.features}!=expected:
            raise ValueError('Complete explicit feature definitions required')
        for feature in self.features:
            district=feature.name=='administrative_district'
            if ((district and (feature.method!='point_in_polygon' or feature.unit!='identifier'
                    or feature.distance_type is not None or feature.earth_radius_km is not None or feature.scope!='synthetic_boundary_dataset'))
                or (not district and (feature.method!='haversine' or feature.unit!='km'
                    or feature.distance_type!='straight_line' or feature.earth_radius_km!=6371 or feature.scope!='selected_synthetic_reference_subset'))):
                raise ValueError('Incompatible feature semantics')
        if len(self.required_dependencies)!=len(DEPENDENCIES) or set(self.required_dependencies)!=set(DEPENDENCIES):
            raise ValueError('Required dependencies cannot be omitted')
        return self


class ResolutionEvidence(Record):
    interior_district_ids: list[Identity] = Field(default_factory=list)
    boundary_district_ids: list[Identity] = Field(default_factory=list)
    algorithm: Literal['exact_rational_planar_ray_casting'] = 'exact_rational_planar_ray_casting'


class DistrictResolution(Record):
    schema_version: Literal['1.0.0'] = '1.0.0'
    input_kind: Literal['synthetic_only'] = 'synthetic_only'
    outcome: Literal['resolved','outside_coverage','ambiguous_boundary','overlapping_districts',
                     'invalid_coordinate','unsupported_geometry','insufficient_evidence']
    district_id: Optional[Identity] = None
    geometry_dataset_id: Optional[Identity] = None
    geometry_dataset_version: Optional[Version] = None
    geometry_sha256: Optional[SHA] = None
    coordinate_sha256: Optional[SHA] = None
    coordinate_verification_status: Optional[Status] = None
    coordinate_syntactically_valid: bool = False
    evidence: ResolutionEvidence = Field(default_factory=ResolutionEvidence)
    reason_codes: list[str]
    independently_verified_coordinates: Literal[False] = False
    real_data_eligible: Literal[False] = False
    coordinate_valuation_enabled: Literal[False] = False

    @model_validator(mode='after')
    def district_only_when_resolved(self):
        if (self.outcome=='resolved') != (self.district_id is not None):
            raise ValueError('District identifier requires unambiguous resolution')
        return self


class GeographicReadiness(Record):
    schema_version: Literal['1.0.0'] = '1.0.0'
    input_kind: Literal['synthetic_only'] = 'synthetic_only'
    state: Literal['eligible','denied','withdrawn','expired','insufficient_evidence','stale_dependency','unsupported_geography']
    reason_codes: list[str]
    resolution: DistrictResolution
    feature_manifest_sha256: Optional[SHA] = None
    dependency_state: Optional[str] = None
    dependency_reason_codes: list[str] = Field(default_factory=list)
    operational_authorization: Literal[False] = False
    real_data_eligible: Literal[False] = False
    real_coordinates_verified: Literal[False] = False
    coordinate_valuation_enabled: Literal[False] = False
    distances_calculated: Literal[False] = False
