"""Temporary synthetic journals only; no operational inventory or acquisition."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack,redirect_stdout,redirect_stderr
import io,json,sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.app.datasets.synthetic_inventory import Batch,Observation,Removal,initial_batch,listing_key
from backend.app.db import synthetic_inventory as store
from backend.app.db import synthetic_reviews as reviews
from backend.app.research import create_research_app
from backend.app.governance.operational_authorization import evaluate_operational_authorization
from scripts.manage_synthetic_inventory import main,scenario

URL='/api/research/synthetic/inventory'


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'synthetic-inventory-test.sqlite3'
        store.initialize(self.path);store.seed(self.path);self.id=listing_key('1')
        self.client=TestClient(create_research_app(inventory_db_path=self.path),base_url='http://127.0.0.1',client=('127.0.0.1',1))
        self.client.__enter__();self.addCleanup(self.client.__exit__,None,None,None)
    def state(self):return store.detail(self.path,self.id)['listing']
    def replay(self,name):
        batch=scenario(self.path,name);return store.apply_batch(self.path,batch,at=batch.captured_at)
    def cleanup(self,day,op='synthetic-cleanup',dry=False):
        return store.cleanup(self.path,at=f'2026-11-{day:02d}T13:00:00Z',operation_id=op,expected_revisions=store.revisions(self.path),dry_run=dry)
    def dump(self):
        with store.connection(self.path) as c:return '\n'.join(c.iterdump())
    def stale(self):self.replay('absence-1');self.replay('absence-2');self.cleanup(3)
    def archived(self):self.stale();self.replay('absence-3');self.cleanup(9,'synthetic-archive')

    def test_seed_determinism_and_idempotency(self):
        before=self.dump();self.assertTrue(store.seed(self.path)['replayed']);self.assertEqual(before,self.dump())
        p=Path(self.tmp.name)/'synthetic-inventory-other.sqlite3';store.initialize(p);store.seed(p)
        self.assertEqual(store.listing(p),store.listing(self.path))
    def test_identity_uses_source_key_not_price_or_area(self):
        rows=store.listing(self.path)['listings'];self.assertEqual(len({r['id'] for r in rows}),3)
        self.assertEqual(listing_key('1'),self.id);self.assertNotEqual(listing_key('2'),self.id)
        self.assertEqual({r['source_identity'] for r in rows},{'synthetic-inventory-demo'})
    def test_duplicate_observations_deduplicate(self):
        b=scenario(self.path,'restore');b=b.model_copy(update={'observations':b.observations+(b.observations[0],)})
        result=store.apply_batch(self.path,b,at=b.captured_at)
        self.assertEqual(result['duplicate_observations'],1);self.assertEqual(result['records'],3)
    def test_conflicting_duplicate_and_provenance_rejected(self):
        base=initial_batch().model_dump();o=base['observations'][0]
        base['observations']=(o,dict(o,monthly_rent_amd=1.0))
        with self.assertRaises(ValueError):Batch.model_validate(base)
        base=initial_batch().model_dump();base['source_identity']='real'
        with self.assertRaises(ValueError):Batch.model_validate(base)
        with self.assertRaises(ValueError):Observation(source_listing_id='wse-real',district='Արաբկիր',monthly_rent_amd=1.,area_sqm=1.)
    def test_repeated_presence_updates_same_record(self):
        before=self.state();self.replay('restore');after=self.state()
        self.assertEqual(store.listing(self.path)['total'],3);self.assertGreater(after['last_seen_at'],before['last_seen_at']);self.assertEqual(after['revision'],1)
    def test_one_absence_never_stales_or_archives(self):
        self.replay('absence-1');result=self.cleanup(2)
        self.assertEqual(result['changes'],[]);self.assertEqual(result['retentions'][0]['reason_code'],'insufficient_qualifying_absences');self.assertEqual(self.state()['status'],'active')
    def test_partial_absence_does_not_count(self):
        self.replay('partial');self.cleanup(12)
        self.assertEqual(self.state()['status'],'active');self.assertEqual(self.state()['absence_dates'],[])
    def test_failed_runs_do_not_retire(self):
        self.replay('failed');self.cleanup(13)
        self.assertEqual(self.state()['status'],'active');self.assertEqual(self.state()['last_reason'],'failed_snapshot_no_retirement')
    def test_temporary_source_error_is_not_listing_unavailability(self):
        self.replay('temporary-error');self.cleanup(14)
        self.assertEqual(self.state()['status'],'active');self.assertEqual(self.state()['last_reason'],'temporary_error_no_retirement')
    def test_incomplete_evidence_breaks_consecutive_streak(self):
        self.replay('absence-1');self.replay('partial');self.assertEqual(self.state()['absence_dates'],[])
    def test_two_absences_then_cleanup_stale(self):
        self.stale();self.assertEqual(self.state()['status'],'stale_candidate');self.assertEqual(len(self.state()['absence_dates']),2)
    def test_archive_requires_stale_then_new_evidence_and_minimum_age(self):
        self.stale();before=self.dump();self.cleanup(8,'synthetic-no-new-evidence')
        self.assertEqual(self.state()['status'],'stale_candidate')
        self.replay('absence-3');self.cleanup(9,'synthetic-archive')
        self.assertEqual(self.state()['status'],'archived');self.assertEqual(self.state()['last_seen_at'],initial_batch().captured_at.replace('Z','.000000+00:00'))
        self.assertTrue(before)
    def test_minimum_age_blocks_early_archive(self):
        self.stale();b=scenario(self.path,'absence-3').model_copy(update={'captured_at':'2026-11-04T12:00:00Z'})
        store.apply_batch(self.path,b,at=b.captured_at);self.cleanup(4,'synthetic-too-early')
        self.assertEqual(self.state()['status'],'stale_candidate')
    def test_archived_restores_only_complete_positive_available_evidence(self):
        self.archived();b=scenario(self.path,'restore').model_copy(update={'outcome':'partial'})
        store.apply_batch(self.path,b,at=b.captured_at);self.assertEqual(self.state()['status'],'archived')
        b=scenario(self.path,'unavailable').model_copy(update={'id':'synthetic-strong-restore','operation_id':'synthetic-strong-restore','observations':initial_batch().observations})
        store.apply_batch(self.path,b,at=b.captured_at);self.assertEqual(self.state()['status'],'active');self.assertEqual(self.state()['absence_dates'],[])
    def test_temporary_listing_unavailability_and_return(self):
        b=scenario(self.path,'unavailable').model_copy(update={'captured_at':'2026-11-02T12:00:00Z'})
        store.apply_batch(self.path,b,at=b.captured_at);self.assertEqual(self.state()['status'],'temporarily_unavailable')
        self.replay('restore');self.assertEqual(self.state()['status'],'active')
    def test_explicit_removal_is_conservative_stale_only(self):
        self.replay('removal');self.cleanup(15)
        self.assertEqual(self.state()['status'],'stale_candidate');self.assertTrue(self.state()['explicit_removal']);self.assertEqual(self.state()['last_evidence_reference'],'synthetic-explicit-removal')
    def test_conflicting_or_unknown_removal_rejected(self):
        b=scenario(self.path,'removal').model_dump();b['removals']=(dict(source_listing_id='2',evidence_reference='synthetic-removal'),)
        with self.assertRaises(ValueError):Batch.model_validate(b)
        b=scenario(self.path,'removal').model_copy(update={'removals':(Removal(source_listing_id='99',evidence_reference='synthetic-unknown'),)})
        before=self.dump()
        with self.assertRaises(store.Error):store.apply_batch(self.path,b,at=b.captured_at)
        self.assertEqual(before,self.dump())
    def test_stale_snapshot_cannot_reverse_newer_presence(self):
        self.replay('restore');before=self.dump();b=scenario(self.path,'absence-1')
        with self.assertRaises(store.Error):store.apply_batch(self.path,b,at='2026-11-11T12:00:00Z')
        self.assertEqual(before,self.dump())
    def test_future_snapshot_rejected(self):
        b=scenario(self.path,'restore')
        with self.assertRaises(store.Error):store.apply_batch(self.path,b,at='2026-11-09T12:00:00Z')
    def test_dry_run_is_byte_identical_and_matches_execution(self):
        self.replay('absence-1');self.replay('absence-2');before=self.path.read_bytes();dump=self.dump()
        preview=self.cleanup(3,dry=True);self.assertEqual(before,self.path.read_bytes());self.assertEqual(dump,self.dump())
        real=self.cleanup(3);self.assertEqual(preview['changes'],real['changes'])
    def test_cleanup_unchanged_evidence_is_idempotent(self):
        self.stale();before=self.state();r=self.cleanup(3,'synthetic-repeat-cleanup')
        self.assertEqual(r['changes'],[]);self.assertEqual(before,self.state())
    def test_duplicate_operation_replays_without_new_events(self):
        b=scenario(self.path,'absence-1');store.apply_batch(self.path,b,at=b.captured_at);before=self.dump()
        self.assertTrue(store.apply_batch(self.path,b,at=b.captured_at)['replayed']);self.assertEqual(before,self.dump())
        changed=b.model_copy(update={'evidence_reference':'synthetic-other-evidence'})
        with self.assertRaises(store.Error):store.apply_batch(self.path,changed,at=b.captured_at)
    def test_cleanup_request_replay_and_payload_conflict(self):
        self.stale();before=self.dump();self.assertTrue(self.cleanup(3)['replayed']);self.assertEqual(before,self.dump())
        with self.assertRaises(store.Error):self.cleanup(4)
    def test_revision_conflict_is_atomic(self):
        b=scenario(self.path,'absence-1').model_copy(update={'expected_revisions':{}});before=self.dump()
        with self.assertRaises(store.Error):store.apply_batch(self.path,b,at=b.captured_at)
        self.assertEqual(before,self.dump())
    def test_injected_event_failure_rolls_back_batch_and_state(self):
        b=scenario(self.path,'absence-1');before=self.dump();original=store._append
        def fail(*args,**kwargs):original(*args,**kwargs);raise RuntimeError('injected')
        with patch.object(store,'_append',side_effect=fail):
            with self.assertRaises(RuntimeError):store.apply_batch(self.path,b,at=b.captured_at)
        self.assertEqual(before,self.dump())
    def test_concurrent_different_batches_allow_one_winner(self):
        a=scenario(self.path,'absence-1');b=a.model_copy(update={'id':'synthetic-concurrent','operation_id':'synthetic-concurrent'})
        def apply(batch):
            try:store.apply_batch(self.path,batch,at=batch.captured_at);return True
            except store.Error:return False
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(apply,(a,b)))
        self.assertEqual(sum(results),1);self.assertEqual(self.state()['revision'],1)
    def test_concurrent_same_operation_is_exactly_once(self):
        b=scenario(self.path,'absence-1')
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(lambda _:store.apply_batch(self.path,b,at=b.captured_at),(1,2)))
        self.assertEqual(sum(not r['replayed'] for r in results),1);self.assertEqual(self.state()['revision'],1)
    def test_persistence_after_application_restart(self):
        self.archived()
        with TestClient(create_research_app(inventory_db_path=self.path),base_url='http://127.0.0.1',client=('127.0.0.1',2)) as c:
            self.assertEqual(c.get(URL+'/'+self.id).json()['listing']['status'],'archived')
    def test_all_tables_append_only(self):
        with store.connection(self.path,True) as c:
            for table in ('inventory_listings','inventory_batches','inventory_events','inventory_operations','inventory_schema'):
                for sql in (f'DELETE FROM {table}',f'UPDATE {table} SET rowid=rowid'):
                    with self.assertRaises(sqlite3.IntegrityError):c.execute(sql)
    def test_review_database_history_unchanged_by_inventory_archive(self):
        p=Path(self.tmp.name)/'synthetic-review-separate.sqlite3';reviews.initialize(p);reviews.seed(p)
        rid=reviews.listing(p)['reviews'][0]['id'];reviews.update(p,rid,dict(status='under_review',expected_revision=0,request_id='review-demo-request',note='Demo only'),at='2026-11-03T12:00:00Z')
        before=p.read_bytes();self.archived();self.assertEqual(before,p.read_bytes());self.assertEqual(reviews.detail(p,rid)['review']['status'],'under_review')
    def test_api_list_detail_history_and_no_mutations(self):
        self.assertEqual(self.client.get(URL).json()['total'],3)
        self.assertEqual(self.client.get(URL+'/'+self.id).status_code,200)
        self.assertEqual(self.client.get(URL+'/'+self.id+'/history').json()['events'][0]['revision'],0)
        for method in ('POST','PATCH','DELETE'):self.assertEqual(self.client.request(method,URL+'/'+self.id,json={}).status_code,405)
    def test_api_filters_and_pagination_validation(self):
        self.assertEqual(self.client.get(URL+'?status=archived').json()['total'],0)
        page=self.client.get(URL+'?limit=1&offset=1').json();self.assertEqual(len(page['listings']),1)
        for q in ('status=bad','limit=0','limit=51','offset=1001','db=private','status=active&status=archived','limit=1%20OR%201=1'):
            self.assertEqual(self.client.get(URL+'?'+q).status_code,422)
        self.assertEqual(self.client.get(URL+'/synthetic-inventory-'+'f'*64).status_code,404)
    def test_local_guards_and_no_store_auto_initialization(self):
        self.assertEqual(self.client.get(URL,headers={'Origin':'https://evil.example'}).status_code,403)
        self.assertEqual(self.client.get(URL,headers={'X-Forwarded-For':'127.0.0.1'}).status_code,403)
        p=Path(self.tmp.name)/'synthetic-inventory-missing.sqlite3'
        with TestClient(create_research_app(inventory_db_path=p),base_url='http://127.0.0.1',client=('127.0.0.1',3)) as c:self.assertEqual(c.get(URL).status_code,503)
        self.assertFalse(p.exists())
    def test_schema_alias_protection_and_sanitized_internal_failure(self):
        with patch.dict('os.environ',{'RENTWISE_STAGE_DB':str(self.path)}):
            with self.assertRaises(store.Error):store.listing(self.path)
        with patch.object(store,'listing',side_effect=RuntimeError('SECRET')):
            r=self.client.get(URL);self.assertEqual(r.status_code,503);self.assertNotIn('SECRET',r.text)
        with sqlite3.connect(self.path) as c:c.execute('DROP TRIGGER immutable_inventory_events_update')
        self.assertEqual(self.client.get(URL).status_code,503)
    def test_no_network_reference_model_or_legacy_database_io(self):
        original=sqlite3.connect
        def connect(path,*args,**kwargs):
            self.assertTrue(str(path).startswith(self.path.resolve().as_uri()+'?mode='));return original(path,*args,**kwargs)
        with ExitStack() as stack:
            stack.enter_context(patch.object(sqlite3,'connect',side_effect=connect))
            for name in ('socket.create_connection','socket.getaddrinfo','requests.Session','pathlib.Path.read_text','pathlib.Path.read_bytes','backend.app.api.synthetic_research.ResearchModelProvider.get'):
                stack.enter_context(patch(name,side_effect=AssertionError('forbidden IO')))
            self.assertTrue(store.seed(self.path)['replayed']);self.replay('absence-1');self.assertEqual(self.client.get(URL).status_code,200)
        decision=evaluate_operational_authorization(dict(schema_version='1.0.0',source='wse',source_identity='wse',planned_run_id='unissued',purpose='public_api_collection',operation='manual_snapshot',scope_id='wse'),evaluated_at='2026-11-20T12:00:00Z')
        self.assertEqual(decision.decision,'deny')
    def test_cli_scenarios_and_malformed_input(self):
        with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
            self.assertEqual(main(['--db',str(self.path),'seed']),0)
            self.assertEqual(main(['--db',str(self.path),'replay','--scenario','absence-1']),0)
            self.assertEqual(main(['--db',str(self.path),'cleanup-preview','--at','2026-11-02T13:00:00Z']),0)
            self.assertEqual(main(['--db',str(self.path),'cleanup','--at','2026-11-02T13:00:00Z']),1)
    def test_input_order_independent_and_same_day_absences_count_once(self):
        b=scenario(self.path,'absence-1');store.apply_batch(self.path,b,at=b.captured_at)
        b=b.model_copy(update={'id':'synthetic-same-day','operation_id':'synthetic-same-day','captured_at':'2026-11-02T14:00:00Z','expected_revisions':store.revisions(self.path)})
        store.apply_batch(self.path,b,at=b.captured_at);self.assertEqual(len(self.state()['absence_dates']),1)

    def test_frontend_fixture_matches_temporary_inventory_api(self):
        fixture=json.loads((Path(__file__).resolve().parents[2]/'frontend/tests/fixtures/synthetic-inventory.json').read_text())
        self.assertEqual(self.client.get(URL).json(),fixture['listing'])
        self.assertEqual(self.client.get(URL+'/'+self.id).json(),fixture['detail'])
        self.assertEqual(self.client.get(URL+'/'+self.id+'/history').json(),fixture['history'])

    def test_cleanup_failure_rolls_back_state_and_operation(self):
        self.replay('absence-1');self.replay('absence-2');before=self.dump();original=store._append
        def fail(*args,**kwargs):original(*args,**kwargs);raise RuntimeError('injected cleanup failure')
        with patch.object(store,'_append',side_effect=fail):
            with self.assertRaises(RuntimeError):self.cleanup(3)
        self.assertEqual(before,self.dump())

    def test_seed_preserves_archived_inventory_and_history(self):
        self.archived();before=self.dump();self.assertTrue(store.seed(self.path)['replayed']);self.assertEqual(before,self.dump())

    def test_invalid_numeric_inputs_and_timezone_rejected(self):
        for value in (0.,-1.,float('nan'),float('inf')):
            with self.assertRaises(ValueError):Observation(source_listing_id='1',district='Արաբկիր',monthly_rent_amd=value,area_sqm=50.)
        data=initial_batch().model_dump();data['captured_at']='2026-11-01T12:00:00'
        with self.assertRaises(ValueError):Batch.model_validate(data)

    def test_missing_revision_or_unknown_partial_identity_fail_closed(self):
        b=scenario(self.path,'partial');o=b.observations[0].model_copy(update={'source_listing_id':'99'})
        b=b.model_copy(update={'observations':(o,)})
        with self.assertRaises(store.Error):store.apply_batch(self.path,b,at=b.captured_at)
        before=self.dump()
        with self.assertRaises(store.Error):store.cleanup(self.path,at='2026-11-20T12:00:00Z',operation_id='synthetic-no-context',expected_revisions={},dry_run=False)
        self.assertEqual(before,self.dump())
