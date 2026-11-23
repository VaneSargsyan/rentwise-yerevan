"""Bounded public DTOs; RDF resource URNs and arbitrary text are not exposed."""
from typing import Annotated, Literal, Optional
import re
from pydantic import Field, AfterValidator
from .synthetic_schemas import StrictSchema

Category=Literal['apartment','district','metro','university','city_center','value_tier']
Relation=Literal['locatedInDistrict','nearestMetro','nearestUniversity','nearbyAmenity','hasValueTier','hasProximityObservation']
PublicID=Annotated[str,Field(pattern=r'^(apartment|district|metro|university|center|tier):[A-Za-z][A-Za-z0-9_-]{0,79}$')]
def _labels(value):
    if not value or any(re.search(r'@|<|>|\r|\n|https?:|www\.|\d{5,}',label,re.I) for label in value.values()):
        raise ValueError('Unsafe public label')
    return value


Labels=Annotated[dict[Literal['hy','en','ru'],Annotated[str,Field(min_length=1,max_length=120)]],AfterValidator(_labels)]


class ExplorerFilters(StrictSchema):
    category: Literal['all','apartment','district','metro','university','city_center','value_tier']='all'
    relationship: Literal['all','locatedInDistrict','nearestMetro','nearestUniversity','nearbyAmenity','hasValueTier','hasProximityObservation']='all'
    entity_id: Optional[PublicID]=None
    sort: Literal['id']='id'
    limit: Annotated[int,Field(ge=1,le=40)]=40


class ExplorerRelationship(StrictSchema):
    type: Relation
    path: list[Literal['locatedInDistrict','nearestMetro','nearestUniversity','nearbyAmenity','hasValueTier','hasProximityObservation','proximityTarget']]=Field(min_length=1,max_length=2)
    target_id: PublicID
    target_type: Category
    target_labels: Labels
    distance_km: Optional[Annotated[float,Field(ge=0,allow_inf_nan=False)]]=None
    unit: Optional[Literal['km']]=None
    method: Optional[Literal['Haversine straight-line']]=None


class ExplorerEntity(StrictSchema):
    id: PublicID
    type: Category
    labels: Labels
    coordinate_status: Literal['synthetic','not_applicable','unavailable']
    hypothesis_only: bool
    relationships: list[ExplorerRelationship]=Field(max_length=12)


class ExplorerResponse(StrictSchema):
    schema_version: Literal['1.0.0']='1.0.0'
    input_kind: Literal['synthetic_only']='synthetic_only'
    ontology_version: Literal['0.1.0']='0.1.0'
    fixture_version: Literal['1.0.0']='1.0.0'
    provenance: Literal['existing_schema_with_invented_explorer_fixture']='existing_schema_with_invented_explorer_fixture'
    graph_sha256: Annotated[str,Field(pattern=r'^[0-9a-f]{64}$')]
    geographic_coordinates_verified: Literal[False]=False
    operational_authorization: Literal[False]=False
    real_data_eligible: Literal[False]=False
    coordinate_valuation_enabled: Literal[False]=False
    verified_fair_market_rent: Literal[False]=False
    filters: ExplorerFilters
    categories: list[Category]=Field(min_length=6,max_length=6)
    relationship_types: list[Relation]=Field(min_length=6,max_length=6)
    entities: list[ExplorerEntity]=Field(max_length=40)
    returned_count: Annotated[int,Field(ge=0,le=40)]
    total_count: Annotated[int,Field(ge=0,le=40)]
    truncated: bool
    outcome: Literal['ready','empty']
    limitations: list[Literal['invented_entities_and_coordinates','district_assignment_is_synthetic',
        'straight_line_not_travel','uncalibrated_value_tiers','real_references_not_loaded']]
