"""Invented evidence lifecycle only. No real evidence, DBs or network."""
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta
import unittest
from unittest.mock import Mock, patch

from backend.app.governance.evidence_contracts import FreshnessPolicy
from backend.app.governance.evidence_onboarding import (
    onboard_evidence, recheck_pending_evidence, EvidenceOnboardingSession,
    SyntheticEvidenceVerifier)
from backend.app.governance.synthetic_authorization_evidence import (
    fixture, sign_candidate, sign_revocation, EVALUATED_AT)
from backend.app.governance.readiness import fingerprint
from backend.app.governance.operational_authorization import evaluate_operational_authorization
from backend.app.ingestion.wse_client import fetch_properties, SourceError


def stamp(seconds):
    return (datetime.fromisoformat(EVALUATED_AT.replace('Z','+00:00'))+timedelta(seconds=seconds)).isoformat()


def changed(data, **changes):
    data=dict(data)
    candidate=sign_candidate(dict(data['candidate'].model_dump(),**changes))
    data['candidate']=candidate
    provider=data['provider']
    data['provider']=replace(provider,
        verifications=tuple(v.model_copy(update={'evidence_sha256':fingerprint(candidate)}) for v in provider.verifications),
        revocations=tuple(sign_revocation(dict(r.model_dump(),evidence_sha256=fingerprint(candidate))) for r in provider.revocations))
    return data


def next_revocation(data, **changes):
    provider=data['provider'];row=provider.revocations[-1]
    values=dict(row.model_dump(),id='synthetic-revocation-2',sequence=2,
                observed_at=stamp(10),valid_until=stamp(240))
    values.update(changes)
    return provider.with_revocation(sign_revocation(values))


