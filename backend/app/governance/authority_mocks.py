"""Isolated authority/time/checkpoint simulator. Never a production provider.

Every positive is synthetic-only; no files, DB, network or operational resolution.
Independent-anchor durability and trust are assumptions simulated in memory.
"""
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timedelta
from threading import RLock

from .authority_contracts import (AuthoritySnapshot, TimeReading, ContractPolicy,
    CheckpointObservation, CheckpointReceipt, MockDecision)
from .acquisition_contracts import AcquisitionRequest
from .acquisition import InMemoryCollector
from .evidence_contracts import CandidateEvidence
from .evidence_onboarding import (EvidenceOnboardingSession, SyntheticEvidenceVerifier, TEST_ANCHOR)
from .permission_policy import utc
from .readiness import fingerprint


def _parse(cls, value):
    if type(value) is cls:value=value.model_dump()
    if type(value) is not dict:raise Refused('invalid_contract_input')
    return cls.model_validate(value)


def _date(value):return datetime.fromisoformat(utc(value))


def _upper(clock):return _date(clock.wall_time)+timedelta(milliseconds=clock.uncertainty_ms)


class Refused(ValueError):pass


def _require(value,code):
    if not value:raise Refused(code)


class MockAuthorityRegistry:
    def __init__(self,snapshot):self.snapshot=_parse(AuthoritySnapshot,snapshot)
    def lookup(self,authority_id):
        _require(authority_id==self.snapshot.authority_id,'unknown_authority')
        return _parse(AuthoritySnapshot,self.snapshot)


class MockClock:
    def __init__(self,reading):self.value=_parse(TimeReading,reading)
    def read(self):return _parse(TimeReading,self.value)


class MockStoreImage:
    """Fault-injectable mocked persistence; not real durable storage."""
    def __init__(self):
        self.lock=RLock();self.available=True
        self.data=dict(revision=0,authorities={},evidence={},clock=None,retired_boots=[],audit=[])
    def snapshot(self):
        with self.lock:return deepcopy(self.data)
    def restore(self,data):
        with self.lock:self.data=deepcopy(data)


class MockExternalAnchor:
    """A separate mock trust domain. Rolling both domains back is undetectable."""
    def __init__(self):
        self.lock=RLock();self.available=True;self.revision=0
        self.sha256=fingerprint(MockStoreImage().data)


class MockAntiRollbackStore:
    def __init__(self,image,anchor):self.image=image;self.anchor=anchor
    def _check(self):
        _require(type(self.image) is MockStoreImage and type(self.anchor) is MockExternalAnchor,'invalid_storage_adapter')
        _require(self.image.available and self.anchor.available,'storage_unavailable')
        _require(self.image.data['revision']==self.anchor.revision and fingerprint(self.image.data)==self.anchor.sha256,'storage_corruption_or_rollback')
    def validate_receipt(self,receipt):
        with self.anchor.lock,self.image.lock:
            self._check()
            return receipt.revision==self.anchor.revision and receipt.sha256==self.anchor.sha256
    def observe(self,observation):
        mark=_parse(CheckpointObservation,observation)
        with self.anchor.lock,self.image.lock:
            self._check();data=deepcopy(self.image.data);a=mark.authority;c=mark.clock
            previous=data['authorities'].get(a.authority_id)
            if previous:
                _require(a.sequence>=previous['sequence'] and a.anchor_epoch>=previous['anchor_epoch'],'authority_rollback')
                _require(a.sequence!=previous['sequence'] or fingerprint(a)==previous['sha256'],'authority_revision_conflict')
                _require(previous['status']!='revoked' or a.status=='revoked','known_authority_revocation')
            data['authorities'][a.authority_id]=dict(sequence=a.sequence,anchor_epoch=a.anchor_epoch,
                sha256=fingerprint(a),status=a.status)
            old_clock=data['clock']
            _require(c.boot_id not in data['retired_boots'],'retired_boot_replay')
            if old_clock:
                _require(_upper(c)>=_date(old_clock['upper']),'wall_clock_rollback')
                if c.boot_id==old_clock['boot_id']:
                    _require(c.monotonic_ns>=old_clock['monotonic_ns'],'monotonic_clock_rollback')
                    wall_ms=(_upper(c)-_date(old_clock['upper'])).total_seconds()*1000
                    mono_ms=(c.monotonic_ns-old_clock['monotonic_ns'])/1000000
                    _require(abs(wall_ms-mono_ms)<=mark.max_clock_step_ms,'clock_jump_or_disagreement')
                else:data['retired_boots'].append(old_clock['boot_id'])
            data['clock']=dict(upper=utc(_upper(c).isoformat()),boot_id=c.boot_id,monotonic_ns=c.monotonic_ns)
            if mark.evidence_id is not None:
                _require(mark.evidence_sha256 is not None and mark.revocation_sequence is not None
                         and mark.revocation_sha256 is not None,'incomplete_evidence_checkpoint')
                key=a.authority_id+'|'+mark.evidence_id;old=data['evidence'].get(key)
                if old:
                    _require(old['evidence_sha256']==mark.evidence_sha256,'evidence_identity_changed')
                    _require(mark.revocation_sequence>=old['sequence'],'revocation_rollback')
                    _require(mark.revocation_sequence!=old['sequence'] or mark.revocation_sha256==old['sha256'],'revocation_revision_conflict')
                    _require(not old['revoked'] or mark.revoked,'known_evidence_revocation')
                data['evidence'][key]=dict(evidence_sha256=mark.evidence_sha256,sequence=mark.revocation_sequence,
                    sha256=mark.revocation_sha256,revoked=mark.revoked)
            data['revision']+=1
            data['audit'].append(dict(revision=data['revision'],previous_sha256=self.anchor.sha256,
                                      observation_sha256=fingerprint(mark)))
            digest=fingerprint(data)
            # One lock domain simulates atomic image + external-anchor commit.
            # A real implementation needs a reviewed crash-consistency protocol.
            self.image.data=data;self.anchor.revision=data['revision'];self.anchor.sha256=digest
            return CheckpointReceipt(revision=data['revision'],sha256=digest)


