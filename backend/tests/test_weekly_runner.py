"""Durable offline workflow tests, temporary databases and explicit crash hooks."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack,redirect_stdout
import io,json,sqlite3,tempfile,unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch
from uuid import UUID
from fastapi.testclient import TestClient
from backend.app.datasets import weekly_runner as runner
from backend.app.datasets.weekly_runner_contracts import fixture,period,validate_fixture,NAMES
from backend.app.db import synthetic_inventory as inv,workflow_journal as journal,workflow_inventory as bridge,synthetic_reviews as reviews
from backend.app.datasets.synthetic_inventory import listing_key
from backend.app.research import create_research_app
from backend.app.governance.operational_authorization import evaluate_operational_authorization
from scripts.manage_synthetic_workflow import main

AT='2026-12-10T12:00:00Z'
URL='/api/research/synthetic/workflow'


class WeeklyRunnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.inv=Path(self.tmp.name)/'synthetic-inventory-test.sqlite3';self.journal=Path(self.tmp.name)/'synthetic-workflow-test.sqlite3'
        inv.initialize(self.inv);inv.seed(self.inv)
        with patch.object(bridge,'uuid4',return_value=UUID(int=1)):runner.initialize(self.journal,self.inv)
        self.client=TestClient(create_research_app(workflow_db_path=self.journal),base_url='http://127.0.0.1',client=('127.0.0.1',1))
        self.client.__enter__();self.addCleanup(self.client.__exit__,None,None,None)
    def run_week(self,week=45,name='positive',attempt=None,**kwargs):
        return runner.run(self.journal,self.inv,fixture_name=name,period=f'2026-W{week}',attempt_id=attempt or f'synthetic-attempt-week-{week}',at=AT,**kwargs)
    def states(self):return inv.listing(self.inv)['listings']
    def state(self):return inv.detail(self.inv,listing_key('1'))['listing']
    def dump(self,path,kind):
        with kind.connection(path) as c:return '\n'.join(c.iterdump())
    def crash(self,stage):
        def hook(current):
            if current==stage:raise runner.SimulatedCrash(stage)
        return hook
    def archive(self):
        self.run_week(45);self.run_week(46,'complete-absence');self.run_week(47,'complete-absence');return self.run_week(48,'complete-absence')

    def test_iso_year_boundaries_and_invalid_week(self):
        p=period('2020-W53');self.assertTrue(p['start_at'].startswith('2020-12-27T20:00'))
        self.assertTrue(p['end_at'].startswith('2021-01-03T20:00'))
        for value in ('2021-W53','2026-W00','2026-W54','2026-W1','x',None):
            with self.assertRaises(ValueError):period(value)
    def test_timezone_and_fixture_clock_are_independent_of_attempt(self):
        f=fixture('positive','2026-W45');m=f['manifest']
        self.assertEqual(m['period']['timezone'],'Asia/Yerevan');self.assertTrue(m['batch']['captured_at'].startswith('2026-11-05T08:00'))
        result=self.run_week()['attempt'];self.assertNotEqual(result['observation_at'],result['started_at'])
    def test_allowlisted_fixture_schema_and_provenance(self):
        for name in NAMES:self.assertEqual(validate_fixture(fixture(name,'2026-W45')),fixture(name,'2026-W45'))
        for name in ('wse','https://example.test','../../data','module:factory'):
            with self.assertRaises(ValueError):fixture(name,'2026-W45')
    def test_invalid_fixture_rejected_before_any_journal_or_inventory_mutation(self):
        bad=fixture('positive','2026-W45');bad['manifest']['input_kind']='real'
        before=self.dump(self.journal,journal),self.dump(self.inv,inv)
        with patch.object(runner,'fixture',return_value=bad):
            with self.assertRaises(ValueError):self.run_week()
        self.assertEqual(before,(self.dump(self.journal,journal),self.dump(self.inv,inv)))
    def test_explicit_init_is_idempotent_and_wrong_schema_refused(self):
        before=self.dump(self.journal,journal);self.assertFalse(runner.initialize(self.journal,self.inv)['initialized']);self.assertEqual(before,self.dump(self.journal,journal))
        p=Path(self.tmp.name)/'synthetic-workflow-unknown.sqlite3'
        with sqlite3.connect(p) as c:c.execute('CREATE TABLE private (id INTEGER)')
        with self.assertRaises(journal.Error):runner.initialize(p,self.inv)
    def test_runner_never_seeds_empty_inventory(self):
        p=Path(self.tmp.name)/'synthetic-inventory-empty.sqlite3';inv.initialize(p)
        j=Path(self.tmp.name)/'synthetic-workflow-empty.sqlite3'
        with self.assertRaises(inv.Error):runner.initialize(j,p)
        self.assertEqual(inv.listing(p)['total'],0);self.assertFalse(j.exists())
    def test_preview_is_byte_identical_and_reuses_real_policy(self):
        before=self.inv.read_bytes(),self.journal.read_bytes()
        report=runner.preview(self.journal,self.inv,fixture_name='positive',period='2026-W45',at=AT)
        self.assertTrue(report['dry_run']);self.assertEqual(report['summary']['processed_observations'],3)
        self.assertEqual(before,(self.inv.read_bytes(),self.journal.read_bytes()))
    def test_first_run_has_started_then_succeeded(self):
        record=self.run_week()['attempt'];self.assertEqual(record['status'],'succeeded');self.assertEqual(record['summary']['updated_inventory'],3)
        with journal.connection(self.journal) as c:statuses=[r[0] for r in c.execute('SELECT status FROM workflow_events ORDER BY revision')]
        self.assertEqual(statuses,['started','succeeded'])
    def test_exact_duplicate_and_successful_period_do_not_add_attempts_or_events(self):
        self.run_week();before=self.dump(self.inv,inv),self.dump(self.journal,journal)
        self.assertTrue(self.run_week()['replayed']);self.assertTrue(self.run_week(attempt='synthetic-attempt-another')['replayed'])
        self.assertEqual(before,(self.dump(self.inv,inv),self.dump(self.journal,journal)))
    def test_same_attempt_id_cannot_be_substituted_across_periods(self):
        self.run_week(attempt='synthetic-attempt-fixed')
        with self.assertRaises(journal.Error):self.run_week(46,attempt='synthetic-attempt-fixed')
    def test_duplicate_observations_do_not_create_inventory_duplicates(self):
        record=self.run_week(name='duplicates')['attempt'];self.assertEqual(record['summary']['duplicate_observations'],1)
        self.assertEqual(record['summary']['processed_observations'],3);self.assertEqual(inv.listing(self.inv)['total'],3)
    def test_complete_absences_stale_archive_and_restoration(self):
        self.run_week(45);self.run_week(46,'complete-absence');self.assertEqual(self.state()['status'],'active')
        self.run_week(47,'complete-absence');self.assertEqual(self.state()['status'],'stale_candidate')
        archived=self.run_week(48,'complete-absence')['attempt'];self.assertEqual(archived['summary']['archived_listings'],1)
        restored=self.run_week(49,'restore')['attempt'];self.assertEqual(restored['summary']['restored_listings'],1);self.assertEqual(self.state()['status'],'active')
    def test_partial_snapshot_breaks_absence_sequence(self):
        self.run_week(45,'complete-absence');record=self.run_week(46,'partial')['attempt']
        self.assertEqual(record['status'],'succeeded');self.assertEqual(self.state()['absence_dates'],[]);self.assertEqual(self.state()['status'],'active')
    def test_failed_source_is_reported_failed_without_retirement(self):
        record=self.run_week(name='failed')['attempt'];self.assertEqual(record['status'],'failed');self.assertEqual(record['error_category'],'synthetic_source_failed')
        self.assertEqual(self.state()['status'],'active');self.assertEqual(record['summary']['processed_observations'],0)
    def test_source_error_is_not_a_complete_snapshot(self):
        record=self.run_week(name='temporary-error')['attempt'];self.assertEqual(record['status'],'failed');self.assertEqual(self.state()['absence_dates'],[])
    def test_source_failure_retry_is_traceable_and_does_not_recommit(self):
        self.run_week(name='failed');before=self.dump(self.inv,inv)
        record=self.run_week(name='failed',attempt='synthetic-attempt-retry',retry_of='synthetic-attempt-week-45')['attempt']
        self.assertEqual(record['status'],'failed');self.assertTrue(record['summary']['inventory_commit_reused']);self.assertEqual(before,self.dump(self.inv,inv))
    def test_technical_failure_then_explicit_retry(self):
        def failure(stage):
            if stage=='before_inventory_commit':raise RuntimeError('SECRET')
        record=self.run_week(hook=failure)['attempt'];self.assertEqual(record['status'],'failed');self.assertIsNone(record['summary'])
        with self.assertRaises(journal.Error):self.run_week(attempt='synthetic-attempt-no-parent')
        result=self.run_week(attempt='synthetic-attempt-retry',retry_of=record['id'])
        self.assertEqual(result['attempt']['status'],'succeeded');self.assertEqual(result['attempt']['retry_of'],record['id'])

    def test_post_claim_exception_is_recorded_and_explicit_retry_succeeds(self):
        before = self.dump(self.inv, inv)

        def fail(stage):
            if stage == 'after_started':
                raise RuntimeError('PRIVATE')

        failed = self.run_week(hook=fail)['attempt']
        self.assertEqual((failed['status'], failed['error_category']), ('failed', 'inventory_execution_failed'))
        self.assertEqual(before, self.dump(self.inv, inv))
        self.assertNotIn('PRIVATE', json.dumps(failed))
        retry = self.run_week(attempt='synthetic-attempt-first-retry', retry_of=failed['id'])['attempt']
        self.assertEqual((retry['status'], retry['retry_of']), ('succeeded', failed['id']))
        with self.assertRaisesRegex(journal.Error, 'invalid_retry'):
            self.run_week(attempt='synthetic-attempt-invalid-parent', retry_of='synthetic-attempt-unknown')
        self.assertEqual(journal.summary(self.journal)['total'], 2)

    def test_event_history_is_paginated_and_preserves_intermediate_recovery(self):
        attempt = 'synthetic-attempt-week-45'
        with self.assertRaises(runner.SimulatedCrash):
            self.run_week(hook=self.crash('after_inventory_commit'))
        with patch.object(bridge, 'receipt', side_effect=OSError('PRIVATE')):
            runner.reconcile(self.journal, self.inv, attempt_id=attempt, at=AT)
        runner.reconcile(self.journal, self.inv, attempt_id=attempt, at=AT)
        snapshot = self.journal.read_bytes()
        capture = io.StringIO()
        with redirect_stdout(capture):
            code = main(['show-events', '--journal', str(self.journal), '--attempt-id', attempt,
                         '--limit', '2', '--offset', '1'])
        result = json.loads(capture.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(result['total'], 3)
        self.assertEqual([e['revision'] for e in result['events']], [1, 2])
        self.assertEqual([e['status'] for e in result['events']], ['interrupted', 'succeeded'])
        self.assertEqual(result['events'][0]['error_category'], 'inventory_evidence_unavailable')
        self.assertTrue(all(e['reconciled'] for e in result['events']))
        self.assertNotIn('PRIVATE', capture.getvalue())
        self.assertEqual(self.journal.read_bytes(), snapshot)

    def test_slow_journal_read_does_not_block_unrelated_http_requests(self):
        started, release = Event(), Event()
        original = journal.listing

        def slow(*args, **kwargs):
            started.set()
            if not release.wait(5):
                raise RuntimeError('test did not release read')
            return original(*args, **kwargs)

        with patch.object(journal, 'listing', side_effect=slow), ThreadPoolExecutor(max_workers=2) as pool:
            pending = pool.submit(self.client.get, URL + '/attempts')
            try:
                self.assertTrue(started.wait(3))
                independent = pool.submit(self.client.get, URL + '/summary')
                self.assertEqual(independent.result(timeout=2).status_code, 200)
                self.assertFalse(pending.done())
            finally:
                release.set()
            self.assertEqual(pending.result(timeout=3).status_code, 200)
    def test_crash_before_inventory_commit_rolls_back_all_stages(self):
        parent=None
        for stage in ('after_observations','after_cleanup','before_inventory_commit'):
            attempt='synthetic-attempt-'+stage;before=self.dump(self.inv,inv)
            with self.assertRaises(runner.SimulatedCrash):self.run_week(attempt=attempt,retry_of=parent,hook=self.crash(stage))
            self.assertEqual(before,self.dump(self.inv,inv))
            reconciled=runner.reconcile(self.journal,self.inv,attempt_id=attempt,at=AT)
            self.assertEqual(reconciled['attempt']['status'],'interrupted');self.assertEqual(reconciled['attempt']['error_category'],'no_inventory_commit')
            parent=attempt

    def test_crash_after_started_needs_reconciliation(self):
        with self.assertRaises(runner.SimulatedCrash):self.run_week(hook=self.crash('after_started'))
        self.assertEqual(journal.detail(self.journal,'synthetic-attempt-week-45')['attempt']['status'],'started')
        with self.assertRaises(journal.Error):self.run_week()
        record=runner.reconcile(self.journal,self.inv,attempt_id='synthetic-attempt-week-45',at=AT)['attempt']
        self.assertEqual(record['status'],'interrupted')
        retry=self.run_week(attempt='synthetic-attempt-retry',retry_of=record['id']);self.assertEqual(retry['attempt']['status'],'succeeded')
        self.assertEqual(runner.reconcile(self.journal,self.inv,attempt_id=record['id'],at=AT)['attempt']['status'],'interrupted')
    def test_crash_after_inventory_commit_reconciles_success_without_replay(self):
        with self.assertRaises(runner.SimulatedCrash):self.run_week(hook=self.crash('after_inventory_commit'))
        before=self.dump(self.inv,inv)
        record=runner.reconcile(self.journal,self.inv,attempt_id='synthetic-attempt-week-45',at=AT)['attempt']
        self.assertEqual(record['status'],'succeeded');self.assertTrue(record['reconciled']);self.assertEqual(before,self.dump(self.inv,inv))
        self.assertTrue(self.run_week()['replayed'])
    def test_finalize_crash_recovered_after_restart(self):
        with self.assertRaises(runner.SimulatedCrash):self.run_week(hook=self.crash('before_finalize'))
        with TestClient(create_research_app(workflow_db_path=self.journal),base_url='http://127.0.0.1',client=('127.0.0.1',2)) as c:self.assertEqual(c.get(URL+'/attempts').json()['attempts'][0]['status'],'started')
        self.assertEqual(runner.reconcile(self.journal,self.inv,attempt_id='synthetic-attempt-week-45',at=AT)['attempt']['status'],'succeeded')
    def test_exception_after_commit_is_not_false_failure(self):
        def fail(stage):
            if stage=='after_inventory_commit':raise RuntimeError('SECRET')
        self.assertEqual(self.run_week(hook=fail)['attempt']['status'],'succeeded')
    def test_unavailable_inventory_evidence_is_explicitly_unresolved(self):
        with self.assertRaises(runner.SimulatedCrash):self.run_week(hook=self.crash('after_inventory_commit'))
        with patch.object(bridge,'receipt',side_effect=OSError('PRIVATE')):
            record=runner.reconcile(self.journal,self.inv,attempt_id='synthetic-attempt-week-45',at=AT)['attempt']
        self.assertEqual(record['status'],'interrupted');self.assertEqual(record['error_category'],'inventory_evidence_unavailable')
        with self.assertRaises(journal.Error):self.run_week(46)
        self.assertEqual(runner.reconcile(self.journal,self.inv,attempt_id=record['id'],at=AT)['attempt']['status'],'succeeded')
    def test_wrong_inventory_identity_never_proves_success(self):
        with self.assertRaises(runner.SimulatedCrash):self.run_week(hook=self.crash('after_started'))
        other=Path(self.tmp.name)/'synthetic-inventory-other.sqlite3';inv.initialize(other);inv.seed(other);bridge.identity(other,True)
        r=runner.reconcile(self.journal,other,attempt_id='synthetic-attempt-week-45',at=AT)['attempt']
        self.assertEqual(r['status'],'interrupted');self.assertEqual(r['error_category'],'inventory_evidence_unavailable')
    def test_conflicting_fixture_for_same_period_requires_operator_review(self):
        self.run_week()
        with self.assertRaises(journal.Error):self.run_week(name='duplicates',attempt='synthetic-attempt-conflict')
        with self.assertRaises(journal.Error):runner.preview(self.journal,self.inv,fixture_name='partial',period='2026-W45',at=AT)
    def test_same_inventory_period_conflict_is_enforced_across_journals(self):
        self.run_week();j=Path(self.tmp.name)/'synthetic-workflow-another.sqlite3';runner.initialize(j,self.inv)
        record=runner.run(j,self.inv,fixture_name='duplicates',period='2026-W45',attempt_id='synthetic-attempt-cross-journal',at=AT)['attempt']
        self.assertEqual(record['status'],'failed');self.assertEqual(record['error_category'],'inventory_execution_failed')
    def test_same_operation_across_journals_reuses_durable_commit(self):
        self.run_week();before=self.dump(self.inv,inv);j=Path(self.tmp.name)/'synthetic-workflow-another.sqlite3';runner.initialize(j,self.inv)
        record=runner.run(j,self.inv,fixture_name='positive',period='2026-W45',attempt_id='synthetic-attempt-cross-journal',at=AT)['attempt']
        self.assertEqual(record['status'],'succeeded');self.assertTrue(record['summary']['inventory_commit_reused']);self.assertEqual(before,self.dump(self.inv,inv))
    def test_concurrent_same_operation_has_one_mutation(self):
        def run(i):
            try:return self.run_week(attempt='synthetic-attempt-concurrent-'+str(i))['attempt']['status']
            except journal.Error:return 'refused'
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(run,(1,2)))
        self.assertIn('succeeded',results);self.assertEqual(self.state()['revision'],1)
    def test_future_or_older_observations_fail_closed(self):
        with self.assertRaises(journal.Error):runner.run(self.journal,self.inv,fixture_name='positive',period='2026-W45',attempt_id='synthetic-attempt-future',at='2026-11-01T12:00:00Z')
        self.run_week(46);record=self.run_week(45)['attempt'];self.assertEqual(record['status'],'failed')
    def test_invalid_status_transition_and_append_only_journal(self):
        self.run_week()
        with journal.connection(self.journal,True) as c:
            with self.assertRaises(journal.Error):journal._append(c,'synthetic-attempt-week-45','started',AT)
            for table in ('workflow_schema','workflow_operations','workflow_attempts','workflow_events'):
                with self.assertRaises(sqlite3.IntegrityError):c.execute(f'DELETE FROM {table}')
    def test_review_decisions_unchanged(self):
        p=Path(self.tmp.name)/'synthetic-review-untouched.sqlite3';reviews.initialize(p);reviews.seed(p);rid=reviews.listing(p)['reviews'][0]['id']
        reviews.update(p,rid,dict(status='under_review',expected_revision=0,request_id='demo-review-unchanged',note='Demo only'),at=AT)
        before=p.read_bytes();self.archive();self.assertEqual(before,p.read_bytes())
    def test_api_list_detail_summary_and_status_filter(self):
        self.run_week();self.assertEqual(self.client.get(URL+'/attempts').json()['total'],1)
        self.assertEqual(self.client.get(URL+'/attempts/synthetic-attempt-week-45').json()['attempt']['status'],'succeeded')
        self.assertEqual(self.client.get(URL+'/summary').json()['status_counts']['succeeded'],1)
        self.assertEqual(self.client.get(URL+'/attempts?status=failed').json()['total'],0)
    def test_api_invalid_queries_local_guards_and_no_execution(self):
        for query in ('status=bad','limit=51','offset=1001','path=private','status=failed&status=succeeded'):
            self.assertEqual(self.client.get(URL+'/attempts?'+query).status_code,422)
        self.assertEqual(self.client.get(URL+'/attempts/synthetic-attempt-unknown').status_code,404)
        self.assertEqual(self.client.get(URL+'/attempts',headers={'Origin':'https://evil.example'}).status_code,403)
        for suffix in ('/attempts','/run','/retry','/reconcile'):
            self.assertIn(self.client.post(URL+suffix,json={}).status_code,(404,405))
    def test_api_no_initialization_and_sanitized_failures(self):
        p=Path(self.tmp.name)/'synthetic-workflow-missing.sqlite3'
        with TestClient(create_research_app(workflow_db_path=p),base_url='http://127.0.0.1',client=('127.0.0.1',3)) as c:self.assertEqual(c.get(URL+'/attempts').status_code,503)
        self.assertFalse(p.exists())
        with patch.object(journal,'listing',side_effect=RuntimeError('SECRET')):
            r=self.client.get(URL+'/attempts');self.assertEqual(r.status_code,503);self.assertNotIn('SECRET',r.text)
        with patch.object(journal,'_verify',side_effect=sqlite3.OperationalError('PRIVATE-SQLITE')):
            response=self.client.get(URL+'/attempts')
            self.assertEqual(response.status_code,503);self.assertNotIn('PRIVATE-SQLITE',response.text)

    def test_protected_paths_rejected(self):
        with patch.dict('os.environ',{'RENTWISE_STAGE_DB':str(self.journal)}):
            with self.assertRaises(journal.Error):journal.listing(self.journal)
        with self.assertRaises(journal.Error):journal.initialize(Path(self.tmp.name)/'rentwise.db','synthetic-id')
    def test_no_network_models_references_or_project_database_io(self):
        original=sqlite3.connect;allowed=(self.inv.resolve().as_uri(),self.journal.resolve().as_uri())
        def connect(path,*a,**kw):
            self.assertTrue(str(path)==':memory:' or any(str(path).startswith(p+'?mode=') for p in allowed));return original(path,*a,**kw)
        with ExitStack() as stack:
            stack.enter_context(patch.object(sqlite3,'connect',side_effect=connect))
            for target in ('socket.create_connection','socket.getaddrinfo','requests.Session','pathlib.Path.read_text','pathlib.Path.read_bytes','backend.app.api.synthetic_research.ResearchModelProvider.get'):
                stack.enter_context(patch(target,side_effect=AssertionError('forbidden IO')))
            runner.preview(self.journal,self.inv,fixture_name='positive',period='2026-W45',at=AT)
            self.run_week();self.assertEqual(self.client.get(URL+'/summary').status_code,200)
        decision=evaluate_operational_authorization(dict(schema_version='1.0.0',source='wse',source_identity='wse',planned_run_id='unissued',purpose='public_api_collection',operation='manual_snapshot',scope_id='wse'),evaluated_at=AT)
        self.assertEqual(decision.decision,'deny')
    def test_cli_commands_and_safe_exit_codes(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(['list-fixtures']),0)
            self.assertEqual(main(['preview','--journal',str(self.journal),'--inventory-db',str(self.inv),'--fixture','positive','--period','2026-W45','--at',AT]),0)
            self.assertEqual(main(['run','--journal',str(self.journal),'--inventory-db',str(self.inv),'--fixture','positive','--period','2026-W45','--attempt-id','synthetic-attempt-cli','--at',AT]),0)
            self.assertEqual(main(['list-attempts','--journal',str(self.journal)]),0)
            self.assertEqual(main(['run','--journal',str(self.journal)]),2)

    def test_cron_entry_is_fixture_only_and_idempotent(self):
        args = ['run-current-week', '--journal', str(self.journal), '--inventory-db', str(self.inv)]

        def invoke(*extra):
            output = io.StringIO()
            with redirect_stdout(output):
                code = main(args + list(extra))
            return code, json.loads(output.getvalue())

        self.assertEqual(invoke('--at', '2026-11-04T08:05:00Z')[1]['reason'], 'outside_synthetic_cron_day')
        self.assertEqual(invoke('--at', '2026-11-05T07:59:59Z')[1]['reason'], 'future_fixture')
        self.assertEqual(invoke('--at', '2026-11-05T08:05:00Z', '--fixture', 'partial')[0], 2)
        at = ['--at', '2026-11-05T08:05:00Z']
        code, result = invoke(*at)
        self.assertEqual(code, 0)
        self.assertEqual(result['attempt']['id'], 'synthetic-attempt-cron-2026-W45')
        self.assertEqual(result['attempt']['status'], 'succeeded')
        before = (self.inv.read_bytes(), self.journal.read_bytes())
        self.assertTrue(invoke(*at)[1]['replayed'])
        self.assertEqual(before, (self.inv.read_bytes(), self.journal.read_bytes()))

    def test_frontend_fixture_matches_api_with_explicit_test_inventory_identity(self):
        self.run_week(attempt='synthetic-attempt-demo')
        data=json.loads((Path(__file__).resolve().parents[2]/'frontend/tests/fixtures/synthetic-workflow.json').read_text())
        self.assertEqual(self.client.get(URL+'/attempts').json(),data['listing'])
        self.assertEqual(self.client.get(URL+'/attempts/synthetic-attempt-demo').json(),data['detail'])
        self.assertEqual(self.client.get(URL+'/summary').json(),data['summary'])

    def test_different_concurrent_operations_serialize_or_refuse_safely(self):
        def execute(week):
            try:return week,self.run_week(week)['attempt']['status']
            except journal.Error:return week,'refused'
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(execute,(45,46)))
        succeeded=[w for w,status in results if status=='succeeded'];self.assertTrue(succeeded)
        expected=fixture('positive',f'2026-W{max(succeeded)}')['manifest']['batch']['captured_at']
        self.assertEqual(self.state()['last_seen_at'],expected)

    def test_changed_fixture_version_is_rejected_not_implicitly_superseded(self):
        self.run_week();before=self.dump(self.journal,journal),self.dump(self.inv,inv)
        changed=fixture('positive','2026-W45');changed['manifest']['fixture_version']='2.0.0'
        from backend.app.governance.readiness import fingerprint
        changed['fixture_sha256']=fingerprint(changed['manifest'])
        with patch.object(runner,'fixture',return_value=changed):
            with self.assertRaises(ValueError):self.run_week(attempt='synthetic-attempt-version-change')
        self.assertEqual(before,(self.dump(self.journal,journal),self.dump(self.inv,inv)))

    def test_reconciliation_between_claim_and_work_prevents_late_execution(self):
        before=self.dump(self.inv,inv)
        def reconcile(stage):
            if stage=='after_started':runner.reconcile(self.journal,self.inv,attempt_id='synthetic-attempt-week-45',at=AT)
        with self.assertRaises(journal.Error):self.run_week(hook=reconcile)
        self.assertEqual(before,self.dump(self.inv,inv));self.assertEqual(journal.detail(self.journal,'synthetic-attempt-week-45')['attempt']['status'],'interrupted')

    def test_backwards_attempt_and_invalid_finish_clocks_rejected(self):
        with self.assertRaises(journal.Error):self.run_week(finished_at='2026-12-09T12:00:00Z')
        self.run_week()
        with self.assertRaises(journal.Error):runner.run(self.journal,self.inv,fixture_name='positive',period='2026-W46',attempt_id='synthetic-attempt-older-clock',at='2026-12-09T12:00:00Z')

    def test_cli_failed_outcome_and_argument_errors_are_sanitized(self):
        capture=io.StringIO()
        with redirect_stdout(capture):
            code=main(['run','--journal',str(self.journal),'--inventory-db',str(self.inv),'--fixture','failed','--period','2026-W45','--attempt-id','synthetic-attempt-cli-failed','--at',AT])
            with self.assertRaises(SystemExit) as exc:main(['run','--fixture','PRIVATE-SECRET'])
        self.assertEqual(code,1);self.assertEqual(exc.exception.code,2);self.assertNotIn('PRIVATE-SECRET',capture.getvalue())
