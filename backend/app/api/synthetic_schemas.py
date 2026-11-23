"""Strict, privacy-preserving schemas for the opt-in synthetic research API."""
from typing import Annotated, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..analytics.rental_ml import validate_features
from ..ingestion.districts import normalize_district
from ..ingestion.validation import QualityPolicy

Finite = Annotated[float, Field(allow_inf_nan=False)]
Count = Annotated[int, Field(ge=0)]
Outcome = Literal['no_detected_indicators','review_recommended','insufficient_evidence','invalid_input']
ModelName = Literal['median_baseline','linear_regression','random_forest']
MissingFeature = Literal['rooms','floor','total_floors']
POLICY = QualityPolicy()


class StrictSchema(BaseModel):
    model_config = ConfigDict(strict=True, extra='forbid', allow_inf_nan=False)


class EstimateRequest(StrictSchema):
    district: str
    area_sqm: Annotated[Finite, Field(ge=POLICY.min_area, le=POLICY.max_area)]
    rooms: Optional[Annotated[int, Field(ge=1,le=POLICY.max_rooms)]] = None
    floor: Optional[Annotated[int, Field(ge=0,le=POLICY.max_floors)]] = None
    total_floors: Optional[Annotated[int, Field(ge=1,le=POLICY.max_floors)]] = None

    @field_validator('district')
    @classmethod
    def known_district(cls,value):
        district=normalize_district(value)
        if district is None:
            raise ValueError('unsupported_district')
        return district

    @model_validator(mode='after')
    def consistent_features(self):
        validate_features(self.model_dump())
        return self


class ErrorDetail(StrictSchema):
    code: Literal['invalid_request','research_model_unavailable','research_report_unavailable']
    fields: list[Literal['district','area_sqm','rooms','floor','total_floors']] = Field(default_factory=list)


class ErrorResponse(StrictSchema):
    detail: ErrorDetail


class ResearchResponse(StrictSchema):
    input_kind: Literal['synthetic_only'] = 'synthetic_only'
    coordinate_based_valuation_supported: Literal[False] = False


class TrainingProvenance(StrictSchema):
    kind: Literal['synthetic_only']
    generator_version: str
    seed: int
    dataset_sha256: Annotated[str, Field(pattern=r'^[0-9a-f]{64}$')]


class EstimateResponse(ResearchResponse):
    estimated_monthly_rent_amd: Annotated[Finite, Field(gt=0)]
    currency: Literal['AMD']
    outcome: Literal['synthetic_research_estimate']
    model_version: str
    feature_schema_version: str
    selected_model: ModelName
    training_provenance: TrainingProvenance
    uncertainty_available: Literal[False]
    uncertainty_reason: Literal['not_estimated']
    verified_fair_market_rent: Literal[False]
    missing_features: list[MissingFeature]


class Snapshot(StrictSchema):
    ingestion_run_id: str
    authorization_id: str
    evaluated_at: str


class Metrics(StrictSchema):
    mean: Optional[Finite]
    median: Optional[Finite]
    minimum: Optional[Finite]
    maximum: Optional[Finite]
    sample_stddev: Optional[Annotated[Finite,Field(ge=0)]]


class CityStatistics(StrictSchema):
    count: Count
    monthly_rent_amd: Metrics
    monthly_rent_per_sqm_amd: Metrics


class DistrictStatistics(CityStatistics):
    district: str
    relative_rent_per_sqm_index: Optional[Finite]
    reason_codes: list[str]


class IndexDefinition(StrictSchema):
    formula: str
    baseline: str
    city_base: int
    minimum_index_records: int
    minimum_count_is_reporting_guard_not_market_threshold: Literal[True]


class Reproducibility(StrictSchema):
    dataset_sha256: Annotated[str,Field(pattern=r'^[0-9a-f]{64}$')]
    pandas_version: str
    rounding_decimals: int
    standard_deviation_ddof: Literal[1]
    quality_policy_version: int


