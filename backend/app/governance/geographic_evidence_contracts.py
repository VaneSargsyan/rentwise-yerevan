"""Strict geographic evidence assertions; this version is synthetic-only."""
from typing import Annotated, Literal, Optional
from urllib.parse import urlsplit
from pydantic import AfterValidator, Field
from .readiness_manifest import Record,Identity,SHA,Time,Version,Use
from ..datasets.synthetic_geometry_contracts import Position,BoundaryDataset

Kind=Literal['district_boundary','metro','university','city_center']
Stage=Literal['pending_evidence','pending_verification','pending_review','approved','rejected','withdrawn','superseded']


def _url(value):
    url=urlsplit(value)
    if (url.scheme!='https' or not url.hostname or url.username or url.password or url.query or url.fragment
            or any(c.isspace() for c in value)):
        raise ValueError('Public HTTPS source URL required')
    return value


URL=Annotated[str,AfterValidator(_url)]


class Source(Record):
    id: Identity
    authority_id: Identity
    authoritative_url: URL
    snapshot_sha256: SHA
    retrieved_at: Time
    retrieved_by: Identity
    identity_evidence_sha256: Optional[SHA]
    authority_evidence_sha256: Optional[SHA]


class License(Record):
    id: Identity
    source_id: Identity
    license_id: Version
    content_sha256: SHA
    evidence_sha256: Optional[SHA]
    permitted_uses: list[Use]
    effective_at: Time
    expires_at: Time
    reviewed_at: Time
    reviewed_by: Identity


class Asset(Record):
    id: Identity
    reference_id: Identity
    reference_type: Kind
    dataset_id: Identity
    dataset_version: Version
    record_version: Version
    crs: Annotated[str,Field(pattern=r'^[A-Z]{2,8}:[0-9]{1,8}$')]
    axis_order: Literal['latitude_longitude']
    semantics: Literal['district_polygon','station_representative','station_entrance','campus_representative',
                       'campus_entrance','project_defined_center']
    retrieved_at: Time
    retrieved_by: Identity
    source: Optional[Source]
    license: Optional[License]
    content_sha256: SHA
    coordinate: Optional[Position]
    boundary: Optional[BoundaryDataset]


class IndependentVerification(Record):
    id: Identity
    crs: Annotated[str,Field(pattern=r'^[A-Z]{2,8}:[0-9]{1,8}$')]
    axis_order: Literal['latitude_longitude']
    asset_id: Identity
    dataset_id: Identity
    dataset_version: Version
    record_version: Version
    content_sha256: SHA
    source: Source
    independence_evidence_sha256: Optional[SHA]
    method: Literal['independent_exact_coordinate_match','independent_boundary_crosscheck']
    coordinate: Optional[Position]
    boundary: Optional[BoundaryDataset]
    verified_at: Time
    expires_at: Time
    verifier_id: Identity
    supersedes_id: Optional[Identity] = None


class Review(Record):
    id: Identity
    asset_id: Identity
    verification_id: Optional[Identity]
    purpose: Use
    decision: Literal['approved','rejected']
    reviewer_id: Identity
    decided_at: Time
    evidence_sha256: SHA


class Event(Record):
    id: Identity
    target_kind: Literal['asset','source','license','verification','review']
    target_id: Identity
    event_type: Literal['withdrawn','superseded']
    effective_at: Time
    recorded_at: Time
    actor_id: Identity
    replacement_id: Optional[Identity] = None


class EvidenceBundle(Record):
    schema_version: Literal['1.0.0']
    input_kind: Literal['synthetic_only']
    id: Identity
    revision: Annotated[int,Field(ge=1)]
    previous_sha256: Optional[SHA] = None
    assets: list[Asset]
    verifications: list[IndependentVerification]
    reviews: list[Review]
    events: list[Event]


class ExpectedReference(Record):
    reference_id: Identity
    reference_type: Kind
    asset_id: Identity
    record_version: Version
    content_sha256: SHA


class FeatureRequirement(Record):
    name: Literal['administrative_district','nearest_metro','nearest_university','city_center']
    reference_ids: list[Identity]


class ArtifactBinding(Record):
    id: Identity
    version: Version
    sha256: SHA
    evidence_id: Identity


class CoverageRequirements(Record):
    schema_version: Literal['1.0.0']
    input_kind: Literal['synthetic_only']
    id: Identity
    version: Version
    dataset_id: Identity
    dataset_version: Version
    purpose: Use
    expected: list[ExpectedReference]
    features: list[FeatureRequirement]
    boundary_artifact: ArtifactBinding
    reference_artifact: ArtifactBinding
