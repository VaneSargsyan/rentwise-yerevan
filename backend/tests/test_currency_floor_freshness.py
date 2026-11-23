"""Final currency/floor/freshness regressions: synthetic temporary fixtures only."""
from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from rdflib.namespace import XSD

from backend.app.db.database import initialize_database
from backend.app.db.migrations import migrate
from backend.app.db.approval_migrations import migrate_governance
from backend.app.db.ingestion_repository import commit_ingestion
from backend.app.db.permission_repository import manage_permission
from backend.app.db.observation_repository import manage_observation
from backend.app.db.feature_authorization_repository import authorize_features
from backend.app.ingestion.exchange_rates import ExchangeRate, CBA_URL, decimal_number
from backend.app.ingestion.wse_pipeline import process_properties
from backend.app.datasets.extraction import extract_dataset
from backend.app.datasets.geography import geographic_dataset
from backend.app.knowledge.authorized_ontology import build_authorized_ontology, observation_uri, BR
from backend.app.knowledge.authorized_queries import query_authorized_ontology, QUERIES
from backend.app.knowledge.rental_ontology import RW, ARTIFACT_PATH
from backend.tests.test_observation_verification import ROW, TIME
from backend.tests.test_source_permissions import EVIDENCE, GRANT

COMPLETED = '2026-11-02T12:00:00+00:00'
LATER = '2026-11-02T12:01:00+00:00'
EXPIRY = '2026-11-03T00:00:00+00:00'
RATE = ExchangeRate(Decimal('40012.3456789012345'), Decimal('100'), date(2026,11,1))
EXPECTED = Decimal('200061.73')


