"""Strict synthetic dependency records. No operational permission/schema changes."""
from typing import Annotated, Literal, Optional
from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from .permission_policy import digest, utc

Identity = Annotated[str, Field(pattern=r'^synthetic-[A-Za-z0-9_-]{1,90}$')]
SHA = Annotated[str, AfterValidator(digest)]
Time = Annotated[str, AfterValidator(utc)]
Version = Annotated[str, Field(pattern=r'^[A-Za-z0-9_.-]{1,64}$')]
One = Annotated[int, Field(strict=True, ge=1, le=1)]


def _true(value):
    if value is not True:
        raise ValueError('Explicit true boolean required')
    return value


TrueFlag = Annotated[bool, Field(strict=True), AfterValidator(_true)]
Use = Literal['public_api_collection','local_analytical_storage','statistical_analysis','ml_training','public_prediction_serving']


class Record(BaseModel):
    model_config = ConfigDict(strict=True, extra='forbid', frozen=True)


class Evidence(Record):
    id: Identity
    kind: Literal['permission','reference','boundary']
    sha256: SHA
    recorded_at: Time
    reviewed_by: Identity
    review: Literal['synthetic_reviewed','unreviewed']


class Permission(Record):
    id: Identity
    evidence_id: Identity
    uses: list[Use]
    coverage_start: Time
    coverage_end: Time
    effective_at: Time
    expires_at: Time
    decided_at: Time
    decided_by: Identity
    outcome: Literal['allowed','denied']
    policy_version: One
    noncommercial_only: TrueFlag
    excludes_personal_data: TrueFlag


class PermissionEvent(Record):
    id: Identity
    grant_id: Identity
    event_type: Literal['withdrawn','superseded']
    effective_at: Time
    recorded_at: Time
    replacement_grant_id: Optional[Identity] = None


class RunMember(Record):
    observation_id: Identity
    source_id: Annotated[str,Field(pattern=r'^[1-9][0-9]{0,15}$')]
    listing_id: Annotated[str,Field(pattern=r'^synthetic:[1-9][0-9]{0,15}$')]
    material_sha256: SHA


class Run(Record):
    id: Identity
    source: Literal['synthetic']
    status: Literal['completed','incomplete']
    started_at: Time
    completed_at: Time
    observed_at: Time
    fingerprint: SHA
    accepted_members: list[RunMember]


class Observation(RunMember):
    id: Identity
    run_id: Identity
    observed_at: Time
    snapshot_schema_version: One
    outcome: Literal['accepted','rejected','quarantined']
    current_material_sha256: SHA


class ObservationEvent(Record):
    id: Identity
    observation_id: Identity
    event_type: Literal['revoked']
    effective_at: Time
    recorded_at: Time


class Verification(Record):
    id: Identity
    observation_id: Identity
    run_id: Identity
    material_sha256: SHA
    checklist_version: One
    decision_method: Literal['automated']
    checks_passed: bool
    outcome: Literal['passed','failed','needs_review']
    decided_at: Time
    valid_until: Time
    supersedes_id: Optional[Identity] = None


class Member(Record):
    observation_id: Identity
    verification_id: Identity
    run_id: Identity
    material_sha256: SHA


class Authorization(Record):
    id: Identity
    run_id: Identity
    grant_id: Identity
    purpose: Literal['statistical_analysis','ml_training']
    outcome: Literal['allowed','denied']
    policy_version: One
    evaluated_at: Time
    valid_until: Time
    members: list[Member]


class Geography(Record):
    id: Identity
    version: Version
    sha256: SHA
    evidence_id: Identity
    coordinate_status: Literal['synthetic_verified','unverified']
    verified_at: Optional[Time]
    valid_until: Time
    crs: Literal['EPSG:4326']


class GeographyBinding(Record):
    reference_id: Identity
    reference_version: Version
    reference_sha256: SHA
    boundary_id: Identity
    boundary_version: Version
    boundary_sha256: SHA


class Cohort(Record):
    id: Identity
    authorization_id: Identity
    run_id: Identity
    purpose: Literal['statistical_analysis','ml_training']
    members: list[Member]
    membership_sha256: SHA
    dataset_sha256: SHA
    created_at: Time
    valid_until: Time
    geography: Optional[GeographyBinding]


class Model(Record):
    id: Identity
    version: Version
    feature_schema_version: Version
    cohort_id: Identity
    trained_at: Time
    valid_until: Time
    training_kind: Literal['synthetic_only']
    generator_version: Version
    seed: Annotated[int,Field(ge=0,lt=2**32)]
    dataset_sha256: SHA
    cohort_membership_sha256: SHA
    geography: Optional[GeographyBinding]


COLLECTIONS = ('evidence','permissions','permission_events','runs','observations','observation_events',
               'verifications','authorizations','references','boundaries','cohorts','models')


class Manifest(Record):
    schema_version: Literal['1.0.0']
    input_kind: Literal['synthetic_only']
    id: Identity
    revision: Annotated[int,Field(ge=1)]
    previous_sha256: Optional[SHA] = None
    evidence: list[Evidence] = Field(default_factory=list)
    permissions: list[Permission] = Field(default_factory=list)
    permission_events: list[PermissionEvent] = Field(default_factory=list)
    runs: list[Run] = Field(default_factory=list)
    observations: list[Observation] = Field(default_factory=list)
    observation_events: list[ObservationEvent] = Field(default_factory=list)
    verifications: list[Verification] = Field(default_factory=list)
    authorizations: list[Authorization] = Field(default_factory=list)
    references: list[Geography] = Field(default_factory=list)
    boundaries: list[Geography] = Field(default_factory=list)
    cohorts: list[Cohort] = Field(default_factory=list)
    models: list[Model] = Field(default_factory=list)
