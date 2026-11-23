"""Version 1 strict synthetic coordinate request and privacy-safe public results."""
from typing import Annotated,Literal,Optional
from pydantic import Field,model_validator
from .synthetic_schemas import StrictSchema,EstimateRequest,PriceComparison,TrainingProvenance,ErrorResponse,POLICY
from ..datasets.synthetic_geometry_contracts import Latitude,Longitude

Finite=Annotated[float,Field(allow_inf_nan=False)]
Positive=Annotated[Finite,Field(gt=0,le=1e12)]


class CoordinateValuationRequest(StrictSchema):
    latitude: Latitude
    longitude: Longitude
    area_sqm: Annotated[Finite,Field(ge=POLICY.min_area,le=POLICY.max_area)]
    rooms: Optional[Annotated[int,Field(ge=1,le=POLICY.max_rooms)]] = None
    floor: Optional[Annotated[int,Field(ge=0,le=POLICY.max_floors)]] = None
    total_floors: Optional[Annotated[int,Field(ge=1,le=POLICY.max_floors)]] = None
    asking_monthly_rent_amd: Optional[Positive] = None

    @model_validator(mode='after')
    def consistent(self):
        EstimateRequest(district='Արաբկիր',area_sqm=self.area_sqm,rooms=self.rooms,floor=self.floor,total_floors=self.total_floors)
        return self


class ContextDistance(StrictSchema):
    feature: Literal['nearest_metro_distance','nearest_university_distance','city_center_distance']
    available: bool
    distance_km: Optional[Annotated[Finite,Field(ge=0)]]
    reference_id: Optional[str]
    reference_name: Optional[str]
    unit: Literal['km'] = 'km'
    method: Literal['straight_line_haversine'] = 'straight_line_haversine'
    earth_radius_km: Literal[6371.0] = 6371.0
    rounding_decimals: Literal[3] = 3
    used_by_model: Literal[False] = False
    verification_status: Literal['synthetic_verified','unavailable']
    reason_codes: list[str]


class GeographyContext(StrictSchema):
    features: list[ContextDistance]
    value_tier: Literal['UnassessedLocationTier'] = 'UnassessedLocationTier'
    value_tier_status: Literal['uncalibrated_hypothesis_no_distance_thresholds'] = 'uncalibrated_hypothesis_no_distance_thresholds'
    coordinate_status: Literal['synthetic_verified','unavailable']
    geometry_status: Literal['synthetic_verified','unavailable']
    reference_status: Literal['synthetic_verified','unavailable']
    feature_schema_version: Literal['1.0.0'] = '1.0.0'
    ontology_version: Literal['0.1.0'] = '0.1.0'


class PublicDependencies(StrictSchema):
    dataset_version: Literal['synthetic-coordinate-cohort-1.0.0']
    membership_sha256: str
    prepared_membership_sha256: str
    dataset_sha256: str
    dependency_sha256: str
    boundary_version: str
    boundary_geometry_sha256: str
    boundary_approval_sha256: str
    reference_version: str
    reference_approval_sha256: str
    statistics_version: Literal[1] = 1
    outlier_version: Literal[1] = 1
    evaluated_at: str


class DistrictSummary(StrictSchema):
    sample_size: Annotated[int,Field(ge=0)]
    median_monthly_rent_per_sqm_amd: Optional[Finite]
    monthly_rent_sample_stddev_amd: Optional[Annotated[Finite,Field(ge=0)]]
    rent_per_sqm_sample_stddev_amd: Optional[Annotated[Finite,Field(ge=0)]]
    relative_rent_per_sqm_index: Optional[Finite]
    standard_deviation_ddof: Literal[1] = 1
    reason_codes: list[str]


class EvaluationMetrics(StrictSchema):
    sample_size: int
    property_groups: int
    mae_amd: Optional[Finite]
    rmse_amd: Optional[Finite]
    r2: Optional[Finite]
    r2_reason: Optional[str]


class ModelEvaluation(StrictSchema):
    split: Literal['GroupShuffleSplit']
    preprocessing_fit: Literal['training_only'] = 'training_only'
    selection: Literal['training_only_GroupKFold']
    train_records: int
    test_records: int
    train_groups: int
    test_groups: int
    baseline: EvaluationMetrics
    selected: EvaluationMetrics
    spatial_validation_available: Literal[False] = False
    real_world_accuracy_established: Literal[False] = False


class CoordinateEstimate(StrictSchema):
    outcome: Literal['synthetic_research_estimate']
    estimated_monthly_rent_amd: Positive
    currency: Literal['AMD']
    selected_model: Literal['median_baseline','linear_regression','random_forest']
    model_version: str
    feature_schema_version: str
    training_provenance: TrainingProvenance
    uncertainty_available: Literal[False]
    uncertainty_reason: Literal['not_estimated']
    verified_fair_market_rent: Literal[False]
    missing_features: list[Literal['rooms','floor','total_floors']]
    evaluation: ModelEvaluation


class CoordinateValuationResponse(StrictSchema):
    schema_version: Literal['1.0.0'] = '1.0.0'
    input_kind: Literal['synthetic_only'] = 'synthetic_only'
    outcome: Literal['synthetic_research_estimate','outside_coverage','ambiguous_boundary','overlapping_districts',
        'invalid_coordinate','unsupported_geometry','insufficient_evidence','blocked_dependency','insufficient_data']
    synthetic_district: Optional[str] = None
    model_district_category: Optional[str] = None
    geographic_context: Optional[GeographyContext] = None
    estimate: Optional[CoordinateEstimate] = None
    district_statistics: Optional[DistrictSummary] = None
    asking_price_comparison: Optional[PriceComparison] = None
    dependencies: Optional[PublicDependencies] = None
    missing_features: list[str] = Field(default_factory=list)
    reason_codes: list[str]
    limitations: list[str] = Field(default_factory=lambda:['invented_coordinates_and_district_mapping_only',
        'distances_are_context_not_trained_predictors','synthetic_metrics_not_real_world_accuracy',
        'no_spatial_generalization_or_uncertainty_claim','not_fair_market_valuation_or_fraud_detection'])
    operational_authorization: Literal[False] = False
    real_data_eligible: Literal[False] = False
    coordinate_valuation_enabled: Literal[False] = False
    verified_fair_market_rent: Literal[False] = False
    synthetic_coordinate_demo: Literal[True] = True


class CoordinateErrorResponse(ErrorResponse):
    operational_authorization: Literal[False] = False
    real_data_eligible: Literal[False] = False
    coordinate_valuation_enabled: Literal[False] = False
    verified_fair_market_rent: Literal[False] = False
