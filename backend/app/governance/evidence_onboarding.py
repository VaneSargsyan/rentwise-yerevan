"""Offline synthetic verifier; no files, DBs, network, operational provider or callbacks.

HMAC uses a PUBLIC INVENTED TEST ANCHOR. It provides test consistency only, not
external identity authentication. Never register it as a real authority.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
import hashlib
import hmac
from typing import Protocol

from .acquisition_contracts import AcquisitionRequest
from .evidence_contracts import (CandidateEvidence, RevocationRecord, VerificationRecord,
    FreshnessPolicy, AuthenticatedEvidence, OnboardingReport)
from .permission_policy import utc
from .readiness import fingerprint

TEST_ISSUER = 'synthetic-authority-1'
TEST_ANCHOR = 'synthetic-public-test-anchor-1'
_TEST_KEY = b'PUBLIC-INVENTED-TEST-ANCHOR-NOT-A-PRIVATE-KEY'


def _parse(cls, value):
    if type(value) is cls:
        value = value.model_dump()
    if type(value) is not dict:
        raise ValueError('Invalid record')
    return cls.model_validate(value)


def payload(record):
    body=record.model_dump(mode='json') if hasattr(record,'model_dump') else dict(record)
    body.pop('integrity',None)
    return body


def _proof(body, domain):
    return hmac.new(_TEST_KEY, (domain+'\n'+fingerprint(body)).encode(), hashlib.sha256).hexdigest()


def test_integrity(body, domain):
    """Fixture helper, deliberately public and forgeable; synthetic data only."""
    return dict(algorithm='hmac-sha256-test-only', anchor_id=TEST_ANCHOR,
                payload_sha256=fingerprint(body), proof=_proof(body,domain))


def _valid_proof(record, domain):
    body=payload(record)
    return (record.integrity.anchor_id == TEST_ANCHOR
            and hmac.compare_digest(record.integrity.payload_sha256,fingerprint(body))
            and hmac.compare_digest(record.integrity.proof,_proof(body,domain)))


class EvidenceVerifier(Protocol):
    def verification(self, candidate: CandidateEvidence) -> VerificationRecord: ...
    def revocation_history(self, candidate: CandidateEvidence) -> tuple[RevocationRecord, ...]: ...


@dataclass(frozen=True)
class SyntheticEvidenceVerifier:
    """Fixed test registry and immutable in-memory records; no operational registration."""
    verifications: tuple[VerificationRecord, ...]
    revocations: tuple[RevocationRecord, ...]

    def __post_init__(self):
        if type(self.verifications) is not tuple or type(self.revocations) is not tuple:
            raise ValueError('Immutable record tuples required')
        object.__setattr__(self,'verifications',tuple(_parse(VerificationRecord,r) for r in self.verifications))
        object.__setattr__(self,'revocations',tuple(_parse(RevocationRecord,r) for r in self.revocations))

    def verification(self, candidate):
        records=tuple(_parse(VerificationRecord,r) for r in self.verifications)
        matching=[r for r in records if r.evidence_id==candidate.id]
        if not matching:
            raise ValueError('Missing verification')
        if any(r.issuer_id!=candidate.issuer_id or r.evidence_sha256!=fingerprint(candidate) for r in matching):
            raise ValueError('Verification binding mismatch')
        return max(matching,key=lambda r:r.verified_at)

    def revocation_history(self, candidate):
        records=tuple(_parse(RevocationRecord,r) for r in self.revocations)
        return tuple(r for r in records if r.evidence_id==candidate.id)

    def with_revocation(self, record):
        """Append-only test snapshot: old provider/records are unchanged."""
        return SyntheticEvidenceVerifier(self.verifications,self.revocations+(_parse(RevocationRecord,record),))


class _Refused(Exception):
    def __init__(self, code):self.code=code


def _require(condition, code):
    if not condition:raise _Refused(code)


def _date(value):return datetime.fromisoformat(utc(value))


def onboard_evidence(candidate, request, *, evaluated_at, provider=None, policy=None):
    """A new report at explicit test time, never a permission/operational allow."""
    info={}
    try:
        evidence=_parse(CandidateEvidence,candidate)
        req=_parse(AcquisitionRequest,request)
        rules=FreshnessPolicy() if policy is None else _parse(FreshnessPolicy,policy)
        at=_date(evaluated_at)
        info=dict(evaluated_at=utc(evaluated_at),request_sha256=fingerprint(req),
                  evidence_sha256=fingerprint(evidence),policy_sha256=fingerprint(rules))
        _require(evidence.source==req.source=='synthetic','synthetic_source_required')
        # Fixed test issuer registry; caller evidence never populates it.
        _require(evidence.issuer_id==TEST_ISSUER,'untrusted_issuer')
        _require(evidence.source_identity==req.source_identity=='synthetic-source-1','source_mismatch')
        _require(evidence.scope_id==req.scope_id=='synthetic-rentals','scope_mismatch')
        _require(bool(evidence.permitted_operations) and len(set(evidence.permitted_operations))==len(evidence.permitted_operations)
                 and req.operation in evidence.permitted_operations,'operation_not_permitted')
        _require(bool(evidence.permitted_purposes) and len(set(evidence.permitted_purposes))==len(evidence.permitted_purposes)
                 and req.purpose in evidence.permitted_purposes,'purpose_not_permitted')
        _require(evidence.verification_status=='candidate','candidate_status_required')
        _require(evidence.revocation_status=='not_revoked','candidate_revocation_unresolved')
        _require(type(provider) is SyntheticEvidenceVerifier,'trusted_synthetic_verifier_required')
        _require(_valid_proof(evidence,'candidate-evidence-1.0.0'),'invalid_integrity_or_authenticity')
        issued,start,end=map(_date,(evidence.issued_at,evidence.not_before,evidence.expires_at))
        _require(issued<=start<end,'invalid_evidence_dates')
        skew=timedelta(seconds=rules.clock_skew_seconds)
        _require(issued<=at+skew,'future_issuance')
        _require(start<=at,'not_yet_valid')
        _require(at<end,'evidence_expired')
        _require(at<issued+timedelta(seconds=rules.max_evidence_age_seconds),'evidence_too_old')
        verified=provider.verification(evidence)
        stamp=_date(verified.verified_at)
        _require(issued<=stamp<=at+skew,'invalid_verification_time')
        _require(at<stamp+timedelta(seconds=rules.max_verification_age_seconds),'stale_verification')
        history=provider.revocation_history(evidence)
        _require(bool(history),'missing_revocation')
        ordered=sorted(history,key=lambda r:r.sequence)
        _require([r.sequence for r in ordered]==list(range(1,len(ordered)+1))
                 and len({r.id for r in ordered})==len(ordered),'invalid_revocation_history')
        last_time=None
        for row in ordered:
            _require(row.issuer_id==evidence.issuer_id and row.evidence_sha256==fingerprint(evidence), 'revocation_binding_mismatch')
            _require(_valid_proof(row,'revocation-1.0.0'),'invalid_revocation_proof')
            observed=_date(row.observed_at)
            _require(issued<=observed<=at+skew and (last_time is None or last_time<=observed),'invalid_revocation_time')
            _require(observed<_date(row.valid_until),'invalid_revocation_validity')
            info.update(revocation_sequence=row.sequence,revocation_sha256=fingerprint(row))
            _require(row.status!='unknown','unknown_revocation_status')
            if row.status=='revoked':
                _require(row.revoked_at is not None,'missing_revocation_time')
                _require(issued<=_date(row.revoked_at)<=observed,'invalid_revocation_time')
                raise _Refused('evidence_revoked')
            _require(row.revoked_at is None,'inconsistent_revocation_status')
            last_time=observed
        current=ordered[-1]
        revoke_time=_date(current.observed_at)
        _require(at<revoke_time+timedelta(seconds=rules.max_revocation_age_seconds)
                 and at<_date(current.valid_until),'stale_revocation')
        until=min(end,issued+timedelta(seconds=rules.max_evidence_age_seconds),
                  stamp+timedelta(seconds=rules.max_verification_age_seconds),
                  revoke_time+timedelta(seconds=rules.max_revocation_age_seconds),
                  _date(current.valid_until),at+timedelta(seconds=rules.max_decision_age_seconds))
        return OnboardingReport(state='synthetic_verified',reason_codes=['synthetic_evidence_consistent'],
            valid_until=utc(until.isoformat()), authenticated_evidence=AuthenticatedEvidence(
                evidence_id=evidence.id,evidence_sha256=fingerprint(evidence),issuer_id=evidence.issuer_id,
                verified_at=verified.verified_at),**info)
    except _Refused as error:
        return OnboardingReport(reason_codes=[error.code],**info)
    except Exception:
        return OnboardingReport(reason_codes=['malformed_input_or_verifier_failure'],**info)


def recheck_pending_evidence(candidate, request, *, prior_decision, evaluated_at, provider=None, policy=None):
    """Immediately pre-execution recheck; cannot extend an old decision's lifetime.

    This only models a synthetic pending request. It never executes a collector.
    The caller must supply the current provider, not a frozen historical snapshot.
    """
    fresh=onboard_evidence(candidate,request,evaluated_at=evaluated_at,provider=provider,policy=policy)
    if fresh.state!='synthetic_verified':return fresh
    try:
        old=_parse(OnboardingReport,prior_decision)
        rules=FreshnessPolicy() if policy is None else _parse(FreshnessPolicy,policy)
        _require(old.state=='synthetic_verified' and old.authenticated_evidence is not None,'invalid_cached_decision')
        _require(old.request_sha256==fresh.request_sha256 and old.evidence_sha256==fresh.evidence_sha256
                 and old.policy_sha256==fresh.policy_sha256,'cached_decision_binding_mismatch')
        at=_date(evaluated_at)
        _require(old.evaluated_at is not None and old.valid_until is not None
                 and _date(old.evaluated_at)<=at<_date(old.valid_until),'stale_cached_decision')
        _require(at<_date(old.evaluated_at)+timedelta(seconds=rules.max_decision_age_seconds),'stale_cached_decision')
        _require(old.revocation_sequence is not None and fresh.revocation_sequence>=old.revocation_sequence,'revocation_history_rollback')
        if fresh.revocation_sequence==old.revocation_sequence:
            _require(fresh.revocation_sha256==old.revocation_sha256,'revocation_history_changed')
        return fresh.model_copy(update={'valid_until':min(old.valid_until,fresh.valid_until)})
    except _Refused as error:
        return OnboardingReport(reason_codes=[error.code],evaluated_at=fresh.evaluated_at)
    except Exception:
        return OnboardingReport(reason_codes=['invalid_cached_decision'],evaluated_at=fresh.evaluated_at)


class EvidenceOnboardingSession:
    """Process-local append-only reports and known-revocation rollback protection.

    Not persistent authority: callers still must supply current trusted snapshots.
    A restarted session cannot discover unseen events or authenticate real issuers.
    """
    def __init__(self):
        self._seen={}
        self._journal=[]

    @property
    def journal(self):return tuple(OnboardingReport.model_validate(r.model_dump()) for r in self._journal)

    def verify(self, candidate, request, *, evaluated_at, provider=None, policy=None, prior_decision=None):
        args=dict(evaluated_at=evaluated_at,provider=provider,policy=policy)
        report=(onboard_evidence(candidate,request,**args) if prior_decision is None else
                recheck_pending_evidence(candidate,request,prior_decision=prior_decision,**args))
        try:
            evidence=_parse(CandidateEvidence,candidate)
            old=self._seen.get(evidence.id)
            code=None
            if old:
                body,sequence,rev_hash,checked,revoked=old
                if revoked:code='known_revocation_cannot_be_overridden'
                elif report.evidence_sha256!=body:code='evidence_identity_changed'
                elif report.evaluated_at is None or report.evaluated_at<checked:code='evaluation_clock_rollback'
                elif report.revocation_sequence is None or report.revocation_sequence<sequence:code='revocation_history_rollback'
                elif report.revocation_sequence==sequence and report.revocation_sha256!=rev_hash:code='revocation_history_changed'
            if code:
                report=OnboardingReport(reason_codes=sorted(set([c for c in report.reason_codes if c!='synthetic_evidence_consistent']+[code])),evaluated_at=report.evaluated_at)
            elif report.revocation_sequence is not None:
                self._seen[evidence.id]=(report.evidence_sha256,report.revocation_sequence,
                    report.revocation_sha256,report.evaluated_at,'evidence_revoked' in report.reason_codes)
        except Exception:
            report=OnboardingReport(reason_codes=['invalid_session_input'])
        self._journal.append(OnboardingReport.model_validate(report.model_dump()))
        return report
