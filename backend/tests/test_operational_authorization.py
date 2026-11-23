"""Offline security checks: no operational positive authorization is installed."""
from contextlib import redirect_stdout, redirect_stderr
from datetime import date
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

from backend.app.governance.acquisition import SyntheticDecisionProvider, InMemoryCollector, guard_acquisition
from backend.app.governance.synthetic_acquisition import fixture
from backend.app.governance.operational_authorization import (
    DenyOnlyProvider, OperationalDecision, AcquisitionDenied,
    evaluate_operational_authorization, require_operational_acquisition)
from backend.app.governance.acquisition_contracts import AcquisitionRequest
from backend.app.governance.readiness import fingerprint
from backend.app.ingestion.wse_client import fetch_properties, make_session, SourceError, parse_property_response
from backend.app.ingestion.exchange_rates import fetch_rate
from scripts.ingest_wse import main as ingest
from scripts.fetch_universities import main as universities

AT='2026-11-20T12:00:00Z'
ROOT=Path(__file__).resolve().parents[2]


def request(**changes):
    return dict(schema_version='1.0.0', source='wse', source_identity='wse-public-properties',
                planned_run_id='proposed-test-run', purpose='public_api_collection',
                operation='manual_snapshot', scope_id='yerevan-active-rentals', **changes)


def claimed_decision(**changes):
    req=AcquisitionRequest.model_validate(request())
    values=dict(source=req.source, source_identity=req.source_identity,
        request_sha256=fingerprint(req), purpose=req.purpose, operation=req.operation,
        scope_id=req.scope_id, authority_identity='operational-authority-unavailable',
        checked_at=AT, decision='allow', evidence_reference='untrusted-local-evidence',
        evidence_verification='authenticated', valid_from='2026-11-01T00:00:00Z',
        valid_until='2026-12-01T00:00:00Z', reason_codes=[])
    values.update(changes)
    # This is a deliberately forged local assertion; no legal evidence exists.
    return OperationalDecision(**values)


