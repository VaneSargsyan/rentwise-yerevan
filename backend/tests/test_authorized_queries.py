"""Authorized queries: synthetic fixtures, temporary SQLite, no real WSE access."""
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

from rdflib import Graph, Literal
from rdflib.namespace import RDF

from backend.tests import test_phase2_extraction as fixtures
from backend.tests.test_observation_verification import ROW, TIME
from backend.tests.test_source_permissions import GRANT
from backend.app.knowledge import authorized_queries as queries
from backend.app.knowledge import authorized_ontology as bridge
from backend.app.knowledge import rental_queries as synthetic
from backend.app.knowledge import rental_ontology as ontology
from backend.app.db.permission_repository import manage_permission
from backend.app.db.observation_repository import manage_observation
from backend.app.db.feature_authorization_repository import authorize_features
from backend.app.db.ingestion_repository import commit_ingestion
from backend.app.ingestion.wse_pipeline import process_properties
from scripts.query_authorized_ontology import main

RW, BR = bridge.RW, bridge.BR


def values(report,key):
    return [row[key]['value'] if row[key] is not None else None for row in report['rows']]


class TestAuthorizedQueries(unittest.TestCase):
    sql=fixtures.TestPhase2Extraction.sql
    dump=fixtures.TestPhase2Extraction.dump
    capture_now=fixtures.TestPhase2Extraction.capture_now

    def setUp(self):
        fixtures.TestPhase2Extraction.setUp(self)

    def query(self,operation='distances',filters=None,**changes):
        return queries.query_authorized_ontology(self.path,operation=operation,filters=filters,
            **dict(self.extract_request,**changes))

    def test_all_nine_operations_and_original_interface(self):
        expected={'districts':12,'apartments':1,'metro':1,'universities':1,'distances':3,
                  'tiers':0,'tier-definitions':4,'coordinates':34,'evidence':38}
        self.assertEqual(set(expected),set(queries.QUERIES))
        for operation,count in expected.items():
            filters={'district':'arabkir'} if operation=='apartments' else None
            with self.subTest(operation=operation):
                report=self.query(operation,filters)
                self.assertEqual(report['eligibility'],'ready')
                self.assertEqual(report['row_count'],count)
                self.assertTrue(report['authorization_rechecked'])
        old=synthetic.OntologyQueries.from_artifact()
        self.assertEqual(old.run('apartments',district='kentron')['row_count'],1)
        graph,_=bridge.build_authorized_ontology(self.path,**self.extract_request)
        with self.assertRaises(ValueError):
            synthetic.OntologyQueries(graph)

    def test_explicit_observation_run_and_source_filters(self):
        report=self.query(filters={'observation_id':'o1','listing_id':'wse:1'})
        self.assertEqual(report['row_count'],3)
        self.assertEqual(set(values(report,'observationId')),{'o1'})
        self.assertEqual(set(values(report,'runId')),{self.run})
        self.assertEqual(set(values(report,'authorizationId')),{'build1'})
        self.assertEqual(set(values(report,'verificationId')),{'v1'})
        self.assertEqual(self.query(filters={'observation_id':'missing'})['row_count'],0)
        self.assertEqual(self.query(filters={'listing_id':'wse:999'})['row_count'],0)
        self.assertEqual(self.query('apartments',{'district':'kentron'})['row_count'],0)

    def test_arbitrary_graph_and_cached_input_refused(self):
        graph,report=bridge.build_authorized_ontology(self.path,**self.extract_request)
        with self.assertRaises(ValueError):
            queries.query_authorized_ontology(graph,operation='distances',**self.extract_request)
        with self.assertRaises(TypeError):
            queries.query_authorized_ontology(self.path,operation='distances',graph=graph,**self.extract_request)
        with self.assertRaises(ValueError):
            self.query(filters={'graph':graph})
        with self.assertRaises(ValueError):
            self.query(filters={'authorization_report':report})

    def test_authorization_rejection_for_all_nine_operations(self):
        for operation in queries.QUERIES:
            filters={'district':'arabkir'} if operation=='apartments' else None
            report=self.query(operation,filters,authorization_id='missing')
            self.assertEqual(report['eligibility'],'denied')
            self.assertEqual(report['rows'],[])
            self.assertIn('missing_authorization',report['reason_codes'])
        for change in (dict(ingestion_run_id='wrong'),dict(purpose='ml_training'),
                       dict(noncommercial=False),dict(excludes_personal_data=False)):
            self.assertEqual(self.query(**change)['eligibility'],'denied')

    def test_fresh_recheck_after_permission_withdrawal(self):
        original=queries.build_authorized_ontology
        with patch.object(queries,'build_authorized_ontology',wraps=original) as build:
            self.assertEqual(self.query()['row_count'],3)
            self.assertEqual(self.query()['row_count'],3)
            self.assertEqual(build.call_count,2)
        manage_permission(self.path,'event',dict(id='withdraw',grant_id='g1',event_type='withdrawn',
            effective_at=TIME,recorded_at=TIME,actor='synthetic'),commit=True)
        report=self.query()
        self.assertEqual(report['rows'],[])
        self.assertIn('permission_withdrawn',report['reason_codes'])
        self.assertFalse(report['graph_cached'])

    def test_changed_material_and_stale_verification_rechecked(self):
        self.assertEqual(self.query()['row_count'],3)
        manage_observation(self.path,'verify',dict(self.verify,id='v2',supersedes_id='v1'),commit=True)
        self.assertEqual(self.query()['row_count'],0)
        self.sql('UPDATE listings SET area_sqm=65')
        report=self.query()
        self.assertIn('selected_run_incompatible',report['reason_codes'])
        self.assertEqual(report['rows'],[])

    def test_permission_ambiguity_replacement_and_expiry(self):
        manage_permission(self.path,'grant',dict(GRANT,id='g2',expires_at='2099-01-01T00:00:00Z'),commit=True)
        self.assertEqual(self.query()['rows'],[])
        manage_permission(self.path,'event',dict(id='replace',grant_id='g1',event_type='superseded',replacement_grant_id='g2',
            effective_at=TIME,recorded_at=TIME,actor='synthetic'),commit=True)
        self.assertEqual(self.query()['rows'],[])
        authorize_features(self.path,dict(self.request,id='build2'),commit=True)
        self.assertEqual(self.query(authorization_id='build2')['row_count'],3)
        self.assertEqual(self.query(authorization_id='build2',evaluated_at='2099-01-01T00:00:00Z')['rows'],[])

    def test_cross_run_union_does_not_cross_join_distances(self):
        first,first_report=bridge.build_authorized_ontology(self.path,**self.extract_request)
        result=process_properties([dict(ROW,area=65)],observed_at='2026-11-02T00:00:00Z')
        run2=commit_ingestion(result,self.path)
        at=self.sql('SELECT completed_at FROM ingestion_runs WHERE id=?',(run2,))[0][0]
        manage_observation(self.path,'capture',dict(self.capture,id='o2',ingestion_run_id=run2,run_items=result.items),commit=True)
        manage_observation(self.path,'verify',dict(self.verify,id='v2',observation_id='o2',decided_at=at),commit=True)
        authorize_features(self.path,dict(self.request,id='build2',ingestion_run_id=run2,evaluated_at=at),commit=True)
        context=dict(self.extract_request,ingestion_run_id=run2,authorization_id='build2',evaluated_at=at)
        second,second_report=bridge.build_authorized_ontology(self.path,**context)
        combined=first+second
        # Private fixed query algebra is probed on a synthetic union only. The
        # public interface never accepts this graph or permits stale run reuse.
        for report,observation in ((first_report,'o1'),(second_report,'o2')):
            rows=list(combined.query(queries._prepared('distances'),initBindings=queries._scope(report)))
            self.assertEqual(len(rows),3)
            self.assertEqual({str(row.observationId) for row in rows},{observation})
        current=self.query(ingestion_run_id=run2,authorization_id='build2',evaluated_at=at)
        self.assertEqual(current['row_count'],3)
        self.assertEqual(set(values(current,'observationId')),{'o2'})
        self.assertEqual(self.query(evaluated_at=at)['rows'],[])

    def test_two_observations_same_apartment_no_distance_multiplication(self):
        graph,report=bridge.build_authorized_ontology(self.path,**self.extract_request)
        original=bridge.observation_uri('o1')
        new=bridge.observation_uri('o-extra')
        old_ver=graph.value(original,BR.technicallyVerifiedBy)
        new_ver=ontology.DATA['verification:v-extra']
        old_proximities=list(graph.objects(original,BR.calculatedProximity))
        mapping={original:new,old_ver:new_ver}
        mapping.update({p:ontology.DATA['test-proximity:'+str(i)] for i,p in enumerate(old_proximities)})
        for subject in (original,old_ver,*old_proximities):
            for s,p,o in list(graph.triples((subject,None,None))):
                graph.add((mapping.get(s,s),p,mapping.get(o,o)))
        graph.remove((new,BR.observationId,None))
        graph.add((new,BR.observationId,Literal('o-extra')))
        graph.add((ontology.URIRef(report['dataset_uri']),BR.member,new))
        rows=list(graph.query(queries._prepared('distances'),initBindings=queries._scope(report)))
        self.assertEqual(len(rows),6)
        self.assertEqual(sum(str(r.observationId)=='o1' for r in rows),3)
        self.assertEqual(sum(str(r.observationId)=='o-extra' for r in rows),3)
        self.assertEqual(len({(str(r.observationId),str(r.proximity)) for r in rows}),6)

    def test_missing_relationships_are_not_fabricated(self):
        graph,report=bridge.build_authorized_ontology(self.path,**self.extract_request)
        graph.remove((bridge.observation_uri('o1'),BR.calculatedProximity,None))
        for operation in ('distances','metro','universities'):
            self.assertEqual(list(graph.query(queries._prepared(operation),initBindings=queries._scope(report))),[])
        self.assertEqual(self.query('metro',{'relationship':'nearby'})['row_count'],0)
        self.assertEqual(self.query('tiers')['row_count'],0)

    def test_reference_metadata_and_uncertainty_preserved(self):
        report=self.query('coordinates')
        self.assertEqual(report['reference_coordinate_status_counts'],{'unverified':34})
        self.assertEqual(set(values(report,'coordinateStatus')),{'unverified'})
        self.assertTrue(all(r['verifiedOn'] is None for r in report['rows']))
        self.assertEqual(values(report,'identityStatus').count('confirmed'),12)
        distances=self.query()
        self.assertEqual(set(values(distances,'unit')),{'km'})
        self.assertEqual(set(values(distances,'method')),{'straight_line_haversine'})
        self.assertEqual(set(values(distances,'targetCoordinateStatus')),{'unverified'})
        self.assertFalse(distances['production_valuation'])

    def test_safe_bound_filters_and_no_arbitrary_sparql(self):
        for operation,filters in (('apartments',{'district':'kentron } UNION {?s ?p ?o}'}),
            ('distances',{'observation_id':'o1 } SERVICE <https://example.invalid> {}'}),
            ('distances',{'listing_id':'wse:1> } SELECT * WHERE {?s ?p ?o}'}),
            ('coordinates',{'reference_id':'local:x> { ?s ?p ?o }'}),
            ('metro',{'relationship':'arbitrary'})):
            with self.assertRaises(ValueError):
                self.query(operation,filters)
        with self.assertRaises(ValueError):
            self.query('SELECT * WHERE {?s ?p ?o}')
        with self.assertRaises(ValueError):
            self.query(filters={'graph_uri':'file:///private/data'})
        report=self.query(filters={'observation_id':'o1'})
        self.assertEqual(report['row_count'],3)

    def test_prepared_query_uses_init_bindings(self):
        original=Graph.query
        calls=[]
        def inspect(graph,query,*args,**kwargs):
            self.assertNotIsInstance(query,str)
            calls.append(kwargs['initBindings'])
            return original(graph,query,*args,**kwargs)
        with patch.object(Graph,'query',new=inspect):
            self.query(filters={'observation_id':'o1'})
        self.assertEqual(calls[0]['observationId'],Literal('o1'))
        self.assertEqual(calls[0]['runId'],Literal(self.run))
        self.assertEqual(calls[0]['authorizationId'],Literal('build1'))

    def test_read_only_single_database_connection_and_artifact(self):
        before=self.dump()
        artifact=ontology.ARTIFACT_PATH.read_bytes()
        db_hash=hashlib.sha256(self.path.read_bytes()).hexdigest()
        original=sqlite3.connect
        with patch('sqlite3.connect',wraps=original) as connect:
            self.query()
        self.assertEqual(connect.call_count,1)
        self.assertIn('mode=ro',connect.call_args.args[0])
        self.assertEqual(before,self.dump())
        self.assertEqual(db_hash,hashlib.sha256(self.path.read_bytes()).hexdigest())
        self.assertEqual(artifact,ontology.ARTIFACT_PATH.read_bytes())

    def test_protected_database_paths_and_aliases_rejected_before_open(self):
        alias=self.path.parent/'alias.sqlite'
        alias.symlink_to(self.path)
        for key in ('RENTWISE_STAGE_DB','RENTWISE_REPLAY_DB'):
            with patch.dict(os.environ,{key:str(self.path)}),patch.object(queries,'build_authorized_ontology',side_effect=AssertionError('Must not open')):
                for path in (self.path,alias):
                    with self.assertRaises(ValueError):
                        queries.query_authorized_ontology(path,operation='distances',**self.extract_request)
        with patch('backend.app.db.permission_repository.DB_PATH',self.path):
            with self.assertRaises(ValueError):
                self.query()

    def test_deterministic_result_order_and_cli_processes(self):
        self.assertEqual(self.query(),self.query())
        command=[sys.executable,'-B','scripts/query_authorized_ontology.py','distances','--db',str(self.path),
            '--run-id',self.run,'--authorization-id','build1','--purpose','statistical_analysis',
            '--evaluated-at',self.extract_request['evaluated_at'],'--noncommercial','--exclude-personal-data']
        output=[subprocess.check_output(command,env=dict(os.environ,PYTHONHASHSEED=seed)) for seed in ('1','2')]
        self.assertEqual(output[0],output[1])

    def test_privacy_no_raw_descriptions_and_safe_cli_errors(self):
        self.sql("UPDATE listings SET condition='PRIVATE_SENTINEL',source_url='https://example.invalid/PRIVATE_SENTINEL'")
        report=self.query('apartments',{'district':'arabkir'})
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(report))
        self.assertNotIn('private-evidence:',json.dumps(report))
        self.assertNotIn(str(self.path),json.dumps(report))
        err=io.StringIO()
        with redirect_stderr(err):
            result=main(['distances','--db',str(self.path),'--run-id',self.run,'--authorization-id','build1',
                '--purpose','statistical_analysis','--evaluated-at',self.extract_request['evaluated_at'],
                '--observation-id','PRIVATE_SENTINEL }'])
        self.assertEqual(result,1)
        self.assertNotIn('PRIVATE_SENTINEL',err.getvalue())

    def test_synthetic_facade_unchanged_and_empty_authorized_context(self):
        expected={name:result['row_count'] for name,result in synthetic.OntologyQueries.from_artifact().demo().items()}
        self.assertEqual(expected,{'apartments':1,'districts':12,'metro':1,'universities':1,'distances':3,
            'tiers':1,'tier-definitions':4,'coordinates':34,'evidence':38})
        report=self.query(authorization_id='missing')
        self.assertEqual(report['row_count'],0)
        self.assertFalse(report['graph_cached'])

    def test_snapshot_binding_ignores_other_authorization(self):
        graph,report=bridge.build_authorized_ontology(self.path,**self.extract_request)
        authorize_features(self.path,dict(self.request,id='build2'),commit=True)
        second,second_report=bridge.build_authorized_ontology(self.path,**dict(self.extract_request,authorization_id='build2'))
        combined=graph+second
        for context in (report,second_report):
            rows=list(combined.query(queries._prepared('distances'),initBindings=queries._scope(context)))
            self.assertEqual(len(rows),3)
            self.assertEqual({str(r.authorizationId) for r in rows},{context['authorization_id']})

    def test_import_has_no_io(self):
        import importlib
        with patch.object(Path,'read_bytes',side_effect=AssertionError('No import reads')),patch('sqlite3.connect',side_effect=AssertionError('No database')):
            importlib.reload(queries)


if __name__=='__main__':
    unittest.main()
