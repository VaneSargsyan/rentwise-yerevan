"""Real in-process HTTP + existing CLI/service acceptance. Temporary synthetic state only."""
from contextlib import ExitStack,redirect_stdout
from datetime import datetime,timezone
import io,json,sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.app.research import create_research_app
from backend.app.db import synthetic_reviews as reviews,synthetic_inventory as inventory,workflow_journal as journal
from backend.app.datasets import weekly_runner
from backend.app.datasets.synthetic_inventory import listing_key
from scripts.manage_synthetic_reviews import main as review_cli
from scripts.manage_synthetic_inventory import main as inventory_cli
from scripts.manage_synthetic_workflow import main as workflow_cli

PREFIX='/api/research/synthetic'
AT='2026-12-10T12:00:00Z'  # Injected synthetic clock; not actual collection evidence.


class DemoClock(datetime):
    @classmethod
    def now(cls,tz=None):return datetime.fromisoformat(AT.replace('Z','+00:00')).astimezone(tz or timezone.utc)


class SyntheticAcceptance(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='rentwise-acceptance-');self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.review=self.root/'synthetic-review-acceptance.sqlite3'
        self.inventory=self.root/'synthetic-inventory-acceptance.sqlite3'
        self.journal=self.root/'synthetic-workflow-acceptance.sqlite3'
        self.guards=ExitStack();self.addCleanup(self.guards.close)
        # These guards inspect actual attempted calls; HTTP bodies/results are never mocked.
        for target in ('socket.getaddrinfo','socket.create_connection','requests.Session','requests.post',
                       'urllib.request.urlopen','joblib.load','joblib.dump'):
            self.guards.enter_context(patch(target,side_effect=AssertionError('forbidden external I/O')))
        connect=sqlite3.connect
        def local_connect(path,*args,**kwargs):
            value=str(path)
            self.assertTrue(value==':memory:' or value.startswith(str(self.root)+'/') or value.startswith(str(self.root.resolve())+'/') or value.startswith(self.root.resolve().as_uri()+'/'),value)
            return connect(path,*args,**kwargs)
        self.guards.enter_context(patch.object(sqlite3,'connect',side_effect=local_connect))
        self.guards.enter_context(patch.object(reviews,'datetime',DemoClock))
    def app(self):return create_research_app(review_db_path=self.review,inventory_db_path=self.inventory,workflow_db_path=self.journal)
    def client(self):
        c=TestClient(self.app(),base_url='http://127.0.0.1:8001',client=('127.0.0.1',50101));c.__enter__();self.addCleanup(c.__exit__,None,None,None);return c
    def cli(self,entry,args):
        capture=io.StringIO()
        with redirect_stdout(capture):code=entry(args)
        self.assertEqual(code,0,capture.getvalue());return json.loads(capture.getvalue())
    def initialize(self):
        for entry,path in ((review_cli,self.review),(inventory_cli,self.inventory)):
            for op in ('init','seed'):self.cli(entry,['--db',str(path),op])
        self.cli(workflow_cli,['init-journal','--journal',str(self.journal),'--inventory-db',str(self.inventory)])
    def week(self,number,name='positive'):
        return self.cli(workflow_cli,['run','--journal',str(self.journal),'--inventory-db',str(self.inventory),
            '--period',f'2026-W{number}','--fixture',name,'--attempt-id',f'synthetic-attempt-acceptance-{number}','--at',AT])
    def ok(self,response):self.assertEqual(response.status_code,200,response.text);return response.json()
    def snapshots(self):return tuple(p.read_bytes() for p in (self.review,self.inventory,self.journal))

    def test_lab_schedule_reads_actual_journal_history(self):
        self.initialize()
        self.week(45)
        report = self.ok(self.client().get(PREFIX + '/lab/schedule'))
        self.assertEqual(report['journal_status'], 'available')
        self.assertEqual(report['last_success']['attempt_id'], 'synthetic-attempt-acceptance-45')
        self.assertIsNone(report['next_run'])

    def test_actual_app_openapi_routes_and_uninitialized_readiness(self):
        c=self.client();schema=self.ok(c.get('/openapi.json'))
        required={PREFIX+s for s in ('/estimate','/estimate-interval','/district-statistics','/risk-indicators','/coordinate-valuation','/ontology/explore',
            '/outlier-reviews','/outlier-reviews/{review_id}','/outlier-reviews/{review_id}/history',
            '/inventory','/inventory/{listing_id}','/inventory/{listing_id}/history',
            '/workflow/attempts','/workflow/attempts/{attempt_id}','/workflow/summary','/lab/parsing','/lab/pipeline','/lab/schedule')}
        self.assertEqual(set(schema['paths']),required)
        operations=[(path,method) for path,methods in schema['paths'].items() for method in methods]
        self.assertEqual(len(operations),19)
        self.assertEqual(c.get('/health').status_code,404)  # No dedicated research readiness endpoint exists.
        for path in ('/outlier-reviews','/inventory','/workflow/attempts'):
            response=c.get(PREFIX+path);self.assertEqual(response.status_code,503);self.assertEqual(set(response.json()),{'detail'})
        self.assertFalse(any(p.exists() for p in (self.review,self.inventory,self.journal)))
        for path in ('/api/predict','/api/price-index','/api/location/analyze'):self.assertEqual(c.get(path).status_code,404)
        print('ACCEPTANCE '+json.dumps(dict(case='startup_openapi',path_count=len(required),http_operation_count=len(operations),health_status=404,uninitialized_storage_status=503,automatic_initialization=False)))

    def test_eight_features_and_persistent_lifecycle_end_to_end(self):
        self.initialize();c=self.client()
        request=dict(district='Ավան',area_sqm=65.,rooms=2,floor=0,total_floors=9)
        estimate=self.ok(c.post(PREFIX+'/estimate',json=request))
        self.assertEqual(estimate,self.ok(c.post(PREFIX+'/estimate',json=request)))
        self.assertEqual(estimate['training_provenance']['kind'],'synthetic_only');self.assertGreater(estimate['estimated_monthly_rent_amd'],0)
        self.assertFalse(estimate['uncertainty_available']);self.assertFalse(estimate['verified_fair_market_rent'])
        self.assertNotIn('floor',estimate['missing_features'])
        missing=self.ok(c.post(PREFIX+'/estimate',json=dict(request,floor=None)));self.assertIn('floor',missing['missing_features'])
        statistics=self.ok(c.get(PREFIX+'/district-statistics'));self.assertEqual(len(statistics['districts']),12)
        arabkir=next(r for r in statistics['districts'] if r['district']=='Արաբկիր');self.assertEqual(arabkir['monthly_rent_amd']['sample_stddev'],100000)
        risk=self.ok(c.get(PREFIX+'/risk-indicators'));self.assertEqual(risk['outcome_counts']['review_recommended'],2);self.assertFalse(risk['rules_semantics']['aggregate_score'])
        coordinate=self.ok(c.post(PREFIX+'/coordinate-valuation',json=dict(latitude=10.5,longitude=20.5,area_sqm=60.,rooms=2,floor=0,total_floors=9)))
        self.assertEqual(coordinate['outcome'],'synthetic_research_estimate');self.assertFalse(coordinate['coordinate_valuation_enabled']);self.assertFalse(coordinate['real_data_eligible'])
        ontology=self.ok(c.get(PREFIX+'/ontology/explore'));self.assertEqual(ontology['returned_count'],21);self.assertFalse(ontology['operational_authorization'])
        queue=self.ok(c.get(PREFIX+'/outlier-reviews'));self.assertEqual(queue['total'],2);rid=queue['reviews'][0]['id']
        headers={'X-Rentwise-Synthetic-Review':'local-demo'}
        for revision,status,note in ((0,'under_review','Demo comparison'),(1,'reviewed','Synthetic comparison completed')):
            body=dict(status=status,expected_revision=revision,request_id=f'acceptance-review-{revision}',note=note)
            result=self.ok(c.patch(PREFIX+'/outlier-reviews/'+rid,json=body,headers=headers));self.assertEqual(result['review']['status'],status)
        before_review=self.review.read_bytes();self.cli(review_cli,['--db',str(self.review),'seed']);self.assertEqual(before_review,self.review.read_bytes())
        states=[];summaries=[]
        for week,name in ((45,'positive'),(46,'complete-absence'),(47,'complete-absence'),(48,'complete-absence'),(49,'restore')):
            record=self.week(week,name)['attempt'];summaries.append(record['summary'])
            states.append(self.ok(c.get(PREFIX+'/inventory/'+listing_key('1')))['listing']['status'])
        self.assertEqual(states,['active','active','stale_candidate','archived','active'])
        before=self.snapshots();duplicate=self.week(49,'restore');self.assertTrue(duplicate['replayed']);self.assertEqual(before,self.snapshots())
        reopened=self.client()
        review=self.ok(reopened.get(PREFIX+'/outlier-reviews/'+rid));history=self.ok(reopened.get(PREFIX+'/outlier-reviews/'+rid+'/history'))
        self.assertEqual(review['review']['status'],'reviewed');self.assertEqual(history['total'],3);self.assertEqual(before_review,self.review.read_bytes())
        inv=self.ok(reopened.get(PREFIX+'/inventory/'+listing_key('1')));self.assertEqual(inv['listing']['status'],'active')
        inv_history=self.ok(reopened.get(PREFIX+'/inventory/'+listing_key('1')+'/history'));self.assertEqual(inv_history['total'],8)
        attempts=self.ok(reopened.get(PREFIX+'/workflow/attempts'));self.assertEqual(attempts['total'],5)
        self.assertTrue(all(a['status']=='succeeded' for a in attempts['attempts']))
        before=self.snapshots()
        for path in ('/outlier-reviews','/inventory','/workflow/summary'):self.ok(reopened.get(PREFIX+path))
        self.assertEqual(before,self.snapshots())
        print('ACCEPTANCE '+json.dumps(dict(case='eight_features_and_reopen',synthetic_only=True,
            estimate_amd=estimate['estimated_monthly_rent_amd'],selected_model=estimate['selected_model'],model_version=estimate['model_version'],
            training_sha256=estimate['training_provenance']['dataset_sha256'],uncertainty_available=False,verified_fair_market_rent=False,
            district_count=12,arabkir_sample_stddev_amd=100000,risk_review_recommended=2,coordinate_outcome=coordinate['outcome'],
            ontology_entities=21,review_status='reviewed',review_events=3,inventory_states=states,inventory_events=8,
            successful_workflow_attempts=5,stale=sum(s['stale_listings'] for s in summaries),archived=sum(s['archived_listings'] for s in summaries),restored=sum(s['restored_listings'] for s in summaries),read_only_bytes_unchanged=True),sort_keys=True))

    def test_recovery_reconciliation_and_explicit_unresolved_evidence(self):
        self.initialize()
        def crash(stage):
            if stage=='after_inventory_commit':raise weekly_runner.SimulatedCrash('synthetic injected interruption')
        with self.assertRaises(weekly_runner.SimulatedCrash):weekly_runner.run(self.journal,self.inventory,fixture_name='positive',period='2026-W45',attempt_id='synthetic-attempt-recovery',at=AT,hook=crash)
        c=self.client();self.assertEqual(self.ok(c.get(PREFIX+'/workflow/attempts/synthetic-attempt-recovery'))['attempt']['status'],'started')
        before_inventory=self.inventory.read_bytes()
        # Fault injection affects only evidence availability, never fakes a successful response.
        with patch('backend.app.db.workflow_inventory.receipt',side_effect=OSError('synthetic unavailable evidence')):
            result=weekly_runner.reconcile(self.journal,self.inventory,attempt_id='synthetic-attempt-recovery',at=AT)
        self.assertEqual(result['attempt']['status'],'interrupted');self.assertEqual(result['attempt']['error_category'],'inventory_evidence_unavailable')
        refused=io.StringIO()
        with redirect_stdout(refused):
            code=workflow_cli(['run','--journal',str(self.journal),'--inventory-db',str(self.inventory),'--period','2026-W46','--fixture','positive','--attempt-id','synthetic-attempt-blocked','--at',AT])
        self.assertEqual(code,2);self.assertEqual(json.loads(refused.getvalue())['error'],'synthetic_workflow_refused')
        result=weekly_runner.reconcile(self.journal,self.inventory,attempt_id='synthetic-attempt-recovery',at=AT)
        self.assertEqual(result['attempt']['status'],'succeeded');self.assertTrue(result['attempt']['reconciled']);self.assertEqual(before_inventory,self.inventory.read_bytes())
        print('ACCEPTANCE '+json.dumps(dict(case='receipt_recovery',statuses=['started','interrupted','succeeded'],unresolved_reason='inventory_evidence_unavailable',inventory_replayed=False)))

    def test_partial_failed_snapshots_and_review_revision_conflicts(self):
        self.initialize();c=self.client();rid=self.ok(c.get(PREFIX+'/outlier-reviews'))['reviews'][0]['id'];url=PREFIX+'/outlier-reviews/'+rid
        body=dict(status='under_review',expected_revision=0,request_id='acceptance-conflict-first',note=None)
        self.ok(c.patch(url,json=body,headers={'X-Rentwise-Synthetic-Review':'local-demo'}));before=self.review.read_bytes()
        response=c.patch(url,json=dict(body,request_id='acceptance-conflict-second'),headers={'X-Rentwise-Synthetic-Review':'local-demo'})
        self.assertEqual(response.status_code,409);self.assertEqual(before,self.review.read_bytes())
        self.week(45,'complete-absence');self.week(46,'partial')
        result=weekly_runner.run(self.journal,self.inventory,fixture_name='failed',period='2026-W47',attempt_id='synthetic-attempt-source-failed',at=AT)
        self.assertEqual(result['attempt']['status'],'failed')
        record=self.ok(c.get(PREFIX+'/inventory/'+listing_key('1')))['listing'];self.assertEqual(record['status'],'active');self.assertEqual(record['absence_dates'],[])
        print('ACCEPTANCE '+json.dumps(dict(case='insufficient_evidence_and_conflict',review_conflict_http=409,inventory_status='active',qualifying_absences=0,source_attempt_status='failed')))

    def test_negative_http_boundaries_and_sanitized_errors(self):
        self.initialize();c=self.client()
        for suffix in ('/outlier-reviews','/inventory','/workflow/attempts'):
            self.assertEqual(c.get(PREFIX+suffix+'?db=PRIVATE_SENTINEL').status_code,422)
            self.assertEqual(c.get(PREFIX+suffix+'?limit=51').status_code,422)
            self.assertEqual(c.get(PREFIX+suffix,headers={'Origin':'https://invalid.example'}).status_code,403)
        for query in ('sparql=SELECT+*+WHERE+%7B%7D','url=https%3A%2F%2Finvalid.example','graph=PRIVATE_SENTINEL'):
            r=c.get(PREFIX+'/ontology/explore?'+query);self.assertEqual(r.status_code,422);self.assertNotIn('PRIVATE_SENTINEL',r.text)
        for body in (dict(district='PRIVATE_SENTINEL',area_sqm=60),dict(district='Ավան',area_sqm=0),dict(district='Ավան',area_sqm=60,coordinates=[1,2])):
            r=c.post(PREFIX+'/estimate',json=body);self.assertEqual(r.status_code,422);self.assertNotIn('PRIVATE_SENTINEL',r.text)
        for suffix in ('/workflow/run','/workflow/reconcile','/inventory/cleanup'):
            self.assertIn(c.post(PREFIX+suffix,json={}).status_code,(404,405))
        print('ACCEPTANCE '+json.dumps(dict(case='negative_http',invalid_input_http=422,cross_origin_storage_http=403,execution_endpoints_absent=True,arbitrary_sparql_or_remote_graph=False)))