class AuthorizationEvidenceTests(unittest.TestCase):
    def deny(self,data,code=None):
        report=onboard_evidence(**data)
        self.assertEqual(report.state,'denied',report)
        self.assertFalse(report.operational_authorization)
        self.assertIsNone(report.authenticated_evidence)
        if code:self.assertIn(code,report.reason_codes)
        return report

    def test_valid_synthetic_lifecycle_is_not_operational_authorization(self):
        report=onboard_evidence(**fixture())
        self.assertEqual(report.state,'synthetic_verified')
        self.assertIsNotNone(report.authenticated_evidence)
        self.assertFalse(report.operational_authorization)
        self.assertFalse(report.external_evidence_authenticated)
        self.assertFalse(report.real_data_eligible)

    def test_missing_issuer_and_timestamps_fail_closed(self):
        for key in ('issuer_id','issued_at','not_before','expires_at'):
            data=fixture();raw=data['candidate'].model_dump();del raw[key];data['candidate']=raw
            self.deny(data)

    def test_untrusted_issuer(self):
        self.deny(changed(fixture(),issuer_id='synthetic-untrusted-issuer'),'untrusted_issuer')

    def test_wrong_source_and_synthetic_real_escalation(self):
        data=changed(fixture(),source='wse');data['request']['source']='wse'
        self.deny(data,'synthetic_source_required')
        data=changed(fixture(),source_identity='synthetic-other-source')
        self.deny(data,'source_mismatch')

    def test_wrong_purpose_operation_and_scope(self):
        for key,value,code in (('purpose','ml_training','purpose_not_permitted'),
                               ('operation','recurring_snapshot','operation_not_permitted'),
                               ('scope_id','synthetic-other-scope','scope_mismatch')):
            data=fixture();data['request'][key]=value;self.deny(data,code)

    def test_one_purpose_never_implies_another(self):
        data=changed(fixture(),permitted_purposes=['ml_training']);self.deny(data,'purpose_not_permitted')
        data['request']['purpose']='ml_training'
        self.assertEqual(onboard_evidence(**data).state,'synthetic_verified')
        data['request']['purpose']='public_display';self.deny(data,'purpose_not_permitted')

    def test_empty_and_duplicated_permission_claims(self):
        for change in ({'permitted_purposes':[]},{'permitted_purposes':['public_api_collection']*2},
                       {'permitted_operations':[]},{'permitted_operations':['manual_snapshot']*2}):
            self.deny(changed(fixture(),**change))

    def test_expiration_exclusive_and_not_before_inclusive(self):
        self.deny(changed(fixture(),expires_at=EVALUATED_AT),'evidence_expired')
        self.deny(changed(fixture(),not_before=stamp(1)),'not_yet_valid')
        self.assertEqual(onboard_evidence(**changed(fixture(),not_before=EVALUATED_AT)).state,'synthetic_verified')

    def test_future_issuance_and_bad_date_order(self):
        self.deny(changed(fixture(),issued_at=stamp(6),not_before=stamp(6)),'future_issuance')
        self.deny(changed(fixture(),issued_at=stamp(5),not_before=stamp(5)),'not_yet_valid')
        self.deny(changed(fixture(),issued_at=stamp(-1),not_before=stamp(-2)),'invalid_evidence_dates')

    def test_evidence_max_age_boundary(self):
        data=fixture();data['policy']=FreshnessPolicy(max_evidence_age_seconds=7200)
        self.deny(data,'evidence_too_old')
        data['policy']=FreshnessPolicy(max_evidence_age_seconds=7201)
        self.assertEqual(onboard_evidence(**data).state,'synthetic_verified')

    def test_unsupported_versions_formats_and_unknown_fields(self):
        for change in ({'schema_version':'2.0.0'},{'format_version':'2.0.0'},
                       {'evidence_format':'external-approval'},{'PRIVATE':'PRIVATE_SECRET'},
                       {'source':True}):
            data=fixture();data['candidate']=dict(data['candidate'].model_dump(),**change)
            report=self.deny(data)
            self.assertNotIn('PRIVATE_SECRET',report.model_dump_json())

    def test_self_claimed_verified_evidence_is_not_authenticated(self):
        self.deny(changed(fixture(),verification_status='synthetic_verified'),'candidate_status_required')

    def test_digest_and_authenticity_proof_tampering(self):
        for field in ('payload_sha256','proof','anchor_id','algorithm'):
            data=fixture();raw=data['candidate'].model_dump()
            raw['integrity'][field]='0'*64 if field in ('payload_sha256','proof') else ('synthetic-untrusted-anchor' if field=='anchor_id' else 'unsupported')
            data['candidate']=raw;self.deny(data)

    def test_signed_payload_mutation_cannot_reuse_original_proof(self):
        data=fixture();raw=data['candidate'].model_dump();raw['scope_id']='synthetic-different'
        data['request']['scope_id']='synthetic-different';data['candidate']=raw
        self.deny(data)
        data=fixture();raw=data['candidate'].model_dump();raw['expires_at']=stamp(9000)
        data['candidate']=raw;self.deny(data,'invalid_integrity_or_authenticity')

    def test_missing_or_untrusted_provider_is_not_invoked(self):
        for provider in (None,Mock()):
            data=fixture();data['provider']=provider;self.deny(data,'trusted_synthetic_verifier_required')
            if isinstance(provider,Mock):self.assertEqual(provider.mock_calls,[])

    def test_provider_exception_is_sanitized(self):
        with patch.object(SyntheticEvidenceVerifier,'verification',side_effect=RuntimeError('PRIVATE_SECRET')):
            report=self.deny(fixture())
        self.assertNotIn('PRIVATE_SECRET',report.model_dump_json())

    def test_missing_and_stale_verification(self):
        data=fixture();data['provider']=replace(data['provider'],verifications=());self.deny(data)
        data=fixture();v=data['provider'].verifications[0]
        data['provider']=replace(data['provider'],verifications=(v.model_copy(update={'verified_at':stamp(-3600)}),))
        self.deny(data,'stale_verification')

    def test_verification_future_clock_skew_boundary(self):
        for seconds,valid in ((5,True),(6,False)):
            data=fixture();v=data['provider'].verifications[0]
            data['provider']=replace(data['provider'],verifications=(v.model_copy(update={'verified_at':stamp(seconds)}),))
            report=onboard_evidence(**data)
            self.assertEqual(report.state=='synthetic_verified',valid)

    def test_revoked_and_unknown_candidate_claims_fail_closed(self):
        for status in ('revoked','unknown'):
            self.deny(changed(fixture(),revocation_status=status),'candidate_revocation_unresolved')

    def test_missing_unknown_and_stale_revocation_records(self):
        data=fixture();data['provider']=replace(data['provider'],revocations=());self.deny(data,'missing_revocation')
        for change,code in (({'status':'unknown'},'unknown_revocation_status'),
                            ({'observed_at':stamp(-300)},'stale_revocation'),
                            ({'valid_until':EVALUATED_AT},'stale_revocation')):
            data=fixture();r=data['provider'].revocations[0]
            data['provider']=replace(data['provider'],revocations=(sign_revocation(dict(r.model_dump(),**change)),))
            self.deny(data,code)

    def test_revocation_issuer_hash_and_proof_mismatch(self):
        for change in ({'issuer_id':'synthetic-other-issuer'},{'evidence_sha256':'0'*64}):
            data=fixture();r=data['provider'].revocations[0]
            data['provider']=replace(data['provider'],revocations=(sign_revocation(dict(r.model_dump(),**change)),))
            self.deny(data,'revocation_binding_mismatch')
        data=fixture();r=data['provider'].revocations[0];raw=r.model_dump();raw['integrity']['proof']='0'*64
        data['provider']=replace(data['provider'],revocations=(type(r).model_validate(raw),))
        self.deny(data,'invalid_revocation_proof')

    def test_revocation_future_clock_skew_boundary(self):
        for seconds,valid in ((5,True),(6,False)):
            data=fixture();r=data['provider'].revocations[0]
            data['provider']=replace(data['provider'],revocations=(sign_revocation(dict(r.model_dump(),observed_at=stamp(seconds))),))
            self.assertEqual(onboard_evidence(**data).state=='synthetic_verified',valid)

    def test_bad_revocation_history_no_arbitrary_latest_selection(self):
        data=fixture();r=data['provider'].revocations[0]
        data['provider']=replace(data['provider'],revocations=(r,r));self.deny(data,'invalid_revocation_history')
        data=fixture();data['provider']=next_revocation(data,sequence=3);data['evaluated_at']=stamp(10)
        self.deny(data,'invalid_revocation_history')

    def test_explicit_revocation_blocks_pending_request(self):
        data=fixture();prior=onboard_evidence(**data)
        provider=next_revocation(data,status='revoked',revoked_at=stamp(5))
        args=dict(data,provider=provider,evaluated_at=stamp(10))
        report=recheck_pending_evidence(**args,prior_decision=prior)
        self.assertEqual(report.state,'denied');self.assertIn('evidence_revoked',report.reason_codes)

    def test_revocation_cannot_be_undone_by_a_later_not_revoked_row(self):
        data=fixture();provider=next_revocation(data,status='revoked',revoked_at=stamp(5))
        row=provider.revocations[-1]
        provider=provider.with_revocation(sign_revocation(dict(row.model_dump(),id='synthetic-revocation-3',sequence=3,
                    status='not_revoked',revoked_at=None,observed_at=stamp(11))))
        self.deny(dict(data,provider=provider,evaluated_at=stamp(11)),'evidence_revoked')

    def test_cached_decision_age_is_exclusive(self):
        data=fixture();prior=onboard_evidence(**data)
        self.assertEqual(recheck_pending_evidence(**dict(data,evaluated_at=stamp(59)),prior_decision=prior).state,'synthetic_verified')
        self.assertEqual(recheck_pending_evidence(**dict(data,evaluated_at=stamp(60)),prior_decision=prior).state,'denied')

    def test_pending_recheck_cannot_extend_validity_with_new_snapshot(self):
        data=fixture();prior=onboard_evidence(**data)
        report=recheck_pending_evidence(**dict(data,provider=next_revocation(data),evaluated_at=stamp(10)),prior_decision=prior)
        self.assertEqual(report.state,'synthetic_verified');self.assertEqual(report.valid_until,prior.valid_until)

    def test_cached_request_or_policy_substitution_is_denied(self):
        data=fixture();prior=onboard_evidence(**data);data['request']['planned_run_id']='synthetic-other-run'
        self.assertEqual(recheck_pending_evidence(**data,prior_decision=prior).state,'denied')
        data=fixture();data['policy']=FreshnessPolicy(max_decision_age_seconds=61)
        self.assertEqual(recheck_pending_evidence(**data,prior_decision=prior).state,'denied')

    def test_known_new_revocation_blocks_old_provider_snapshot(self):
        data=fixture();session=EvidenceOnboardingSession();old=session.verify(**data)
        args=dict(data,provider=next_revocation(data,status='revoked',revoked_at=stamp(5)),evaluated_at=stamp(10))
        self.assertEqual(session.verify(**args,prior_decision=old).state,'denied')
        result=session.verify(**dict(data,evaluated_at=stamp(11)),prior_decision=old)
        self.assertEqual(result.state,'denied');self.assertIn('known_revocation_cannot_be_overridden',result.reason_codes)
        self.assertNotIn('synthetic_evidence_consistent',result.reason_codes)

    def test_session_prevents_clock_and_revocation_rollback(self):
        data=fixture();session=EvidenceOnboardingSession()
        session.verify(**dict(data,provider=next_revocation(data),evaluated_at=stamp(10)))
        report=session.verify(**dict(data,evaluated_at=stamp(11)))
        self.assertIn('revocation_history_rollback',report.reason_codes)
        report=session.verify(**dict(data,provider=next_revocation(data),evaluated_at=stamp(9)))
        self.assertIn('evaluation_clock_rollback',report.reason_codes)

    def test_session_journal_cannot_be_rewritten_through_return_values(self):
        session=EvidenceOnboardingSession();report=session.verify(**fixture())
        report.reason_codes.append('external-mutation')
        self.assertNotIn('external-mutation',session.journal[0].reason_codes)
        journal=session.journal;journal[0].reason_codes.append('another-mutation')
        self.assertNotIn('another-mutation',session.journal[0].reason_codes)

    def test_no_real_acquisition_or_operational_provider_selection(self):
        data=fixture();report=onboard_evidence(**data)
        for provider in (data['provider'],report):
            self.assertEqual(evaluate_operational_authorization(data['request'],evaluated_at=EVALUATED_AT,provider=provider).decision,'deny')
        with patch('requests.Session') as network,patch('socket.getaddrinfo') as dns:
            with self.assertRaises(SourceError):fetch_properties()
        network.assert_not_called();dns.assert_not_called()

    def test_determinism_no_input_mutation(self):
        data=fixture();before=deepcopy(data)
        self.assertEqual(onboard_evidence(**data),onboard_evidence(**data));self.assertEqual(data,before)

    def test_offline_lifecycle_has_no_files_database_network_or_model_io(self):
        data=fixture()
        with patch('builtins.open',side_effect=AssertionError('file')), \
             patch('pathlib.Path.read_text',side_effect=AssertionError('file')), \
             patch('pathlib.Path.read_bytes',side_effect=AssertionError('file')), \
             patch('sqlite3.connect',side_effect=AssertionError('DB')), \
             patch('requests.Session',side_effect=AssertionError('network')), \
             patch('socket.create_connection',side_effect=AssertionError('network')):
            self.assertEqual(onboard_evidence(**data).state,'synthetic_verified')
            self.deny(dict(data,provider=None))

    def test_invalid_policy_clock_and_object_inputs(self):
        for value in ('not-a-time',None,'2026-11-20T12:00:00'):
            self.deny(dict(fixture(),evaluated_at=value))
        self.deny(dict(fixture(),policy={'max_decision_age_seconds':True}))
        fake=Mock();self.deny(dict(fixture(),candidate=fake));fake.model_dump.assert_not_called()

    def test_duplicate_revocation_identity_is_not_silently_selected(self):
        data=fixture();provider=next_revocation(data,id='synthetic-revocation-1')
        self.deny(dict(data,provider=provider,evaluated_at=stamp(10)),'invalid_revocation_history')

    def test_revocation_provider_failure_denies(self):
        with patch.object(SyntheticEvidenceVerifier,'revocation_history',side_effect=RuntimeError('PRIVATE_SECRET')):
            report=self.deny(fixture())
        self.assertNotIn('PRIVATE_SECRET',report.model_dump_json())

    def test_provider_records_require_immutable_tuples(self):
        with self.assertRaises(ValueError):SyntheticEvidenceVerifier([],[])