class StatisticsResponse(ResearchResponse):
    mode: Literal['report-only']
    statistics_version: int
    snapshot: Snapshot
    unit_of_analysis: str
    input_count: Count
    included_count: Count
    excluded_count: Count
    exclusion_reason_counts: dict[str,Count]
    outcome: Literal['ready_for_synthetic_descriptive_research','empty']
    city: CityStatistics
    districts: list[DistrictStatistics]
    index_definition: IndexDefinition
    reproducibility: Reproducibility
    limitations: list[str]
    currency_conversion_performed: Literal[False]
    real_data_authorized: Literal[False]
    database_accessed: Literal[False]
    network_accessed: Literal[False]
    files_written: Literal[False]


class RiskEvidence(StrictSchema):
    # Explicit vocabulary supported by version 1 rules; never arbitrary JSON.
    field: Optional[str] = None
    fields: Optional[list[str]] = None
    numeric_value: Optional[Finite] = None
    minimum: Optional[Finite] = None
    maximum: Optional[Finite] = None
    score: Optional[Finite] = None
    reference_sample_size: Optional[Count] = None
    comparison_scope: Optional[Literal['same_district_leave_one_out']] = None
    reason_codes: Optional[list[str]] = None
    floor: Optional[Finite] = None
    total_floors: Optional[Finite] = None
    latitude: Optional[Finite] = None
    longitude: Optional[Finite] = None
    age_days: Optional[Finite] = None
    maximum_days: Optional[int] = None
    observation_occurrences: Optional[Count] = None
    listing_occurrences: Optional[Count] = None
    supported: Optional[list[str]] = None
    original_price: Optional[Finite] = None
    currency: Optional[Literal['AMD','USD']] = None
    tolerance_amd: Optional[Finite] = None
    fx_date: Optional[str] = None


class RiskSignal(StrictSchema):
    code: str
    category: Literal['data_quality','statistical_price_anomaly','evidence_gap']
    effect: Literal['invalid','review','missing']
    evidence: RiskEvidence


class CurrencyProvenance(StrictSchema):
    original_currency: Optional[Literal['AMD','USD']]
    original_price: Optional[Union[str, Finite]]
    fx_rate: Optional[Union[str, Finite]]
    fx_unit: Optional[Union[str, Finite]]
    fx_date: Optional[str]
    fx_source: Optional[str]


class PriceComparison(StrictSchema):
    classification: Literal['normal','unusually_high','unusually_low','insufficient_data','invalid_input']
    comparison_scope: Literal['same_district_leave_one_out']
    reference_sample_size: Count
    reference_median_amd_per_sqm: Optional[Finite]
    reference_mad_amd_per_sqm: Optional[Finite]
    robust_scale_amd_per_sqm: Optional[Finite]
    score: Optional[Finite]
    lower_threshold_amd_per_sqm: Optional[Finite]
    upper_threshold_amd_per_sqm: Optional[Finite]
    monthly_rent_per_sqm_amd: Optional[Finite]
    reason_codes: list[str]


class RiskResult(StrictSchema):
    source: Literal['synthetic']
    source_id: str
    listing_id: str
    observation_id: str
    ingestion_run_id: str
    authorization_id: str
    observed_at: Optional[str]
    district: Optional[str]
    currency_provenance: Optional[CurrencyProvenance]
    outcome: Outcome
    signals: list[RiskSignal]
    price_comparison: Optional[PriceComparison]
    reason_codes: list[str]


class RiskRules(StrictSchema):
    version: Literal[2]
    minimum_peers: int
    score_threshold: Finite
    stale_after_days: int
    maximum_fx_age_days: int


class RiskSemantics(StrictSchema):
    aggregate_score: Literal[False]
    priority: list[Outcome]
    currency_tolerance_amd: Finite
    quality_policy_version: int
    reference_coordinates_status: Literal['unverified']
    fraud_related_evidence_assessed: Literal[False]


class RiskResponse(ResearchResponse):
    mode: Literal['report-only']
    rules: RiskRules
    snapshot: Snapshot
    input_count: Count
    candidate_input_count: Count
    result_count: Count
    excluded_reason_counts: dict[str,Count]
    outcome_counts: dict[Outcome,Count]
    results: list[RiskResult]
    reference_eligible_count: Count
    price_reference_sha256: str
    rules_semantics: RiskSemantics
    limitations: list[str]
    currency_conversion_performed: Literal[False]
    real_data_authorized: Literal[False]
    database_accessed: Literal[False]
    network_accessed: Literal[False]
    files_written: Literal[False]
    report_sha256: str