class TestCurrencyFloorFreshness(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name)/'synthetic.sqlite'
        initialize_database(self.path)
        with sqlite3.connect(self.path) as c:
            migrate(c, TIME)
        migrate_governance(self.path)
        self.usd = dict(ROW, currency='USD', price=500, floor=0)
        self.amd = dict(ROW, id=2, district='Кентрон', latitude=40.18, price=200000, currency='AMD', floor=0)
        self.result = process_properties([self.usd,self.amd], rate=RATE, observed_at=TIME)
        with patch('backend.app.db.ingestion_repository.datetime') as clock:
            clock.now.return_value = datetime.fromisoformat(COMPLETED)
            clock.fromisoformat.side_effect = datetime.fromisoformat
            self.run = commit_ingestion(self.result,self.path)
        for source_id in (1,2):
            manage_observation(self.path,'capture',dict(id='o'+str(source_id),listing_id='wse:'+str(source_id),
                ingestion_run_id=self.run,run_items=self.result.items),commit=True)
            manage_observation(self.path,'verify',dict(id='v'+str(source_id),observation_id='o'+str(source_id),
                decided_at=COMPLETED,decided_by='synthetic-reviewer'),commit=True)
        manage_permission(self.path,'evidence',dict(EVIDENCE),commit=True)
        manage_permission(self.path,'grant',dict(GRANT,expires_at=EXPIRY),commit=True)
        self.authorization = dict(id='build1',ingestion_run_id=self.run,purpose='statistical_analysis',
            evaluated_at=COMPLETED,noncommercial=True,excludes_personal_data=True)
        authorize_features(self.path,self.authorization,commit=True)
        self.request = {k:v for k,v in self.authorization.items() if k!='id'}
        self.request['authorization_id'] = 'build1'

    def sql(self, statement, parameters=()):
        c=sqlite3.connect(self.path)
        try:
            with c:
                return c.execute(statement,parameters).fetchall()
        finally:
            c.close()

    def dump(self):
        c=sqlite3.connect(self.path)
        try:
            return tuple(c.iterdump())
        finally:
            c.close()

    def query(self, operation='apartments', filters=None, **changes):
        if filters is None and operation=='apartments':
            filters={'district':'arabkir'}
        return query_authorized_ontology(self.path,operation=operation,filters=filters,**dict(self.request,**changes))

    def test_usd_ingestion_and_immutable_observation_retain_currency_and_floor_zero(self):
        self.assertEqual(self.result.summary['accepted'],2)
        row=self.result.items[0]
        self.assertEqual(row['provenance']['original_currency'],'USD')
        self.assertEqual(Decimal(row['provenance']['original_price']),Decimal('500'))
        self.assertEqual(Decimal(row['provenance']['fx_rate']),RATE.rate)
        self.assertEqual(Decimal(row['provenance']['fx_unit']),RATE.unit)
        self.assertEqual(row['provenance']['fx_date'],'2026-11-01')
        snapshot=json.loads(self.sql("SELECT snapshot_json FROM listing_observations WHERE id='o1'")[0][0])
        self.assertEqual(Decimal(snapshot['monthly_rent_amd']),EXPECTED)
        self.assertEqual(snapshot['original_currency'],'USD')
        self.assertEqual(snapshot['floor'],'0')
        self.assertEqual(self.sql("SELECT floor,monthly_rent_amd FROM listings WHERE id='wse:1'"),[(0,float(EXPECTED))])

    def test_pandas_cleaning_and_geography_retain_exact_currency_evidence(self):
        cleaned,_=extract_dataset(self.path,**self.request)
        enriched,_=geographic_dataset(self.path,**self.request)
        for frame in (cleaned,enriched):
            row=frame.loc[frame['source_id']=='1'].iloc[0]
            self.assertEqual(row['original_currency'],'USD')
            self.assertEqual(row['original_price'],'500')
            self.assertEqual(row['fx_rate'],'40012.3456789012345')
            self.assertEqual(row['fx_unit'],'100')
            self.assertEqual(row['fx_date'],'2026-11-01')
            self.assertEqual(row['fx_source'],CBA_URL)
            self.assertEqual(Decimal(str(row['monthly_rent_amd'])),EXPECTED)
            self.assertEqual(row['floor'],0)
            self.assertEqual(str(frame['floor'].dtype),'Int64')

    def test_rdf_currency_provenance_typed_values_and_floor_zero(self):
        graph,_=build_authorized_ontology(self.path,**self.request)
        observation=observation_uri('o1')
        expected={BR.originalCurrency:'USD',BR.originalPrice:'500',BR.fxRate:'40012.3456789012345',
            BR.fxUnit:'100',BR.fxDate:'2026-11-01',BR.fxSource:CBA_URL,RW.monthlyRentAMD:str(EXPECTED)}
        for predicate,value in expected.items():
            self.assertEqual(str(graph.value(observation,predicate)),value)
        self.assertEqual(graph.value(observation,BR.fxRate).datatype,XSD.decimal)
        self.assertEqual(graph.value(observation,BR.fxDate).datatype,XSD.date)
        apartment=graph.value(observation,RW.describesApartment)
        self.assertEqual(str(graph.value(apartment,RW.floor)),'0')
        self.assertEqual(graph.value(apartment,RW.floor).datatype,XSD.nonNegativeInteger)

    def test_authorized_sparql_exposes_currency_evidence_without_losing_precision(self):
        result=self.query()
        self.assertEqual(result['row_count'],1)
        row=result['rows'][0]
        for key,value in dict(originalCurrency='USD',originalPrice='500',fxRate='40012.3456789012345',
            fxUnit='100',fxDate='2026-11-01',fxSource=CBA_URL,monthlyRentAMD=str(EXPECTED),floor='0').items():
            self.assertEqual(row[key]['value'],value)
        self.assertEqual(row['fxRate']['datatype'],str(XSD.decimal))
        self.assertEqual(row['fxDate']['datatype'],str(XSD.date))

    def test_amd_fields_remain_amd_and_optional_fx_is_null(self):
        row=self.query(filters={'district':'kentron'})['rows'][0]
        self.assertEqual(row['originalCurrency']['value'],'AMD')
        self.assertEqual(Decimal(row['originalPrice']['value']),Decimal('200000'))
        self.assertEqual(Decimal(row['monthlyRentAMD']['value']),Decimal('200000'))
        self.assertEqual(row['floor']['value'],'0')
        for key in ('fxRate','fxUnit','fxDate','fxSource'):
            self.assertIsNone(row[key])

    def test_validation_recomputes_original_amount_not_converted_amd(self):
        seen=[]
        original=ExchangeRate.convert
        def inspect(rate,amount):
            seen.append(decimal_number(amount))
            return original(rate,amount)
        before=self.dump()
        with patch.object(ExchangeRate,'convert',new=inspect):
            for _ in range(2):
                cleaned,_=extract_dataset(self.path,**self.request)
                self.assertEqual(Decimal(str(cleaned.loc[0,'monthly_rent_amd'])),EXPECTED)
                self.assertEqual(self.query()['rows'][0]['monthlyRentAMD']['value'],str(EXPECTED))
        self.assertTrue(seen)
        self.assertEqual(set(seen),{Decimal('500')})
        self.assertEqual(before,self.dump())

    def test_double_converted_or_changed_amd_is_not_accepted(self):
        doubled=RATE.convert(EXPECTED)
        self.sql("UPDATE listings SET monthly_rent_amd=? WHERE id='wse:1'",(float(doubled),))
        report=self.query()
        self.assertEqual(report['rows'],[])
        self.assertIn('selected_run_incompatible',report['reason_codes'])

    def test_missing_usd_provenance_does_not_fall_back(self):
        self.sql("UPDATE listing_provenance SET fx_rate=NULL WHERE listing_id='wse:1'")
        report=self.query()
        self.assertEqual(report['rows'],[])
        self.assertEqual(report['eligibility'],'denied')

    def test_missing_floor_never_becomes_floor_zero(self):
        for missing in (None,True,'not numeric'):
            result=process_properties([dict(self.usd,floor=missing)],rate=RATE,observed_at=TIME)
            self.assertEqual(result.items[0]['outcome'],'rejected')
            self.assertNotIn('floor',result.items[0]['listing'])
        self.sql("UPDATE listings SET floor=NULL WHERE id='wse:1'")
        self.assertEqual(self.query()['rows'],[])

    def test_permission_withdrawal_is_seen_on_each_query(self):
        self.assertEqual(self.query()['row_count'],1)
        manage_permission(self.path,'event',dict(id='withdraw1',grant_id='g1',event_type='withdrawn',
            effective_at=LATER,recorded_at=LATER,actor='synthetic-reviewer'),commit=True)
        self.assertEqual(self.query()['row_count'],1)
        before=self.dump()
        report=self.query(evaluated_at=LATER)
        self.assertEqual(report['rows'],[])
        self.assertIn('permission_withdrawn',report['reason_codes'])
        self.assertTrue(report['authorization_rechecked'])
        self.assertFalse(report['graph_cached'])
        self.assertEqual(before,self.dump())

    def test_permission_expiry_exclusive_boundary(self):
        self.assertEqual(self.query(evaluated_at='2026-11-02T23:59:59.999999Z')['row_count'],1)
        report=self.query(evaluated_at=EXPIRY)
        self.assertEqual(report['rows'],[])
        self.assertIn('permission_expired',report['reason_codes'])
        self.assertEqual(self.query(evaluated_at='2026-11-03T00:00:01Z')['rows'],[])

    def test_replacement_requires_new_authorization_and_never_follows_silently(self):
        manage_permission(self.path,'grant',dict(GRANT,id='g2',effective_at=LATER,decided_at=LATER),commit=True)
        manage_permission(self.path,'event',dict(id='replace1',grant_id='g1',event_type='superseded',
            replacement_grant_id='g2',effective_at=LATER,recorded_at=LATER,actor='synthetic-reviewer'),commit=True)
        self.assertEqual(self.query()['row_count'],1)
        self.assertEqual(self.query(evaluated_at=LATER)['rows'],[])
        authorize_features(self.path,dict(self.authorization,id='build2',evaluated_at=LATER),commit=True)
        self.assertEqual(self.query(authorization_id='build2',evaluated_at=LATER)['row_count'],1)

    def test_renewed_technical_verification_requires_new_membership(self):
        manage_observation(self.path,'verify',dict(id='v3',observation_id='o1',supersedes_id='v1',
            decided_at=LATER,decided_by='synthetic-reviewer'),commit=True)
        self.assertEqual(self.query(evaluated_at=LATER)['rows'],[])
        authorize_features(self.path,dict(self.authorization,id='build2',evaluated_at=LATER),commit=True)
        row=self.query(authorization_id='build2',evaluated_at=LATER)['rows'][0]
        self.assertEqual(row['verificationId']['value'],'v3')
        self.assertEqual(row['floor']['value'],'0')
        self.assertEqual(row['monthlyRentAMD']['value'],str(EXPECTED))

    def test_repeat_queries_deterministic_private_and_read_only(self):
        artifact=ARTIFACT_PATH.read_bytes()
        before=hashlib.sha256(self.path.read_bytes()).hexdigest()
        first=self.query()
        self.assertEqual(first,self.query())
        self.assertEqual(before,hashlib.sha256(self.path.read_bytes()).hexdigest())
        self.assertEqual(artifact,ARTIFACT_PATH.read_bytes())
        self.assertNotIn('private-evidence:',json.dumps(first))
        self.assertEqual(first['reference_coordinate_status_counts'],{'unverified':34})

    def test_missing_future_or_stale_cba_evidence_never_guessed(self):
        result=process_properties([self.usd],observed_at=TIME)
        self.assertEqual(result.items[0]['outcome'],'quarantined')
        self.assertNotIn('monthly_rent_amd',result.items[0]['listing'])
        for day in (date(2026,11,2),date(2026,10,20)):
            rate=ExchangeRate(RATE.rate,RATE.unit,day)
            with self.assertRaises(ValueError):
                process_properties([self.usd],rate=rate,observed_at=TIME)

    def test_all_operations_deny_after_expiry_without_cached_metadata(self):
        self.assertEqual(self.query(evaluated_at='2026-11-02T23:59:59.999999+00:00')['row_count'],1)
        for operation in QUERIES:
            filters={'district':'arabkir'} if operation=='apartments' else None
            report=self.query(operation,filters,evaluated_at=EXPIRY)
            self.assertEqual(report['rows'],[])
            self.assertEqual(report['eligibility'],'denied')
            self.assertIn('permission_expired',report['reason_codes'])


if __name__=='__main__':
    unittest.main()