class OperationalAuthorizationTests(unittest.TestCase):
    def test_default_provider_deny(self):
        result=evaluate_operational_authorization(request(),evaluated_at=AT)
        self.assertEqual(result.decision,'deny');self.assertIn('authority_unavailable',result.reason_codes)
        self.assertFalse(result.operational_authorization)

    def test_unknown_provider_not_called(self):
        fake=Mock();result=evaluate_operational_authorization(request(),evaluated_at=AT,provider=fake)
        self.assertIn('unknown_provider',result.reason_codes);fake.decide.assert_not_called()

    def test_synthetic_positive_provider_not_operational(self):
        for provider in (SyntheticDecisionProvider(),Mock(return_value=True)):
            self.assertIn('unknown_provider',evaluate_operational_authorization(request(),evaluated_at=AT,provider=provider).reason_codes)

    def test_provider_exception_deny_sanitized(self):
        with patch.object(DenyOnlyProvider,'decide',side_effect=RuntimeError('PRIVATE_TOKEN')):
            result=evaluate_operational_authorization(request(),evaluated_at=AT)
        self.assertEqual(result.reason_codes,['provider_failed']);self.assertNotIn('PRIVATE_TOKEN',result.model_dump_json())

    def test_resolver_exception_deny(self):
        with patch('backend.app.governance.operational_authorization.resolve_operational_provider',side_effect=RuntimeError('PRIVATE')):
            self.assertEqual(evaluate_operational_authorization(request(),evaluated_at=AT).decision,'deny')

    def test_forged_allow_is_denied_even_if_all_claimed_fields_match(self):
        with patch.object(DenyOnlyProvider,'decide',return_value=claimed_decision()):
            result=evaluate_operational_authorization(request(),evaluated_at=AT)
        self.assertIn('operational_positive_not_enabled',result.reason_codes)

    def test_invalid_evidence_expiry_and_revocation(self):
        for changes,code in (({'evidence_verification':'unverified'},'unverified_evidence'),
                             ({'valid_until':AT},'expired_decision'),
                             ({'revoked':True},'revoked_decision'),
                             ({'evidence_reference':None},'unverified_evidence')):
            with self.subTest(changes=changes),patch.object(DenyOnlyProvider,'decide',return_value=claimed_decision(**changes)):
                result=evaluate_operational_authorization(request(),evaluated_at=AT)
                self.assertEqual(result.decision,'deny');self.assertIn(code,result.reason_codes)

    def test_source_purpose_operation_scope_authority_hash_and_time_binding(self):
        for changes in ({'source':'cba'},{'source_identity':'unrelated'}, {'purpose':'ml_training'},
                        {'operation':'recurring_snapshot'},{'scope_id':'unrelated'},
                        {'authority_identity':'untrusted-authority'},{'request_sha256':'0'*64},
                        {'checked_at':'2026-11-19T00:00:00Z'}):
            with self.subTest(changes=changes),patch.object(DenyOnlyProvider,'decide',return_value=claimed_decision(**changes)):
                self.assertIn('decision_binding_mismatch',evaluate_operational_authorization(request(),evaluated_at=AT).reason_codes)

    def test_invalid_validity_and_missing_bounds(self):
        for changes in ({'valid_from':None},{'valid_until':None},
                        {'valid_from':'2026-11-21T00:00:00Z'},
                        {'valid_until':'2026-10-01T00:00:00Z'}):
            with patch.object(DenyOnlyProvider,'decide',return_value=claimed_decision(**changes)):
                self.assertIn('invalid_validity',evaluate_operational_authorization(request(),evaluated_at=AT).reason_codes)

    def test_unknown_fields_and_malformed_request_sanitized(self):
        for change in ({'token':'PRIVATE_TOKEN'},{'source':'unknown'},{'operation':'PRIVATE_TOKEN'},
                       {'scope_id':'../PRIVATE_TOKEN'},{'schema_version':'future'}):
            data=request();data.update(change)
            result=evaluate_operational_authorization(data,evaluated_at=AT)
            self.assertEqual(result.reason_codes,['invalid_request']);self.assertNotIn('PRIVATE_TOKEN',result.model_dump_json())

    def test_invalid_provider_return_does_not_grant(self):
        for value in (True,{'decision':'allow'},None,Mock()):
            with patch.object(DenyOnlyProvider,'decide',return_value=value):
                self.assertEqual(evaluate_operational_authorization(request(),evaluated_at=AT).reason_codes,['invalid_provider_decision'])

    def test_source_aliases_canonicalize_and_deny(self):
        for source in ('wse','WSE',' WSE.AM '):
            data=request();data['source']=source
            self.assertEqual(evaluate_operational_authorization(data,evaluated_at=AT).decision,'deny')

    def test_no_environment_or_manifest_allow_mode(self):
        with patch.dict('os.environ',{'ALLOW_ALL':'true','RENTWISE_AUTHORIZED':'true'}):
            self.assertEqual(evaluate_operational_authorization(request(),evaluated_at=AT).decision,'deny')
        data=request();data['manifest']={'decision':'allow'}
        self.assertEqual(evaluate_operational_authorization(data,evaluated_at=AT).reason_codes,['invalid_request'])

    def test_guarded_fetch_session_and_cba_never_construct_or_use_clients(self):
        for call in (lambda:fetch_properties(),lambda:fetch_properties(Mock()),make_session,
                     lambda:fetch_rate(date(2026,11,20)),lambda:fetch_rate(date(2026,11,20),Mock())):
            with patch('requests.Session') as session,patch('socket.getaddrinfo') as dns,patch('socket.create_connection') as network:
                with self.assertRaisesRegex(SourceError,'Acquisition denied'):call()
                session.assert_not_called();dns.assert_not_called();network.assert_not_called()

    def test_supplied_session_never_touched(self):
        session=Mock();
        for call in (lambda:fetch_properties(session),lambda:fetch_rate(date(2026,11,20),session)):
            with self.assertRaises(SourceError):call()
        self.assertEqual(session.mock_calls,[])

    def test_cli_live_denies_before_collector_even_if_it_is_monkeypatched(self):
        with patch('scripts.ingest_wse.fetch_properties') as collector,patch('requests.Session') as network, \
             redirect_stderr(io.StringIO()) as error,redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ingest([]),1)
        collector.assert_not_called();network.assert_not_called()
        self.assertIn('Acquisition denied',error.getvalue());self.assertEqual(output.getvalue(),'')

    def test_cli_commit_deny_before_database(self):
        with patch('sqlite3.connect') as database,redirect_stderr(io.StringIO()):
            self.assertEqual(ingest(['--commit','--db','not-opened-test-path']),1)
        database.assert_not_called()

    def test_cli_help_has_no_acquisition_or_provider_resolution(self):
        for main in (ingest,universities):
            with patch.object(DenyOnlyProvider,'decide') as provider,redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as stopped:main(['--help'])
            self.assertEqual(stopped.exception.code,0);provider.assert_not_called()

    def test_unknown_cli_flags_are_sanitized_no_bypass(self):
        for main in (ingest,universities):
            with redirect_stderr(io.StringIO()) as output:
                with self.assertRaises(SystemExit) as stopped:main(['--allow-all','PRIVATE_TOKEN'])
            self.assertEqual(stopped.exception.code,2);self.assertNotIn('PRIVATE_TOKEN',output.getvalue())

    def test_university_cli_denies_before_requests_or_output_write(self):
        with patch('requests.post') as post,patch('pathlib.Path.write_text') as write,redirect_stderr(io.StringIO()):
            self.assertEqual(universities([]),1)
        post.assert_not_called();write.assert_not_called()

    def test_retry_calls_and_recurring_scheduler_entry_always_deny(self):
        with patch('requests.Session') as network:
            for _ in range(3):
                with self.assertRaises(SourceError):fetch_properties()
            with self.assertRaises(AcquisitionDenied):
                require_operational_acquisition('wse','wse-public-properties','yerevan-active-rentals',operation='recurring_snapshot')
        network.assert_not_called()

    def test_offline_json_decode_still_works_and_refuses_bad_schema(self):
        self.assertEqual(parse_property_response('application/json',b'[{"id":1}]'),[{'id':1}])
        for content in (b'{',b'{"data":[]}',b'[1]'):
            with self.assertRaises(SourceError):parse_property_response('application/json',content)

    def test_synthetic_positive_remains_separate_and_no_real_source_positive(self):
        collector=InMemoryCollector();self.assertTrue(guard_acquisition(**fixture(),provider=SyntheticDecisionProvider(),collector=collector).callback_executed)
        data=fixture();data['request']['source']=data['context']['source']='wse'
        self.assertFalse(guard_acquisition(**data,provider=SyntheticDecisionProvider(),collector=collector).callback_executed)
        self.assertEqual(collector.calls,1)

    def test_synthetic_collector_exception_cannot_fall_back_to_live(self):
        with patch.object(InMemoryCollector,'__call__',side_effect=RuntimeError('PRIVATE')),patch('requests.Session') as network:
            result=guard_acquisition(**fixture(),provider=SyntheticDecisionProvider(),collector=InMemoryCollector())
        self.assertEqual(result.outcome,'collector_failed');network.assert_not_called()

    def test_module_imports_and_cli_denial_without_network_library_or_browser_imports(self):
        script='''
import builtins, importlib, socket
original=builtins.__import__
def blocked(name,*args,**kwargs):
    if name.split('.')[0] in ('requests','urllib3','selenium','playwright'):
        raise AssertionError('network/browser dependency imported')
    return original(name,*args,**kwargs)
builtins.__import__=blocked
def no_network(*args,**kwargs):raise AssertionError('network activity')
socket.getaddrinfo=no_network
socket.create_connection=no_network
for name in ('backend.app.ingestion.wse_client','backend.app.ingestion.exchange_rates',
             'scripts.ingest_wse','scripts.fetch_universities'):
    importlib.import_module(name)
from scripts.ingest_wse import main
assert main([])==1
'''
        result=subprocess.run([sys.executable,'-B','-c',script],cwd=ROOT,capture_output=True,text=True,timeout=20)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertNotIn('Traceback',result.stderr)

    def test_deterministic_request_reports(self):
        self.assertEqual(evaluate_operational_authorization(request(),evaluated_at=AT),
                         evaluate_operational_authorization(request(),evaluated_at=AT))
