"""Source assessment contracts only: invented rows, hard-denied reads, no import."""
from contextlib import ExitStack,redirect_stdout
from copy import deepcopy
from datetime import date
from decimal import Decimal
import io,json,unittest
from unittest.mock import Mock,patch
from backend.app.ingestion import wse_import_readiness as contract
from backend.app.ingestion.wse_client import parse_property_response,read_fixture,SourceError,fetch_properties
from backend.app.ingestion.exchange_rates import ExchangeRate,fetch_rate
from backend.app.ingestion.wse_pipeline import process_properties
from scripts.preview_wse_readiness import main


class WseReadinessTests(unittest.TestCase):
    def test_strict_local_json_array_and_content_type(self):
        self.assertEqual(parse_property_response('application/json; charset=utf-8','[{"id":1}]'),[{'id':1}])
        for mime,payload in (('text/html; comment=application/json','[]'),('application/jsonp','[]'),('application/json','{"data":[]}'),('application/json','[1]')):
            with self.assertRaises(SourceError):parse_property_response(mime,payload)
    def test_duplicate_json_members_nonfinite_and_bad_encoding_rejected(self):
        for payload in ('[{"id":1,"id":2}]','[{"price":NaN}]','[{"price":Infinity}]','[{"nested":{"id":1,"id":2}}]',b'\xff','{'):
            with self.assertRaises(SourceError) as error:parse_property_response('application/json',payload)
            self.assertNotIn('nested',str(error.exception));self.assertNotIn('price',str(error.exception))
    def test_existing_approved_synthetic_fixture_still_parses(self):
        from pathlib import Path
        rows=read_fixture(Path(__file__).parent/'fixtures/wse/synthetic_properties.json')
        self.assertEqual(len(rows),11);self.assertEqual(process_properties(rows).summary['accepted'],1)
    def test_normalized_version_identity_floor_zero_and_provenance(self):
        report=contract.preview_fixture();r=report['records'][0]['record']
        self.assertEqual(r['schema_version'],contract.VERSION);self.assertEqual(r['source_listing_id'],'1')
        self.assertEqual(r['floor'],0);self.assertEqual(r['district'],'Արաբկիր');self.assertEqual(r['monthly_rent_amd'],250000.)
        self.assertIsNone(r['authorization_reference']);self.assertIsNone(r['source_url']);self.assertIsNone(r['condition'])
        self.assertEqual(r['source_provenance']['coordinate_status'],'unverified');self.assertFalse(report['real_data_eligible']);self.assertFalse(report['import_executed'])
        self.assertEqual(report['records'][0]['outcome'],'quarantined')
    def test_missing_floor_and_coordinates_remain_none(self):
        row=contract.preview_fixture('missing-data')['records'][0]
        self.assertIsNone(row['record']['floor']);self.assertIsNone(row['record']['latitude']);self.assertIsNone(row['record']['longitude'])
        self.assertIn('missing_coordinates',row['reason_codes']);self.assertEqual(row['outcome'],'rejected')
    def test_unknown_currency_never_assumes_amd(self):
        row=contract.preview_fixture('missing-data')['records'][1]
        self.assertIsNone(row['record']['original_currency']);self.assertIsNone(row['record']['monthly_rent_amd'])
        self.assertIn('unsupported_or_missing_currency',row['reason_codes'])
    def test_usd_conversion_preserves_evidence_without_double_conversion(self):
        report=contract.preview_fixture('usd-conversion');r=report['records'][0]['record']
        self.assertEqual(r['original_price'],'500');self.assertEqual(r['original_currency'],'USD');self.assertEqual(r['monthly_rent_amd'],200000.)
        self.assertEqual(r['fx_rate'],'400');self.assertEqual(r['fx_unit'],'1');self.assertEqual(r['fx_date'],'2026-11-01');self.assertEqual(report['rate_evidence_kind'],'synthetic_test_evidence')
        with self.assertRaises(ValueError):contract.NormalizedWseListing.model_validate(dict(r,monthly_rent_amd=80000000.))
    def test_missing_fx_never_leaves_usd_in_amd(self):
        report=contract._preview(contract.fixture('usd-conversion'));row=report['records'][0]
        self.assertIsNone(row['record']['monthly_rent_amd']);self.assertEqual(row['record']['original_currency'],'USD');self.assertIn('missing_cba_rate',row['reason_codes'])
    def test_stale_or_future_fx_refused(self):
        batch=contract.fixture('usd-conversion')
        for day in (date(2026,10,1),date(2026,11,2)):
            with self.assertRaises(ValueError):contract._preview(batch,ExchangeRate(Decimal('400'),Decimal('1'),day))
    def test_amd_schema_rejects_second_conversion_fields(self):
        r=contract.preview_fixture()['records'][0]['record']
        with self.assertRaises(ValueError):contract.NormalizedWseListing.model_validate(dict(r,fx_rate='400'))
        with self.assertRaises(ValueError):contract.NormalizedWseListing.model_validate(dict(r,monthly_rent_amd=500000.))
    def test_missing_required_invalid_numeric_and_unknown_district(self):
        for change,code in (({'id':None},'invalid_or_missing_id'),({'area':0},'nonpositive_area'),({'rooms':True},'invalid_or_missing_rooms'),({'price':float('inf')},'invalid_or_missing_price'),({'district':'UNSUPPORTED'},'unknown_district')):
            batch=contract.fixture('valid-amd');batch['rows'][0].update(change);row=contract._preview(batch)['records'][0]
            self.assertIn(code,row['reason_codes']);self.assertIn(row['outcome'],('rejected','quarantined'))
    def test_floor_inconsistency_and_price_extremes_route_to_review_not_fraud(self):
        for change,code in (({'floor':10,'total_floors':4},'floor_inconsistency'),({'price':100000000},'extreme_rent'),({'area':3},'implausible_area')):
            batch=contract.fixture('valid-amd');batch['rows'][0].update(change);report=contract._preview(batch)
            self.assertIn(code,report['records'][0]['reason_codes']);self.assertNotIn('fraud',json.dumps(report))
    def test_duplicate_source_ids_and_possible_physical_duplicate_preserved(self):
        report=contract.preview_fixture('duplicates');self.assertEqual(len(report['records']),4)
        for row in report['records'][:3]:self.assertIn('duplicate_source_id',row['reason_codes'])
        self.assertTrue(all(row['outcome']=='quarantined' for row in report['records']))
        self.assertTrue(any('possible_duplicate_property' in r['reason_codes'] for r in report['records']))
    def test_long_term_monthly_and_scope_evidence_not_invented(self):
        report=contract.preview_fixture('scope-privacy')
        self.assertIn('missing_or_unsupported_long_term_evidence',report['records'][0]['reason_codes']);self.assertIsNone(report['records'][0]['record'])
        self.assertIn('missing_or_unsupported_monthly_period',report['records'][1]['reason_codes'])
        self.assertEqual(report['records'][3]['outcome'],'excluded');self.assertIsNone(report['records'][3]['record'])
    def test_privacy_fields_and_unverified_text_never_retained_or_hashed(self):
        batch=contract.fixture('valid-amd');batch['rows'][0].update(contact='PRIVATE_A',condition='PRIVATE_A',source_url='https://invalid.example/PRIVATE_A')
        report=contract._preview(batch);batch['rows'][0].update(contact='PRIVATE_B',condition='PRIVATE_B',source_url='https://invalid.example/PRIVATE_B')
        self.assertEqual(report,contract._preview(batch));self.assertNotIn('PRIVATE',json.dumps(report));self.assertIsNone(report['records'][0]['record']['condition'])
    def test_chronology_timezone_schema_and_bounds(self):
        for change in ({'observed_at':'2026-11-21T00:00:00Z'},{'observed_at':'2026-11-01'},{'input_kind':'real'},{'schema_version':'future'},{'rows':[{}]*1001}):
            batch=contract.fixture('valid-amd');batch.update(change)
            with self.assertRaises(ValueError):contract._preview(batch)
    def test_preview_is_deterministic_and_input_immutable(self):
        batch=contract.fixture('valid-amd');before=deepcopy(batch)
        self.assertEqual(contract._preview(batch),contract._preview(batch));self.assertEqual(batch,before)
        for name in contract.CASES:self.assertFalse(contract.preview_fixture(name)['import_executed'])
    def intent(self,**changes):return dict(batch_id='planned-import-contract-test',requested_purposes=['local_analytical_storage','cleaning_transformation'],authorization_reference=None,**changes)
    def test_deny_before_any_dataset_reader_or_writer(self):
        reader=Mock(side_effect=AssertionError('Must not read'))
        result=contract.assess_import_intent(self.intent(),reader)
        self.assertEqual(result['decision'],'deny');self.assertIn('missing_authorization_evidence',result['reason_codes']);reader.assert_not_called()
        self.assertFalse(result['reader_called']);self.assertFalse(result['import_executed'])
    def test_reference_metadata_cannot_authorize_and_unsupported_purpose_denies(self):
        request=self.intent();request['authorization_reference']='private-evidence:SYNTHETIC_NOT_AUTHORITY'
        result=contract.assess_import_intent(request);self.assertEqual(result['decision'],'deny');self.assertIn('authority_unavailable',result['reason_codes'])
        for purposes in (['public_api_collection'],['ml_training'],['public_display'],['redistribution'],['local_analytical_storage']):
            request=self.intent();request['requested_purposes']=purposes
            self.assertIn('invalid_import_intent',contract.assess_import_intent(request)['reason_codes'])
    def test_cli_allowlist_and_safe_diagnostics(self):
        with redirect_stdout(io.StringIO()) as output:self.assertEqual(main(['--scenario','all']),0)
        self.assertEqual(len(json.loads(output.getvalue())['reports']),5)
        with redirect_stdout(io.StringIO()) as output:
            with self.assertRaises(SystemExit) as stopped:main(['--fixture','PRIVATE_PATH'])
        self.assertEqual(stopped.exception.code,2);self.assertNotIn('PRIVATE_PATH',output.getvalue())
    def test_no_network_database_real_fixture_or_model_io(self):
        with ExitStack() as stack:
            for name in ('sqlite3.connect','socket.getaddrinfo','socket.create_connection','requests.Session','requests.post','pathlib.Path.read_text','pathlib.Path.read_bytes','joblib.load','joblib.dump'):
                stack.enter_context(patch(name,side_effect=AssertionError('forbidden I/O')))
            for name in contract.CASES:contract.preview_fixture(name)
            reader=Mock();self.assertEqual(contract.assess_import_intent(self.intent(),reader)['decision'],'deny');reader.assert_not_called()
            for call in (fetch_properties,lambda:fetch_rate(date(2026,11,1))):
                with self.assertRaises(SourceError):call()

    def test_exact_original_decimal_text_is_not_reconstructed_from_float(self):
        batch=contract.fixture('valid-amd');batch['rows'][0]['price']='250000.123456789'
        record=contract._preview(batch)['records'][0]['record']
        self.assertEqual(record['original_price'],'250000.123456789')

    def test_normalized_fx_date_requires_valid_covered_calendar_date(self):
        record=contract.preview_fixture('usd-conversion')['records'][0]['record']
        for day in ('not-a-date','2026-11-02','2026-10-01'):
            with self.assertRaises(ValueError):contract.NormalizedWseListing.model_validate(dict(record,fx_date=day))
