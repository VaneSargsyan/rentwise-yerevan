"""Invented evidence/proofs and explicit test clocks. No real permission documents."""
from .evidence_contracts import CandidateEvidence, RevocationRecord, VerificationRecord
from .evidence_onboarding import SyntheticEvidenceVerifier, TEST_ISSUER, TEST_ANCHOR, test_integrity, payload
from .readiness import fingerprint

EVALUATED_AT='2026-11-20T12:00:00Z'


def sign_candidate(values):
    body=dict(values)
    body.pop('integrity',None)
    body['integrity']=dict(algorithm='hmac-sha256-test-only',anchor_id=TEST_ANCHOR,payload_sha256='0'*64,proof='0'*64)
    body=payload(CandidateEvidence.model_validate(body))
    body['integrity']=test_integrity(body,'candidate-evidence-1.0.0')
    return CandidateEvidence.model_validate(body)


def sign_revocation(values):
    body=dict(values)
    body.pop('integrity',None)
    body['integrity']=dict(algorithm='hmac-sha256-test-only',anchor_id=TEST_ANCHOR,payload_sha256='0'*64,proof='0'*64)
    body=payload(RevocationRecord.model_validate(body))
    body['integrity']=test_integrity(body,'revocation-1.0.0')
    return RevocationRecord.model_validate(body)


def fixture():
    evidence=sign_candidate(dict(schema_version='1.0.0',input_kind='synthetic_only',
        id='synthetic-permission-document-1',issuer_id=TEST_ISSUER,
        source='synthetic',source_identity='synthetic-source-1',
        permitted_operations=['manual_snapshot'],permitted_purposes=['public_api_collection'],
        scope_id='synthetic-rentals',issued_at='2026-11-20T10:00:00Z',
        not_before='2026-11-20T10:00:00Z',expires_at='2026-11-21T10:00:00Z',
        revocation_status='not_revoked',verification_status='candidate',
        evidence_format='synthetic-hmac-json',format_version='1.0.0'))
    verification=VerificationRecord(evidence_id=evidence.id,evidence_sha256=fingerprint(evidence),
        issuer_id=TEST_ISSUER,verified_at='2026-11-20T11:45:00Z')
    revocation=sign_revocation(dict(schema_version='1.0.0',input_kind='synthetic_only',
        id='synthetic-revocation-1',evidence_id=evidence.id,evidence_sha256=fingerprint(evidence),
        issuer_id=TEST_ISSUER,sequence=1,observed_at='2026-11-20T11:59:00Z',
        valid_until='2026-11-20T12:04:00Z',status='not_revoked',revoked_at=None))
    request=dict(schema_version='1.0.0',source='synthetic',source_identity='synthetic-source-1',
        planned_run_id='synthetic-planned-run-1',purpose='public_api_collection',
        operation='manual_snapshot',scope_id='synthetic-rentals')
    return dict(candidate=evidence,request=request,evaluated_at=EVALUATED_AT,
                provider=SyntheticEvidenceVerifier((verification,),(revocation,)))
