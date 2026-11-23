"""Read-only HTTP over a server-owned, entirely invented RDF fixture."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import hashlib
from pathlib import Path
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from rdflib import Graph
from rdflib.namespace import RDF
from backend.app.research import create_research_app
from backend.app.api.ontology_research import OntologyExplorerProvider
from backend.app.api.ontology_schemas import ExplorerFilters
from backend.app.knowledge.ontology_explorer import OntologyExplorer, CATEGORIES, RELATIONS
from backend.app.knowledge.synthetic_ontology import build_explorer_graph
from backend.app.knowledge.rental_ontology import (ARTIFACT_PATH, RW, EXAMPLE, VERSION, DISTRICT_SLUGS,
    build_schema_graph, build_ontology, turtle_bytes)
from backend.app.knowledge.rental_queries import OntologyQueries
from backend.app.governance.operational_authorization import evaluate_operational_authorization

URL='/api/research/synthetic/ontology/explore'


class OntologyExplorerTests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(create_research_app());self.client.__enter__()
        self.addCleanup(self.client.__exit__,None,None,None)

    def get(self,**params):return self.client.get(URL,params=params)

    def test_success_categories_and_deterministic_ordering(self):
        response=self.get();self.assertEqual(response.status_code,200)
        data=response.json();self.assertEqual(data,self.get().json())
        self.assertEqual(data['categories'],list(CATEGORIES));self.assertEqual(data['relationship_types'],list(RELATIONS))
        self.assertEqual(data['returned_count'],21)
        self.assertEqual([e['id'] for e in data['entities']],sorted(e['id'] for e in data['entities']))

    def test_all_categories_and_twelve_stable_districts(self):
        for category in CATEGORIES:
            rows=self.get(category=category).json()['entities']
            self.assertTrue(rows);self.assertTrue(all(e['type']==category for e in rows))
        self.assertEqual({e['id'] for e in self.get(category='district').json()['entities']},
                         {'district:'+s for s in DISTRICT_SLUGS})

    def test_actual_relationships_and_honest_center_path(self):
        entity=self.get(entity_id='apartment:a').json()['entities'][0]
        relations=entity['relationships'];self.assertEqual(len(relations),7)
        center=next(r for r in relations if r['target_type']=='city_center')
        self.assertEqual(center['type'],'hasProximityObservation')
        self.assertEqual(center['path'],['hasProximityObservation','proximityTarget'])
        self.assertEqual(center['unit'],'km');self.assertEqual(center['method'],'Haversine straight-line')
        zero=next(r for r in relations if r['type']=='hasProximityObservation' and r['target_type']=='metro')
        self.assertEqual(zero['distance_km'],0)
        self.assertFalse(any(r['type']=='nearbyAmenity' for r in relations))

    def test_missing_coordinates_and_relationships_not_fabricated(self):
        entity=self.get(entity_id='apartment:b').json()['entities'][0]
        self.assertEqual(entity['coordinate_status'],'unavailable')
        self.assertEqual([r['type'] for r in entity['relationships']],['locatedInDistrict'])
        data=self.get(entity_id='apartment:b',relationship='nearestMetro').json()
        self.assertEqual(data['entities'][0]['relationships'],[])

    def test_unknown_entity_is_explicit_empty(self):
        data=self.get(entity_id='apartment:unknown').json()
        self.assertEqual(data['outcome'],'empty');self.assertEqual(data['total_count'],0);self.assertEqual(data['entities'],[])

    def test_strict_filters_invalid_query_and_duplicate_fields_sanitized(self):
        for query in ['?category=private','?sort=desc','?limit=0','?limit=41','?limit=01','?limit=NaN',
                      '?category=apartment&category=apartment','?entity_id=urn:private',
                      '?sparql=SERVICE%20PRIVATE_SECRET','?path=PRIVATE_SECRET','?relationship=DELETE']:
            with self.subTest(query=query):
                response=self.client.get(URL+query)
                self.assertEqual(response.status_code,422)
                self.assertEqual(response.json(),{'detail':{'code':'invalid_request','fields':[]}})
                self.assertNotIn('PRIVATE_SECRET',response.text)

    def test_limit_bounded_and_no_pagination_claim(self):
        data=self.get(limit=1).json()
        self.assertEqual(data['returned_count'],1);self.assertEqual(data['total_count'],21);self.assertTrue(data['truncated'])
        self.assertEqual(self.get(limit=40).json()['returned_count'],21)
        self.assertEqual(self.get(offset=1).status_code,422)

    def test_relationship_filter_changes_only_explicit_edges(self):
        data=self.get(category='apartment',relationship='hasValueTier').json()
        self.assertEqual(len(data['entities']),2)
        self.assertTrue(all(r['type']=='hasValueTier' for e in data['entities'] for r in e['relationships']))

    def test_body_mutations_and_remote_parameters_rejected(self):
        self.assertEqual(self.client.request('GET',URL,json={'query':'LOAD PRIVATE'}).status_code,422)
        for method in ('post','put','patch','delete'):
            self.assertEqual(getattr(self.client,method)(URL).status_code,405)
        for key in ('url','file','service','query','graph'):
            self.assertEqual(self.get(**{key:'PRIVATE'}).status_code,422)

    def test_no_remote_loading_mutation_network_database_files_or_ml(self):
        with ExitStack() as stack:
            for name in ('builtins.open','pathlib.Path.read_text','pathlib.Path.read_bytes','sqlite3.connect',
                         'requests.Session','socket.getaddrinfo','socket.create_connection',
                         'backend.app.knowledge.rental_ontology.build_ontology',
                         'backend.app.api.synthetic_research.ResearchModelProvider.get',
                         'backend.app.api.coordinate_research.CoordinateResearchProvider.get'):
                stack.enter_context(patch(name,side_effect=AssertionError('unauthorized I/O')))
            stack.enter_context(patch.object(Graph,'parse',side_effect=AssertionError('remote RDF')))
            stack.enter_context(patch.object(Graph,'update',side_effect=AssertionError('mutation')))
            response=self.get();self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(self.get(category='metro').status_code,200)

    def test_provenance_and_synthetic_geographic_uncertainty(self):
        data=self.get().json();self.assertEqual(data['ontology_version'],VERSION)
        self.assertEqual(data['input_kind'],'synthetic_only');self.assertEqual(len(data['graph_sha256']),64)
        for flag in ('geographic_coordinates_verified','operational_authorization','real_data_eligible',
                     'coordinate_valuation_enabled','verified_fair_market_rent'):self.assertIs(data[flag],False)
        self.assertIn('real_references_not_loaded',data['limitations'])
        self.assertNotIn('urn:',self.get().text);self.assertNotIn('http',self.get().text)

    def test_hypothesis_tiers_have_no_empirical_thresholds(self):
        data=self.get(category='value_tier').json()
        self.assertEqual(len(data['entities']),4)
        self.assertTrue(all(e['hypothesis_only'] for e in data['entities']))
        self.assertIn('uncalibrated_value_tiers',data['limitations'])

    def test_original_versioned_turtle_unchanged(self):
        before=hashlib.sha256(ARTIFACT_PATH.read_bytes()).hexdigest()
        self.get();self.get(category='district')
        self.assertEqual(before,hashlib.sha256(ARTIFACT_PATH.read_bytes()).hexdigest())
        # Existing ontology regression tests separately verify the generated artifact
        # and real-reference statuses. New HTTP code reads no reference files.

    def test_schema_builder_and_query_facade_compatibility(self):
        graph=build_explorer_graph();queries=OntologyQueries(graph)
        for name in ('districts','apartments','metro','universities','distances','tiers','tier-definitions','coordinates','evidence'):
            report=queries.run(name,**({'district':'arabkir'} if name=='apartments' else {}))
            self.assertFalse(report['graph_modified']);self.assertFalse(report['network_accessed'])
        self.assertEqual(len(list(build_schema_graph().subjects(RDF.type,RW.AdministrativeDistrict))),12)

    def test_projection_is_owned_and_responses_cannot_mutate_it(self):
        snapshot=OntologyExplorer();first=snapshot.explore(ExplorerFilters())
        first['entities'][0]['labels']['en']='MUTATED'
        self.assertNotIn('MUTATED',str(snapshot.explore(ExplorerFilters())))
        before=turtle_bytes(build_explorer_graph());snapshot.explore(ExplorerFilters(relationship='nearestMetro'))
        self.assertEqual(before,turtle_bytes(build_explorer_graph()))

    def test_initialization_cached_once_and_failed_initialization_controlled(self):
        from backend.app.api import ontology_research as module
        provider=OntologyExplorerProvider();original=module.OntologyExplorer
        with patch.object(module,'OntologyExplorer',wraps=original) as constructor:
            with ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(lambda _:provider.get(),range(3)))
            self.assertEqual(constructor.call_count,1);self.assertTrue(all(r is results[0] for r in results))
        self.client.app.state.ontology_explorer_provider=OntologyExplorerProvider()
        with patch.object(module,'OntologyExplorer',side_effect=RuntimeError('PRIVATE_SECRET')) as constructor:
            for _ in range(2):
                response=self.get();self.assertEqual(response.status_code,503);self.assertNotIn('PRIVATE_SECRET',response.text)
            self.assertEqual(constructor.call_count,1)

    def test_research_app_isolation_and_acquisition_still_denied(self):
        paths={r.path for r in self.client.app.routes}
        self.assertIn(URL,paths);self.assertNotIn('/api/predict',paths);self.assertNotIn('/api/location/analyze',paths)
        decision=evaluate_operational_authorization(dict(schema_version='1.0.0',source='wse',
            source_identity='wse-public-properties',planned_run_id='test-run',purpose='public_api_collection',
            operation='manual_snapshot',scope_id='yerevan-active-rentals'),evaluated_at='2026-11-20T12:00:00Z')
        self.assertEqual(decision.decision,'deny')

    def test_api_values_come_from_existing_fixed_sparql_queries(self):
        original=OntologyQueries.run;calls=[]
        def spy(owner,operation,**parameters):
            calls.append(operation);return original(owner,operation,**parameters)
        with patch.object(OntologyQueries,'run',spy):data=self.get().json()
        self.assertTrue({'apartments','metro','universities','tiers','distances'}<=set(calls))
        self.assertEqual(data['returned_count'],21)

    def test_checked_in_frontend_fixture_matches_actual_http_contract(self):
        import json
        path=Path('frontend/tests/fixtures/synthetic-ontology.json')
        self.assertEqual(self.get().json(),json.loads(path.read_text()))