@dataclass(frozen=True)
class MockLease:
    owner: object
    serial: int


@dataclass(frozen=True)
class MockAssessment:
    report: MockDecision
    lease: object = None


class MockPreFetchCoordinator:
    """Single coordinator's process-local leases; mock checkpoints may outlive it.

    No live dependency factory is accepted. The only executable collector is the
    existing fixed in-memory test double; all operational flags stay false.
    """
    def __init__(self):
        self._owner=object();self._issued={};self._serial=0;self._used=set()
        self._evidence=EvidenceOnboardingSession();self._lock=RLock()

    def _time(self,clock,policy):
        reading=_parse(TimeReading,clock.read())
        _require(reading.available and reading.basis=='synthetic_test'
                 and reading.source_id=='synthetic-clock-1','trusted_time_unavailable')
        _require(reading.uncertainty_ms<=policy.max_uncertainty_ms,'time_uncertainty_excessive')
        _require(_upper(reading)<_date(reading.valid_until),'time_attestation_expired')
        return reading

    def evaluate(self,candidate,request,*,registry,clock,store,verifier,policy=None):
        try:
            req=_parse(AcquisitionRequest,request);evidence=_parse(CandidateEvidence,candidate)
            rules=ContractPolicy() if policy is None else _parse(ContractPolicy,policy)
            _require(req.source==evidence.source=='synthetic','synthetic_source_required')
            _require(type(registry) is MockAuthorityRegistry and type(clock) is MockClock
                     and type(store) is MockAntiRollbackStore and type(verifier) is SyntheticEvidenceVerifier,'mock_adapters_required')
            before=self._time(clock,rules)
            authority=_parse(AuthoritySnapshot,registry.lookup(evidence.issuer_id))
            _require(authority.authority_id==evidence.issuer_id and authority.relationship=='test_trusted','untrusted_authority')
            _require(authority.source_identity==req.source_identity==evidence.source_identity,'authority_source_mismatch')
            _require(authority.role=='owner' or authority.delegation_evidence_id is not None,'missing_delegation_evidence')
            _require(req.purpose in authority.purposes,'authority_purpose_mismatch')
            _require(req.operation in authority.operations,'authority_operation_mismatch')
            _require(req.scope_id in authority.scopes,'authority_scope_mismatch')
            after=self._time(clock,rules)
            _require(after.boot_id==before.boot_id and after.monotonic_ns>=before.monotonic_ns,'clock_changed_during_check')
            elapsed=(after.monotonic_ns-before.monotonic_ns)/1000000
            _require(elapsed<=rules.max_response_ms,'authority_response_delayed')
            _require(_date(after.wall_time)>=_date(before.wall_time),'wall_clock_rollback')
            wall_ms=(_date(after.wall_time)-_date(before.wall_time)).total_seconds()*1000
            _require(abs(wall_ms-elapsed)<=rules.max_clock_step_ms,'clock_jump_or_disagreement')
            upper=_upper(after);lower=_date(after.wall_time)-timedelta(milliseconds=after.uncertainty_ms)
            _require(_date(authority.not_before)<=lower and upper<_date(authority.valid_until),'authority_validity_unknown')
            _require(_date(authority.checked_at)<=lower and upper<_date(authority.checked_at)+timedelta(seconds=rules.freshness.max_revocation_age_seconds),'authority_verification_stale')
            observation=dict(authority=authority,clock=after,max_clock_step_ms=rules.max_clock_step_ms)
            store.observe(CheckpointObservation(**observation))
            _require(authority.status=='active','authority_'+authority.status)
            _require(authority.anchor_id==TEST_ANCHOR and authority.anchor_epoch==1,'anchor_rotation_requires_verifier_review')
            _require(lower>=_date(evidence.not_before),'evidence_not_before_uncertain')
            checked=self._evidence.verify(evidence,req,evaluated_at=utc(upper.isoformat()),provider=verifier,policy=rules.freshness)
            receipt=None
            if checked.revocation_sequence is not None:
                receipt=store.observe(CheckpointObservation(**observation,evidence_id=evidence.id,
                    evidence_sha256=fingerprint(evidence),revocation_sequence=checked.revocation_sequence,
                    revocation_sha256=checked.revocation_sha256,revoked='evidence_revoked' in checked.reason_codes))
            _require(checked.state=='synthetic_verified',checked.reason_codes[0])
            _require(receipt is not None,'missing_evidence_checkpoint')
            final=self._time(clock,rules)
            _require(final.boot_id==after.boot_id and final.monotonic_ns>=after.monotonic_ns
                     and _date(final.wall_time)>=_date(after.wall_time),'clock_changed_during_verification')
            _require((final.monotonic_ns-before.monotonic_ns)/1000000<=rules.max_response_ms,'verification_response_delayed')
            _require(abs((_date(final.wall_time)-_date(after.wall_time)).total_seconds()*1000
                         -(final.monotonic_ns-after.monotonic_ns)/1000000)<=rules.max_clock_step_ms,'clock_jump_or_disagreement')
            deadline=min(_date(checked.valid_until),_date(authority.valid_until),_date(after.valid_until),
                _date(authority.checked_at)+timedelta(seconds=rules.freshness.max_revocation_age_seconds),
                _date(final.valid_until),upper+timedelta(milliseconds=rules.max_lease_ms))
            _require(_upper(final)<deadline,'decision_expired')
            mono_deadline=final.monotonic_ns+int((deadline-_upper(final)).total_seconds()*1000000000)
            report=MockDecision(state='mock_eligible',reason_codes=['synthetic_contract_consistent'],
                wall_deadline=utc(deadline.isoformat()),monotonic_deadline_ns=mono_deadline,
                issued_wall=final.wall_time,issued_monotonic_ns=final.monotonic_ns,boot_id=final.boot_id,
                request_sha256=fingerprint(req),evidence_sha256=fingerprint(evidence),policy_sha256=fingerprint(rules),
                authority_sha256=fingerprint(authority),checkpoint=receipt)
            with self._lock:
                self._serial+=1;lease=MockLease(self._owner,self._serial);self._issued[lease.serial]=report
            return MockAssessment(report,lease)
        except Refused as error:
            return MockAssessment(MockDecision(reason_codes=[str(error)]))
        except Exception:
            return MockAssessment(MockDecision(reason_codes=['mock_dependency_failed']))

    def execute(self,lease,candidate,request,*,registry,clock,store,verifier,collector,policy=None):
        try:
            with self._lock:
                _require(type(lease) is MockLease and lease.owner is self._owner
                         and lease.serial in self._issued and lease.serial not in self._used,'invalid_or_used_mock_lease')
                old=self._issued[lease.serial];self._used.add(lease.serial)
            _require(type(collector) is InMemoryCollector,'in_memory_test_collector_required')
            current=self.evaluate(candidate,request,registry=registry,clock=clock,store=store,verifier=verifier,policy=policy)
            _require(current.report.state=='mock_eligible',current.report.reason_codes[0])
            with self._lock:self._used.add(current.lease.serial)
            fresh=current.report
            _require(old.request_sha256==fresh.request_sha256 and old.evidence_sha256==fresh.evidence_sha256
                     and old.policy_sha256==fresh.policy_sha256,'pending_binding_changed')
            _require(old.authority_sha256==fresh.authority_sha256,'pending_authority_changed')
            _require(old.boot_id==fresh.boot_id,'pending_boot_changed')
            _require(store.validate_receipt(fresh.checkpoint),'checkpoint_changed_before_execution')
            reading=self._time(clock,ContractPolicy() if policy is None else _parse(ContractPolicy,policy))
            _require(reading.boot_id==fresh.boot_id and reading.monotonic_ns>=fresh.issued_monotonic_ns
                     and _date(reading.wall_time)>=_date(fresh.issued_wall),'clock_changed_before_execution')
            _require(abs((_date(reading.wall_time)-_date(fresh.issued_wall)).total_seconds()*1000
                         -(reading.monotonic_ns-fresh.issued_monotonic_ns)/1000000)
                     <=(ContractPolicy() if policy is None else _parse(ContractPolicy,policy)).max_clock_step_ms,'clock_jump_or_disagreement')
            _require(_upper(reading)<min(_date(old.wall_deadline),_date(fresh.wall_deadline))
                     and reading.monotonic_ns<min(old.monotonic_deadline_ns,fresh.monotonic_deadline_ns),'pending_decision_expired')
            try:collector()
            except Exception:
                return MockAssessment(MockDecision(reason_codes=['mock_collector_failed'],callback_executed=True))
            report=fresh.model_copy(update=dict(state='mock_executed',callback_executed=True,
                wall_deadline=min(old.wall_deadline,fresh.wall_deadline),
                monotonic_deadline_ns=min(old.monotonic_deadline_ns,fresh.monotonic_deadline_ns)))
            return MockAssessment(report)
        except Refused as error:
            return MockAssessment(MockDecision(reason_codes=[str(error)]))
        except Exception:
            return MockAssessment(MockDecision(reason_codes=['mock_dependency_failed']))
