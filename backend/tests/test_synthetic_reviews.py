"""Temporary synthetic databases only; no real datasets or network collection."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.app.db import synthetic_reviews as store
from backend.app.api.review_schemas import ReviewPatch
from backend.app.datasets.synthetic_review_queue import seed_candidates, TRANSITIONS
from backend.app.datasets.weekly_contracts import ReviewItem
from backend.app.governance.operational_authorization import evaluate_operational_authorization
from backend.app.research import create_research_app
from scripts.manage_synthetic_reviews import main

URL='/api/research/synthetic/outlier-reviews'
HEADERS={'X-Rentwise-Synthetic-Review':'local-demo'}
AT='2026-11-20T12:00:00Z'


class SyntheticReviewTests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory();self.addCleanup(self.directory.cleanup)
        self.path=Path(self.directory.name)/'synthetic-review-test.sqlite3'
        store.initialize(self.path);store.seed(self.path)
        self.client=TestClient(create_research_app(review_db_path=self.path),base_url='http://127.0.0.1:8001',client=('127.0.0.1',50000))
        self.client.__enter__();self.addCleanup(self.client.__exit__,None,None,None)
        self.id=store.listing(self.path)['reviews'][0]['id']

    def body(self,**changes):return dict(status='under_review',expected_revision=0,request_id='request-example-1',note=None,**changes)
    def update(self,body):return store.update(self.path,self.id,body,at=AT)
    def patch(self,body):return self.client.patch(URL+'/'+self.id,json=body,headers=HEADERS)
    def snapshot(self):
        with store.connection(self.path) as c:return '\n'.join(c.iterdump())

    def test_seed_determinism_eligibility_and_source(self):
        candidates=seed_candidates();self.assertEqual(candidates,seed_candidates())
        self.assertEqual({r['listing_id'] for r in candidates},{'synthetic:7','synthetic:8'})
        self.assertTrue(all(r['item']['evidence']['classification'] in ('unusually_high','unusually_low') for r in candidates))
        rows=store.listing(self.path)['reviews'];self.assertTrue(all(r['source']=='synthetic' for r in rows))
        self.assertTrue(all(r['evidence']['reference_count']==7 for r in rows))

    def test_invalid_insufficient_and_normal_rows_excluded(self):
        rows=store.listing(self.path)['reviews'];self.assertEqual(len(rows),2)
        self.assertFalse({'synthetic:9','synthetic:10','synthetic:1'} & {r['listing_id'] for r in rows})

    def test_seed_preserves_current_status_notes_history(self):
        result=self.update(self.body())
        close=dict(status='reviewed',expected_revision=1,request_id='request-close-1',note='Reviewed synthetic comparison')
        self.update(close);before=self.snapshot()
        self.assertEqual(store.seed(self.path)['added'],0);self.assertEqual(self.snapshot(),before)
        self.assertEqual(store.detail(self.path,self.id)['review']['note'],close['note'])
        self.assertEqual(result['review']['status'],'under_review')

    def test_explicit_init_does_not_reset_database(self):
        before=self.snapshot();self.assertFalse(store.initialize(self.path)['initialized']);self.assertEqual(self.snapshot(),before)

    def test_persistence_across_reopened_store_and_application(self):
        self.update(self.body())
        with TestClient(create_research_app(review_db_path=self.path),base_url='http://127.0.0.1',client=('127.0.0.1',60000)) as client:
            result=client.get(URL+'/'+self.id)
        self.assertEqual(result.status_code,200);self.assertEqual(result.json()['review']['status'],'under_review')
        self.assertEqual(len(result.json()['history']),2)

    def test_all_allowed_transitions_and_terminal_states(self):
        for origin,targets in TRANSITIONS.items():
            for target in targets:
                with tempfile.TemporaryDirectory() as d:
                    p=Path(d)/'synthetic-review-flow.sqlite3';store.initialize(p);store.seed(p)
                    if origin=='under_review':store.update(p,self.id,self.body(),at=AT)
                    revision=0 if origin=='pending' else 1
                    body=dict(status=target,expected_revision=revision,request_id='transition-request',note='Synthetic decision')
                    result=store.update(p,self.id,body,at=AT)
                    self.assertEqual(result['review']['status'],target)
                    if target in ('reviewed','dismissed'):
                        with self.assertRaises(store.ReviewStoreError):store.update(p,self.id,dict(status='under_review',expected_revision=revision+1,request_id='reopen-not-allowed',note=None),at=AT)

    def test_invalid_transition_no_state_change(self):
        before=self.snapshot()
        for status in ('pending','reviewed'):
            body=dict(status=status,expected_revision=0,request_id='bad-transition-'+status,note='Synthetic note')
            with self.assertRaises(store.ReviewStoreError):self.update(body)
        self.assertEqual(before,self.snapshot())

    def test_required_notes_reject_whitespace_and_unsafe_text(self):
        for note in (None,'','   ','email@example.com','<script>','https://secret','phone 12345678'):
            body=dict(status='dismissed',expected_revision=0,request_id='note-invalid-1',note=note)
            response=self.patch(body);self.assertEqual(response.status_code,422)
        self.assertEqual(store.detail(self.path,self.id)['review']['revision'],0)

    def test_valid_plain_notes_are_stored_as_text_not_sql(self):
        note="Synthetic note '); DROP TABLE reviews; --"
        result=self.update(dict(status='dismissed',expected_revision=0,request_id='safe-note-1',note=note))
        self.assertEqual(result['review']['note'],note);self.assertEqual(store.listing(self.path)['total'],2)

    def test_atomic_failure_rolls_back_event_and_current_state(self):
        before=self.snapshot();original=store._insert_event
        def fail_after_insert(c,values):original(c,values);raise RuntimeError('injected failure')
        with patch.object(store,'_insert_event',fail_after_insert):
            with self.assertRaises(RuntimeError):self.update(self.body())
        self.assertEqual(before,self.snapshot())

    def test_audit_events_and_source_rows_append_only_constraints(self):
        self.update(self.body())
        for table in ('reviews','review_events','review_schema'):
            with self.assertRaises(sqlite3.IntegrityError):
                with store.connection(self.path,write=True) as c:c.execute('DELETE FROM '+table)
            with self.assertRaises(sqlite3.IntegrityError):
                with store.connection(self.path,write=True) as c:c.execute('UPDATE '+table+' SET rowid=rowid')
        self.assertEqual(store.history(self.path,self.id)['total'],2)

    def test_api_has_no_history_mutation_or_record_deletion(self):
        for method in ('patch','put','delete'):
            self.assertEqual(self.client.request(method.upper(),URL+'/'+self.id+'/history',json={}).status_code,405)
        self.assertEqual(self.client.delete(URL+'/'+self.id).status_code,405)

    def test_duplicate_request_exactly_once_and_payload_reuse_conflict(self):
        body=self.body();first=self.update(body);again=self.update(body)
        self.assertFalse(first['replayed']);self.assertTrue(again['replayed'])
        self.assertEqual(first['event'],again['event']);self.assertEqual(store.history(self.path,self.id)['total'],2)
        changed=dict(body,note='Different note')
        with self.assertRaises(store.ReviewStoreError):self.update(changed)

    def test_replay_returns_current_state_not_previous_status(self):
        body=self.body();first=self.update(body)
        self.update(dict(status='reviewed',expected_revision=1,request_id='request-final-1',note='Synthetic completion'))
        result=self.update(body);self.assertEqual(result['review']['status'],'reviewed')
        self.assertEqual(result['event'],first['event']);self.assertEqual(result['history_total'],3)

    def test_concurrent_updates_have_one_winner(self):
        def update(n):
            try:
                store.update(self.path,self.id,dict(status='under_review',expected_revision=0,request_id='concurrent-request-'+str(n),note=None),at=AT)
                return 'ok'
            except store.ReviewStoreError:return 'conflict'
        with ThreadPoolExecutor(max_workers=2) as pool:result=list(pool.map(update,[1,2]))
        self.assertEqual(sorted(result),['conflict','ok']);self.assertEqual(store.history(self.path,self.id)['total'],2)

    def test_concurrent_duplicate_request_creates_one_event(self):
        with ThreadPoolExecutor(max_workers=2) as pool:result=list(pool.map(lambda _:self.update(self.body()),[1,2]))
        self.assertEqual(sorted(r['replayed'] for r in result),[False,True]);self.assertEqual(store.history(self.path,self.id)['total'],2)

    def test_unknown_ids_and_pagination_filters(self):
        self.assertEqual(self.client.get(URL+'/synthetic-review-'+'0'*64).status_code,404)
        self.assertEqual(self.client.get(URL+'/../../private').status_code,404)
        data=self.client.get(URL,params={'limit':1,'offset':1,'status':'pending'}).json()
        self.assertEqual(len(data['reviews']),1);self.assertEqual(data['total'],2)
        self.assertEqual(self.client.get(URL,params={'district':'Կենտրոն'}).json()['reviews'],[])
        for params in ({'limit':51},{'offset':1001},{'status':'fraud'},{'district':"' OR 1=1 --"},{'path':'private'},{'limit':'1.0'}):
            response=self.client.get(URL,params=params);self.assertEqual(response.status_code,422)
        self.assertEqual(self.client.get(URL+'?status=pending&status=pending').status_code,422)

    def test_api_update_actor_and_safe_errors(self):
        result=self.patch(self.body());self.assertEqual(result.status_code,200,result.text)
        data=result.json();self.assertEqual(data['event']['actor_id'],'synthetic-local-demo-reviewer')
        self.assertFalse(data['authenticated_reviewer']);self.assertFalse(data['operational_authorization'])
        self.assertEqual(self.patch(dict(self.body(),reviewer_id='PRIVATE')).status_code,422)
        self.assertEqual(self.patch(dict(self.body(),request_id='another-request')).status_code,409)

    def test_remote_host_peer_origin_proxy_and_csrf_rejected_before_storage(self):
        with patch.object(store,'update',side_effect=AssertionError('write')):
            for headers in ({'Host':'example.com'},{'Origin':'https://attacker.example'},
                            {'X-Forwarded-For':'127.0.0.1'},{'Sec-Fetch-Site':'cross-site'},{}):
                # Empty headers deliberately omit the required demo marker.
                response=self.client.patch(URL+'/'+self.id,json=self.body(),headers=headers)
                self.assertEqual(response.status_code,403)
        with TestClient(create_research_app(review_db_path=self.path),base_url='http://127.0.0.1',client=('203.0.113.1',50000)) as client:
            self.assertEqual(client.get(URL).status_code,403)

    def test_no_store_created_or_seeded_by_api(self):
        path=Path(self.directory.name)/'synthetic-review-missing.sqlite3'
        with TestClient(create_research_app(review_db_path=path),base_url='http://127.0.0.1',client=('127.0.0.1',60000)) as client:
            self.assertEqual(client.get(URL).status_code,503)
        self.assertFalse(path.exists())

    def test_schema_tampering_and_unknown_existing_database_refused(self):
        other=Path(self.directory.name)/'synthetic-review-unknown.sqlite3'
        with sqlite3.connect(other) as c:c.execute('CREATE TABLE unrelated (id INTEGER)')
        before=other.read_bytes()
        with self.assertRaises(store.ReviewStoreError):store.initialize(other)
        self.assertEqual(before,other.read_bytes())
        with sqlite3.connect(self.path) as c:c.execute('DROP TRIGGER immutable_reviews_update')
        self.assertEqual(self.client.get(URL).status_code,503)

    def test_protected_database_aliases_and_filename_refused(self):
        protected=Path(self.directory.name)/'original.sqlite3';protected.write_bytes(b'NOT-A-DATABASE')
        alias=Path(self.directory.name)/'synthetic-review-alias.sqlite3'
        alias.hardlink_to(protected) if hasattr(alias,'hardlink_to') else __import__('os').link(protected,alias)
        with patch.dict('os.environ',{'RENTWISE_STAGE_DB':str(protected)}):
            with self.assertRaises(store.ReviewStoreError):store.initialize(alias)
        self.assertEqual(protected.read_bytes(),b'NOT-A-DATABASE')
        with self.assertRaises(store.ReviewStoreError):store.initialize(Path(self.directory.name)/'rentwise.db')

    def test_seeding_and_updates_have_no_external_io_or_ml(self):
        with ExitStack() as stack:
            for name in ('requests.Session','socket.getaddrinfo','socket.create_connection',
                         'backend.app.api.synthetic_research.ResearchModelProvider.get',
                         'backend.app.api.coordinate_research.CoordinateResearchProvider.get',
                         'pathlib.Path.read_text','pathlib.Path.read_bytes'):
                stack.enter_context(patch(name,side_effect=AssertionError('external access')))
            self.assertEqual(store.seed(self.path)['added'],0)
            self.assertEqual(self.patch(self.body()).status_code,200)
        decision=evaluate_operational_authorization(dict(schema_version='1.0.0',source='wse',source_identity='wse',
            planned_run_id='unissued',purpose='public_api_collection',operation='manual_snapshot',scope_id='wse'),evaluated_at=AT)
        self.assertEqual(decision.decision,'deny')

    def test_seed_new_listing_adds_without_rewriting_existing(self):
        rows=seed_candidates();extra=json.loads(json.dumps(rows[0]))
        extra['listing_id']='synthetic:77';extra['item']['listing_ids']=['synthetic:77']
        extra['item']['id']='synthetic-review-'+'f'*64
        with patch.object(store,'seed_candidates',return_value=rows+[extra]):self.assertEqual(store.seed(self.path)['added'],1)
        self.assertEqual(store.listing(self.path)['total'],3)

    def test_source_fixture_not_mutated_and_cli_idempotent(self):
        before=seed_candidates()
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(['--db',str(self.path),'init']),0)
            self.assertEqual(main(['--db',str(self.path),'seed']),0)
        self.assertEqual(before,seed_candidates())

    def test_history_sorted_paginated_and_timestamp_rollback_refused(self):
        self.update(self.body())
        with self.assertRaises(store.ReviewStoreError):
            store.update(self.path,self.id,dict(status='dismissed',expected_revision=1,request_id='backdated-request',note='Synthetic note'),at='2026-11-19T00:00:00Z')
        result=self.client.get(URL+'/'+self.id+'/history',params={'limit':1,'offset':1}).json()
        self.assertEqual(result['events'][0]['revision'],1);self.assertEqual(result['total'],2)

    def test_checked_in_frontend_contract_matches_temporary_api(self):
        fixture=json.loads((Path(__file__).resolve().parents[2]/'frontend/tests/fixtures/synthetic-reviews.json').read_text())
        self.assertEqual(self.client.get(URL).json(),fixture['listing'])
        self.assertEqual(self.client.get(URL+'/'+self.id).json(),fixture['detail'])
        self.assertEqual(self.client.get(URL+'/'+self.id+'/history').json(),fixture['history'])
        result=store.update(self.path,self.id,dict(status='under_review',expected_revision=0,
            request_id='fixture-request',note='Demo check'),at=AT)
        from backend.app.api.review_schemas import ReviewUpdate
        self.assertEqual(ReviewUpdate(**result).model_dump(mode='json'),fixture['update'])

    def test_http_storage_connections_use_only_designated_temporary_journal(self):
        connect=sqlite3.connect
        def guarded(path,*args,**kwargs):
            self.assertTrue(str(path).startswith(self.path.resolve().as_uri()+'?mode='))
            return connect(path,*args,**kwargs)
        with patch.object(sqlite3,'connect',side_effect=guarded):
            self.assertEqual(self.client.get(URL).status_code,200)
            self.assertEqual(self.client.get(URL+'/'+self.id+'/history').status_code,200)
            self.assertEqual(self.patch(self.body()).status_code,200)

    def test_invalid_internal_result_is_sanitized(self):
        with patch.object(store,'listing',return_value=dict(reviews=[{'private':'SECRET'}],total=1,limit=20,offset=0)):
            result=self.client.get(URL)
        self.assertEqual(result.status_code,503)
        self.assertEqual(result.json()['detail']['code'],'review_store_unavailable')
        self.assertNotIn('SECRET',result.text)

    def test_unknown_store_failure_code_is_not_exposed(self):
        with patch.object(store, 'listing', side_effect=store.ReviewStoreError('PRIVATE')):
            response = self.client.get(URL)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['detail']['code'], 'review_store_unavailable')
        self.assertNotIn('PRIVATE', response.text)
