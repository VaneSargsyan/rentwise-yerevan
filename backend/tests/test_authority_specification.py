"""Mock authority/time/durability conformance; no operational integration."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta
import unittest
from unittest.mock import Mock, patch

from backend.app.governance.authority_contracts import (AuthoritySnapshot, TimeReading,
    CheckpointObservation, ContractPolicy)
from backend.app.governance.authority_mocks import (MockAuthorityRegistry, MockClock,
    MockStoreImage, MockExternalAnchor, MockAntiRollbackStore, MockPreFetchCoordinator, Refused)
from backend.app.governance.evidence_onboarding import TEST_ISSUER, TEST_ANCHOR
from backend.app.governance.synthetic_authorization_evidence import fixture, sign_revocation, EVALUATED_AT
from backend.app.governance.acquisition import InMemoryCollector
from backend.app.governance.operational_authorization import evaluate_operational_authorization
from backend.app.ingestion.wse_client import fetch_properties, SourceError
from backend.app.governance.readiness import fingerprint


def stamp(seconds):
    return (datetime.fromisoformat(EVALUATED_AT.replace('Z','+00:00'))+timedelta(seconds=seconds)).isoformat()


def context():
    evidence=fixture()
    authority=AuthoritySnapshot(authority_id=TEST_ISSUER,source_identity='synthetic-source-1',
        relationship='test_trusted',role='owner',purposes=['public_api_collection'],
        operations=['manual_snapshot'],scopes=['synthetic-rentals'],sequence=1,
        anchor_id=TEST_ANCHOR,anchor_epoch=1,status='active',checked_at=stamp(-1),
        not_before=stamp(-3600),valid_until=stamp(240))
    reading=TimeReading(source_id='synthetic-clock-1',basis='synthetic_test',available=True,
        wall_time=EVALUATED_AT,uncertainty_ms=0,monotonic_ns=100000000000,
        boot_id='synthetic-boot-1',valid_until=stamp(240))
    return dict(candidate=evidence['candidate'],request=evidence['request'],verifier=evidence['provider'],
        registry=MockAuthorityRegistry(authority),clock=MockClock(reading),
        store=MockAntiRollbackStore(MockStoreImage(),MockExternalAnchor()))


def advance(clock,seconds,**changes):
    current=clock.read();values=current.model_dump()
    values.update(wall_time=(_date(current.wall_time)+timedelta(seconds=seconds)).isoformat(),
                  monotonic_ns=current.monotonic_ns+int(seconds*1000000000))
    values.update(changes);clock.value=TimeReading.model_validate(values)


def _date(value):return datetime.fromisoformat(value.replace('Z','+00:00'))


def revoke(ctx):
    last=ctx['verifier'].revocations[-1]
    row=sign_revocation(dict(last.model_dump(),id='synthetic-revocation-2',sequence=2,
                            status='revoked',revoked_at=stamp(1),observed_at=stamp(2)))
    ctx['verifier']=ctx['verifier'].with_revocation(row)


class AuthoritySpecificationTests(unittest.TestCase):
    def deny(self,ctx,code=None,engine=None):
        result=(engine or MockPreFetchCoordinator()).evaluate(**ctx)
        self.assertEqual(result.report.state,'denied',result.report)
        self.assertFalse(result.report.operational_authorization);self.assertIsNone(result.lease)
        if code:self.assertIn(code,result.report.reason_codes)
        return result

    def test_valid_mock_authority_and_prefetch_execution(self):
        ctx=context();engine=MockPreFetchCoordinator();first=engine.evaluate(**ctx)
        self.assertEqual(first.report.state,'mock_eligible')
        collector=InMemoryCollector();result=engine.execute(first.lease,**ctx,collector=collector)
        self.assertEqual(result.report.state,'mock_executed');self.assertEqual(collector.calls,1)
        self.assertFalse(result.report.operational_authorization)

    def test_unknown_untrusted_and_suspended_authority(self):
        for changes,code in (({'authority_id':'synthetic-unknown'},'unknown_authority'),
                             ({'relationship':'untrusted'},'untrusted_authority'),
                             ({'status':'suspended'},'authority_suspended'),
                             ({'status':'revoked'},'authority_revoked')):
            ctx=context();ctx['registry'].snapshot=ctx['registry'].snapshot.model_copy(update=changes)
            self.deny(ctx,code)

    def test_wrong_source_purpose_operation_scope(self):
        for changes,code in (({'source_identity':'synthetic-other'},'authority_source_mismatch'),
                             ({'purposes':['ml_training']},'authority_purpose_mismatch'),
                             ({'operations':['recurring_snapshot']},'authority_operation_mismatch'),
                             ({'scopes':['synthetic-other']},'authority_scope_mismatch')):
            ctx=context();ctx['registry'].snapshot=ctx['registry'].snapshot.model_copy(update=changes)
            self.deny(ctx,code)

    def test_delegated_authority_needs_separate_evidence_binding(self):
        ctx=context();ctx['registry'].snapshot=ctx['registry'].snapshot.model_copy(update={'role':'delegate'})
        self.deny(ctx,'missing_delegation_evidence')

    def test_expired_evidence_stale_verification_and_revocation(self):
        for offset,code in ((60,'stale_revocation'),(3600,'time_attestation_expired')):
            ctx=context()
            if offset==60:
                row=ctx['verifier'].revocations[0]
                ctx['verifier']=replace(ctx['verifier'],revocations=(sign_revocation(dict(row.model_dump(),observed_at=stamp(-300))),))
            else:advance(ctx['clock'],offset)
            self.deny(ctx,code)
        ctx=context();v=ctx['verifier'].verifications[0]
        ctx['verifier']=replace(ctx['verifier'],verifications=(v.model_copy(update={'verified_at':stamp(-3600)}),))
        self.deny(ctx,'stale_verification')
        # A validly signed expired candidate is already covered by evidence tests;
        # its report must not become a capability through this coordinator.
        from backend.app.governance.synthetic_authorization_evidence import sign_candidate
        ctx=context();ctx['candidate']=sign_candidate(dict(ctx['candidate'].model_dump(),expires_at=EVALUATED_AT))
        self.deny(ctx,'evidence_expired')

    def test_revoked_evidence_denies_and_persists_watermark(self):
        ctx=context();revoke(ctx);advance(ctx['clock'],2)
        self.deny(ctx,'evidence_revoked')
        values=list(ctx['store'].image.data['evidence'].values())
        self.assertTrue(values[0]['revoked']);self.assertEqual(values[0]['sequence'],2)

    def test_revocation_snapshot_replay_after_restart_denies(self):
        ctx=context();old=ctx['verifier'];revoke(ctx);advance(ctx['clock'],2)
        self.deny(ctx,'evidence_revoked')
        ctx['verifier']=old;advance(ctx['clock'],1)
        self.deny(ctx,'revocation_rollback',engine=MockPreFetchCoordinator())

    def test_authority_suspension_rollback_after_restart_denies(self):
        ctx=context();old=ctx['registry'].snapshot
        ctx['registry'].snapshot=old.model_copy(update={'sequence':2,'status':'suspended'})
        self.deny(ctx,'authority_suspended')
        ctx['registry'].snapshot=old
        self.deny(ctx,'authority_rollback')

    def test_anchor_rotation_requires_review_and_rejects_old_anchor(self):
        ctx=context();old=ctx['registry'].snapshot
        ctx['registry'].snapshot=old.model_copy(update={'sequence':2,'anchor_epoch':2})
        self.deny(ctx,'anchor_rotation_requires_verifier_review')
        ctx['registry'].snapshot=old;self.deny(ctx,'authority_rollback')

    def test_authority_stale_and_validity_boundary(self):
        for changes in ({'checked_at':stamp(-300)},{'valid_until':EVALUATED_AT},{'not_before':stamp(1)}):
            ctx=context();ctx['registry'].snapshot=ctx['registry'].snapshot.model_copy(update=changes)
            self.deny(ctx)

    def test_clock_unavailable_untrusted_uncertain_or_disagreeing(self):
        for changes,code in (({'available':False},'trusted_time_unavailable'),
                             ({'basis':'local_system'},'trusted_time_unavailable'),
                             ({'uncertainty_ms':1001},'time_uncertainty_excessive'),
                             ({'source_id':'synthetic-other-clock'},'trusted_time_unavailable')):
            ctx=context();ctx['clock'].value=ctx['clock'].value.model_copy(update=changes)
            self.deny(ctx,code)

    def test_clock_rollback_detected_against_mock_persistence(self):
        ctx=context();self.assertEqual(MockPreFetchCoordinator().evaluate(**ctx).report.state,'mock_eligible')
        advance(ctx['clock'],-1);self.deny(ctx,'wall_clock_rollback')

    def test_clock_forward_jump_with_insufficient_monotonic_progress(self):
        ctx=context();MockPreFetchCoordinator().evaluate(**ctx)
        advance(ctx['clock'],10,monotonic_ns=ctx['clock'].value.monotonic_ns+1000000000)
        self.deny(ctx,'clock_jump_or_disagreement')

    def test_monotonic_rollback(self):
        ctx=context();MockPreFetchCoordinator().evaluate(**ctx)
        ctx['clock'].value=ctx['clock'].value.model_copy(update={'monotonic_ns':1})
        self.deny(ctx,'monotonic_clock_rollback')

    def test_storage_and_independent_anchor_unavailability(self):
        for target in ('image','anchor'):
            ctx=context();getattr(ctx['store'],target).available=False
            self.deny(ctx,'storage_unavailable')
        ctx=context();ctx['store']=None;self.deny(ctx,'mock_adapters_required')

    def test_storage_corruption_detected(self):
        ctx=context();ctx['store'].image.data['audit'].append({'corrupt':True})
        self.deny(ctx,'storage_corruption_or_rollback')

    def test_storage_rollback_detected_by_separate_anchor(self):
        ctx=context();old=ctx['store'].image.snapshot()
        MockPreFetchCoordinator().evaluate(**ctx)
        ctx['store'].image.restore(old)
        self.deny(ctx,'storage_corruption_or_rollback')

    def test_mock_restart_recovers_checkpoint_without_new_trust_bootstrap(self):
        ctx=context();first=MockPreFetchCoordinator().evaluate(**ctx)
        ctx['store']=MockAntiRollbackStore(ctx['store'].image,ctx['store'].anchor)
        advance(ctx['clock'],1)
        second=MockPreFetchCoordinator().evaluate(**ctx)
        self.assertEqual(second.report.state,'mock_eligible')
        self.assertGreater(second.report.checkpoint.revision,first.report.checkpoint.revision)

    def test_new_boot_requires_fresh_time_and_old_leases_cannot_resume(self):
        ctx=context();engine=MockPreFetchCoordinator();old=engine.evaluate(**ctx)
        advance(ctx['clock'],1,boot_id='synthetic-boot-2',monotonic_ns=0)
        result=engine.execute(old.lease,**ctx,collector=InMemoryCollector())
        self.assertEqual(result.report.state,'denied');self.assertIn('pending_boot_changed',result.report.reason_codes)
        ctx['clock'].value=ctx['clock'].value.model_copy(update={'boot_id':'synthetic-boot-1'})
        self.deny(ctx,'retired_boot_replay')

    def test_concurrent_highwater_updates_never_replace_newer_sequence(self):
        ctx=context();base=dict(authority=ctx['registry'].snapshot,clock=ctx['clock'].read(),
                                max_clock_step_ms=5000,evidence_id=ctx['candidate'].id,
                                evidence_sha256=fingerprint(ctx['candidate']))
        def update(sequence):
            try:
                ctx['store'].observe(CheckpointObservation(**base,revocation_sequence=sequence,
                    revocation_sha256=fingerprint(sequence),revoked=False))
                return 'committed'
            except Refused:return 'denied'
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(update,[2,3]))
        self.assertIn('committed',results)
        self.assertEqual(next(iter(ctx['store'].image.data['evidence'].values()))['sequence'],3)
        self.assertEqual(ctx['store'].anchor.revision,ctx['store'].image.data['revision'])

    def test_conflicting_same_revision_fails_without_partial_commit(self):
        ctx=context();store=ctx['store'];a=ctx['registry'].snapshot
        mark=CheckpointObservation(authority=a,clock=ctx['clock'].read(),max_clock_step_ms=5000)
        store.observe(mark);before=store.image.snapshot()
        changed=mark.model_copy(update={'authority':a.model_copy(update={'status':'suspended'})})
        with self.assertRaises(Refused):store.observe(changed)
        self.assertEqual(store.image.snapshot(),before)

    def test_provider_exception_and_recovery_do_not_reuse_denied_lease(self):
        ctx=context();engine=MockPreFetchCoordinator()
        with patch.object(MockAuthorityRegistry,'lookup',side_effect=RuntimeError('PRIVATE')):
            result=self.deny(ctx,'mock_dependency_failed',engine=engine)
        self.assertNotIn('PRIVATE',result.report.model_dump_json())
        self.assertEqual(engine.evaluate(**ctx).report.state,'mock_eligible')

    def test_expiration_while_pending_prevents_callback(self):
        ctx=context();engine=MockPreFetchCoordinator();old=engine.evaluate(**ctx);collector=InMemoryCollector()
        advance(ctx['clock'],30)
        result=engine.execute(old.lease,**ctx,collector=collector)
        self.assertEqual(result.report.state,'denied');self.assertIn('pending_decision_expired',result.report.reason_codes)
        self.assertEqual(collector.calls,0)

    def test_revocation_between_initial_and_final_check_prevents_callback(self):
        ctx=context();engine=MockPreFetchCoordinator();old=engine.evaluate(**ctx);collector=InMemoryCollector()
        revoke(ctx);advance(ctx['clock'],2)
        result=engine.execute(old.lease,**ctx,collector=collector)
        self.assertEqual(result.report.state,'denied');self.assertEqual(collector.calls,0)

    def test_uncertainty_reduces_remaining_monotonic_budget(self):
        ctx=context();ctx['clock'].value=ctx['clock'].value.model_copy(update={'uncertainty_ms':1000})
        result=MockPreFetchCoordinator().evaluate(**ctx)
        self.assertEqual(result.report.state,'mock_eligible')
        self.assertLessEqual(result.report.monotonic_deadline_ns-ctx['clock'].value.monotonic_ns,30000000000)

    def test_deadline_is_earliest_limit_not_latest(self):
        ctx=context();ctx['registry'].snapshot=ctx['registry'].snapshot.model_copy(update={'valid_until':stamp(5)})
        report=MockPreFetchCoordinator().evaluate(**ctx).report
        self.assertEqual(report.wall_deadline,_date(stamp(5)).isoformat(timespec='microseconds'))

    def test_delayed_authority_response_rejected(self):
        ctx=context();original=MockAuthorityRegistry.lookup
        def delayed(registry,identity):
            answer=original(registry,identity);advance(ctx['clock'],3);return answer
        with patch.object(MockAuthorityRegistry,'lookup',delayed):self.deny(ctx,'authority_response_delayed')

    def test_pending_revalidation_cannot_extend_deadline(self):
        ctx=context();engine=MockPreFetchCoordinator();old=engine.evaluate(**ctx);advance(ctx['clock'],1)
        result=engine.execute(old.lease,**ctx,collector=InMemoryCollector())
        self.assertEqual(result.report.state,'mock_executed')
        self.assertLessEqual(result.report.wall_deadline,old.report.wall_deadline)
        self.assertLessEqual(result.report.monotonic_deadline_ns,old.report.monotonic_deadline_ns)

    def test_lease_cannot_be_forged_replayed_or_used_after_coordinator_restart(self):
        ctx=context();engine=MockPreFetchCoordinator();old=engine.evaluate(**ctx)
        collector=InMemoryCollector();engine.execute(old.lease,**ctx,collector=collector)
        for coordinator,lease in ((engine,old.lease),(engine,old.report),(MockPreFetchCoordinator(),old.lease)):
            self.assertEqual(coordinator.execute(lease,**ctx,collector=collector).report.state,'denied')
        self.assertEqual(collector.calls,1)

    def test_real_source_and_network_factory_never_execute(self):
        ctx=context();ctx['request']['source']='wse';ctx['candidate']=ctx['candidate'].model_copy(update={'source':'wse'})
        with patch('requests.Session') as network,patch('socket.getaddrinfo') as dns:
            self.deny(ctx,'synthetic_source_required')
            with self.assertRaises(SourceError):fetch_properties()
        network.assert_not_called();dns.assert_not_called()
        ctx=context();engine=MockPreFetchCoordinator();old=engine.evaluate(**ctx);factory=Mock()
        result=engine.execute(old.lease,**ctx,collector=factory)
        self.assertEqual(result.report.state,'denied');factory.assert_not_called()

    def test_mock_provider_and_decisions_never_enter_operational_resolution(self):
        ctx=context();result=MockPreFetchCoordinator().evaluate(**ctx)
        for provider in (ctx['registry'],ctx['clock'],ctx['store'],result.report):
            self.assertEqual(evaluate_operational_authorization(ctx['request'],provider=provider,evaluated_at=EVALUATED_AT).decision,'deny')

    def test_unknown_clock_and_malformed_inputs_fail_closed(self):
        ctx=context();ctx['clock']=Mock();self.deny(ctx,'mock_adapters_required');ctx['clock'].read.assert_not_called()
        ctx=context();ctx['request']['secret']='PRIVATE'
        result=self.deny(ctx);self.assertNotIn('PRIVATE',result.report.model_dump_json())

    def test_network_database_and_file_io_blocked_for_mock_lifecycle(self):
        ctx=context()
        with ExitStack() as stack:
            for name in ('builtins.open','pathlib.Path.read_bytes','pathlib.Path.read_text',
                         'sqlite3.connect','requests.Session','socket.getaddrinfo','socket.create_connection'):
                stack.enter_context(patch(name,side_effect=AssertionError('unauthorized I/O')))
            engine=MockPreFetchCoordinator();old=engine.evaluate(**ctx)
            result=engine.execute(old.lease,**ctx,collector=InMemoryCollector())
            self.assertEqual(result.report.state,'mock_executed')

    def test_determinism_with_independent_mock_state(self):
        a=MockPreFetchCoordinator().evaluate(**context()).report
        b=MockPreFetchCoordinator().evaluate(**context()).report
        self.assertEqual(a,b)

    def test_clock_rollback_after_revalidation_still_prevents_callback(self):
        ctx=context();engine=MockPreFetchCoordinator();old=engine.evaluate(**ctx);now=ctx['clock'].read()
        backward=TimeReading.model_validate(dict(now.model_dump(),wall_time=stamp(-1),monotonic_ns=now.monotonic_ns-1000000000))
        collector=InMemoryCollector()
        with patch.object(MockClock,'read',side_effect=[now,now,now,backward]):
            result=engine.execute(old.lease,**ctx,collector=collector)
        self.assertEqual(result.report.state,'denied');self.assertEqual(collector.calls,0)
        self.assertIn('clock_changed_before_execution',result.report.reason_codes)

    def test_shorter_fresh_deadline_is_checked_immediately_before_callback(self):
        ctx=context();engine=MockPreFetchCoordinator();old=engine.evaluate(**ctx);now=ctx['clock'].read()
        row=ctx['verifier'].revocations[-1]
        ctx['verifier']=ctx['verifier'].with_revocation(sign_revocation(dict(row.model_dump(),
            id='synthetic-revocation-2',sequence=2,observed_at=EVALUATED_AT,valid_until=stamp(2))))
        late=TimeReading.model_validate(dict(now.model_dump(),wall_time=stamp(3),monotonic_ns=now.monotonic_ns+3000000000))
        collector=InMemoryCollector()
        with patch.object(MockClock,'read',side_effect=[now,now,now,late]):
            result=engine.execute(old.lease,**ctx,collector=collector)
        self.assertEqual(result.report.state,'denied');self.assertEqual(collector.calls,0)
        self.assertIn('pending_decision_expired',result.report.reason_codes)

    def test_checkpoint_changed_before_callback_prevents_execution(self):
        ctx=context();engine=MockPreFetchCoordinator();old=engine.evaluate(**ctx);collector=InMemoryCollector()
        with patch.object(MockAntiRollbackStore,'validate_receipt',return_value=False):
            result=engine.execute(old.lease,**ctx,collector=collector)
        self.assertEqual(result.report.state,'denied');self.assertEqual(collector.calls,0)

    def test_concurrent_verifications_serialize_checkpoint_updates(self):
        ctx=context()
        with ThreadPoolExecutor(max_workers=2) as pool:
            reports=list(pool.map(lambda _:MockPreFetchCoordinator().evaluate(**ctx).report,range(2)))
        self.assertTrue(all(r.state=='mock_eligible' for r in reports))
        self.assertEqual(ctx['store'].image.data['revision'],4)
        self.assertEqual(ctx['store'].anchor.revision,4)

    def test_rolling_back_both_trust_domains_is_not_detectable_in_this_model(self):
        ctx=context();image=ctx['store'].image;anchor=ctx['store'].anchor
        before=image.snapshot();old_revision=anchor.revision;old_hash=anchor.sha256
        MockPreFetchCoordinator().evaluate(**ctx)
        image.restore(before);anchor.revision=old_revision;anchor.sha256=old_hash
        # Explicit limit of the mock/ordinary persistence; NOT real authorization.
        report=MockPreFetchCoordinator().evaluate(**ctx).report
        self.assertEqual(report.state,'mock_eligible');self.assertFalse(report.operational_authorization)

    def test_delayed_checkpoint_validation_cannot_run_after_lease_expiry(self):
        ctx=context();engine=MockPreFetchCoordinator();old=engine.evaluate(**ctx);collector=InMemoryCollector()
        original=MockAntiRollbackStore.validate_receipt
        def delayed(store,receipt):
            answer=original(store,receipt);advance(ctx['clock'],31);return answer
        with patch.object(MockAntiRollbackStore,'validate_receipt',delayed):
            result=engine.execute(old.lease,**ctx,collector=collector)
        self.assertEqual(result.report.state,'denied');self.assertEqual(collector.calls,0)
        self.assertIn('pending_decision_expired',result.report.reason_codes)
