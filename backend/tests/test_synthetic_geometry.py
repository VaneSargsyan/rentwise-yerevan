"""Invented polygons only. Never reads the repository reference datasets."""
from copy import deepcopy
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import random
import subprocess
import sys
import unittest
from unittest.mock import patch

from pydantic import ValidationError
from backend.app.datasets.synthetic_geometry import resolve_district,boundary_sha256,assess_geographic_readiness
from backend.app.datasets.synthetic_geometry_contracts import Coordinate,GeographicFeatureManifest,DistrictResolution
from backend.app.datasets.synthetic_geometry_fixtures import fixture,coordinate,boundaries,ring,EVALUATED_AT,SCENARIOS
from scripts.preview_synthetic_geometry import main


class TestSyntheticGeometry(unittest.TestCase):
    def resolve(self,point=None,boundary=None,**kw):
        return resolve_district(coordinate() if point is None else point,boundaries() if boundary is None else boundary,**kw)

    def assess(self,data=None,**changes):
        return assess_geographic_readiness(**(fixture() if data is None else data),**(dict(evaluated_at=EVALUATED_AT)|changes))

    def test_strict_versioned_coordinate_contract(self):
        point=Coordinate.model_validate(coordinate())
        self.assertEqual(point.crs,'EPSG:4326')
        self.assertEqual(point.axis_order,'latitude_longitude')
        self.assertEqual(point.schema_version,'1.0.0')
        for key,value in [('schema_version','2.0.0'),('crs','EPSG:3857'),('axis_order','longitude_latitude'),('input_kind','real')]:
            data=coordinate()
            data[key]=value
            self.assertEqual(self.resolve(data).outcome,'invalid_coordinate')

    def test_interior_resolution_and_typed_evidence(self):
        result=self.resolve()
        self.assertEqual(result.outcome,'resolved')
        self.assertEqual(result.district_id,'synthetic-district-alpha')
        self.assertEqual(result.geometry_dataset_version,'1.0.0')
        self.assertEqual(result.coordinate_verification_status,'synthetic_verified')
        self.assertTrue(result.coordinate_syntactically_valid)
        self.assertEqual(result.evidence.interior_district_ids,['synthetic-district-alpha'])
        self.assertFalse(result.independently_verified_coordinates)
        self.assertFalse(result.coordinate_valuation_enabled)

    def test_outside_no_center_fallback(self):
        result=self.resolve(coordinate(15,25))
        self.assertEqual(result.outcome,'outside_coverage')
        self.assertIsNone(result.district_id)
        self.assertEqual(result.evidence.interior_district_ids,[])

    def test_hole_interior_and_hole_boundary(self):
        self.assertEqual(self.resolve(coordinate(11.5,21.5)).outcome,'outside_coverage')
        edge=self.resolve(coordinate(11,21.5))
        self.assertEqual(edge.outcome,'ambiguous_boundary')
        self.assertIsNone(edge.district_id)
        vertex=self.resolve(coordinate(11,21))
        self.assertEqual(vertex.outcome,'ambiguous_boundary')

    def test_disconnected_components_and_island_in_hole(self):
        self.assertEqual(self.resolve(coordinate(16.5,20.5)).district_id,'synthetic-district-alpha')
        data=boundaries()
        data['districts'][0]['components'].append(dict(exterior=ring(11.2,21.2,11.8,21.8),holes=[]))
        self.assertEqual(self.resolve(coordinate(11.5,21.5),data).outcome,'resolved')

    def test_shared_and_outer_boundaries_never_assigned(self):
        for point in (coordinate(10.5,24),coordinate(10,24),coordinate(10,20),coordinate(10,20.5)):
            result=self.resolve(point)
            self.assertEqual(result.outcome,'ambiguous_boundary')
            self.assertIsNone(result.district_id)
        self.assertEqual(self.resolve(coordinate(10.5,24)).evidence.boundary_district_ids,
                         ['synthetic-district-alpha','synthetic-district-beta'])

    def test_overlaps_are_reported_with_all_candidates(self):
        data=fixture('overlap')
        result=self.resolve(data['coordinate'],data['boundaries'])
        self.assertEqual(result.outcome,'overlapping_districts')
        self.assertIsNone(result.district_id)
        self.assertEqual(result.evidence.interior_district_ids,['synthetic-district-alpha','synthetic-district-gamma'])

    def test_boundary_of_other_district_not_silently_ignored(self):
        data=fixture('overlap')
        result=self.resolve(coordinate(10.25,20.5),data['boundaries'])
        self.assertEqual(result.outcome,'ambiguous_boundary')
        self.assertEqual(result.evidence.interior_district_ids,['synthetic-district-alpha'])

    def test_concave_exterior_not_bounding_box_lookup(self):
        data=boundaries()
        vertices=[(10,20),(10,24),(11,24),(11,21),(14,21),(14,20),(10,20)]
        data['districts']=data['districts'][:1]
        data['districts'][0]['components']=[dict(exterior=dict(vertices=[dict(latitude=y,longitude=x) for y,x in vertices]),holes=[])]
        self.assertEqual(self.resolve(coordinate(10.5,23),data).outcome,'resolved')
        self.assertEqual(self.resolve(coordinate(12,23),data).outcome,'outside_coverage')

    def test_invalid_numeric_coordinates(self):
        for key,value in [('latitude',91),('latitude',-91),('longitude',181),('longitude',-181),
                          ('latitude',True),('longitude','20.5'),('latitude',None),('latitude',float('nan')),
                          ('longitude',float('inf')),('latitude',float('-inf')),('latitude',[10])]:
            point=coordinate()
            point[key]=value
            with self.subTest(key=key,value=value):
                self.assertEqual(self.resolve(point).outcome,'invalid_coordinate')

    def test_axis_swap_and_provenance_binding(self):
        data=fixture('swapped_coordinate')
        result=self.resolve(data['coordinate'])
        self.assertEqual(result.outcome,'invalid_coordinate')
        self.assertEqual(result.reason_codes,['coordinate_provenance_hash_mismatch'])
        # A newly asserted, in-range reversed point cannot be diagnosed from numbers
        # alone. It remains outside, never automatically swapped or assigned.
        self.assertEqual(self.resolve(coordinate(20.5,10.5)).outcome,'outside_coverage')

    def test_missing_provenance_and_verification_evidence(self):
        for field in ('provenance','verification'):
            data=coordinate()
            data.pop(field)
            self.assertEqual(self.resolve(data).outcome,'insufficient_evidence')
        point=coordinate()
        point['verification']['evidence_id']=None
        self.assertEqual(self.resolve(point).outcome,'insufficient_evidence')
        point=coordinate()
        point['provenance']['recorded_at']='2026-11-02T00:00:00Z'
        self.assertIn('verification_precedes_provenance',self.resolve(point).reason_codes)
        boundary=boundaries()
        boundary['provenance']['verification']['evidence_id']='synthetic-wrong-evidence'
        self.assertEqual(self.resolve(boundary=boundary).reason_codes,['boundary_verification_evidence_mismatch'])

    def test_unverified_not_confused_with_syntax_or_real_verification(self):
        result=self.resolve(coordinate(verified=False))
        self.assertTrue(result.coordinate_syntactically_valid)
        self.assertEqual(result.outcome,'insufficient_evidence')
        self.assertEqual(result.coordinate_verification_status,'unverified')
        result=self.resolve(coordinate(verified=False),require_verified=False)
        self.assertEqual(result.outcome,'resolved')
        self.assertFalse(result.independently_verified_coordinates)
        data=coordinate()
        data['verification']['status']='independently_verified'
        self.assertEqual(self.resolve(data).outcome,'invalid_coordinate')

    def test_invalid_closed_zero_area_self_intersecting_rings(self):
        examples=[[(10,20),(10,21),(11,21),(11,20)],
                  [(10,20),(10,21),(10,22),(10,20)],
                  [(10,20),(12,22),(10,22),(12,20),(10,20)],
                  [(10,20),(10,22),(10,21),(12,21),(12,20),(10,20)]]
        for vertices in examples:
            data=boundaries()
            data['districts'][0]['components'][0]['exterior']['vertices']=[dict(latitude=y,longitude=x) for y,x in vertices]
            self.assertEqual(self.resolve(boundary=data).outcome,'unsupported_geometry')

    def test_holes_outside_touching_overlapping_or_nested_rejected(self):
        for holes in ([ring(15,21,16,22)],[ring(10,21,11,22)],
                      [ring(11,21,12,22),ring(11.5,21.5,12.5,22.5)],
                      [ring(11,21,13,23),ring(11.5,21.5,12,22)]):
            data=boundaries()
            data['districts'][0]['components'][0]['holes']=holes
            self.assertEqual(self.resolve(boundary=data).outcome,'unsupported_geometry')

    def test_same_district_component_overlap_or_duplicate_identity_rejected(self):
        data=boundaries()
        data['districts'][0]['components'].append(dict(exterior=ring(10.2,20.2,10.8,20.8),holes=[]))
        self.assertEqual(self.resolve(boundary=data).outcome,'unsupported_geometry')
        data=boundaries()
        data['districts'].append(deepcopy(data['districts'][0]))
        self.assertEqual(self.resolve(boundary=data).outcome,'unsupported_geometry')

    def test_unsupported_geometry_crs_poles_dateline_and_missing_evidence(self):
        data=boundaries()
        data['crs']='EPSG:3857'
        self.assertEqual(self.resolve(boundary=data).outcome,'unsupported_geometry')
        for shape in (ring(86,20,87,21),ring(10,-179,11,179),ring(10,20,40,21)):
            data=boundaries()
            data['districts']=data['districts'][:1]
            data['districts'][0]['components']=[dict(exterior=shape,holes=[])]
            self.assertEqual(self.resolve(boundary=data).outcome,'unsupported_geometry')
        data=boundaries()
        data['provenance']['evidence_id']=None
        self.assertEqual(self.resolve(boundary=data).outcome,'insufficient_evidence')

    def test_exact_boundary_arithmetic_does_not_snap_near_points(self):
        inside=self.resolve(coordinate(10.5,23.999999999999996))
        outside_alpha=self.resolve(coordinate(10.5,24.000000000000004))
        self.assertEqual(inside.district_id,'synthetic-district-alpha')
        self.assertEqual(outside_alpha.district_id,'synthetic-district-beta')
        self.assertEqual(self.resolve(coordinate(10.5,24)).outcome,'ambiguous_boundary')

    def test_feature_definitions_units_and_required_dependencies(self):
        data=fixture()
        features=GeographicFeatureManifest.model_validate(data['feature_manifest'])
        self.assertEqual(len(features.features),4)
        self.assertEqual({f.unit for f in features.features},{'km','identifier'})
        for change in ('method','unit','radius','omitted_dependency'):
            feature=deepcopy(data['feature_manifest'])
            if change=='method':feature['features'][1]['method']='walking'
            elif change=='unit':feature['features'][1]['unit']='meters'
            elif change=='radius':feature['features'][1]['earth_radius_km']=6000
            else:feature['required_dependencies'].pop()
            with self.assertRaises(ValidationError):GeographicFeatureManifest.model_validate(feature)

    def test_positive_readiness_is_synthetic_only(self):
        report=self.assess()
        self.assertEqual(report.state,'eligible')
        self.assertEqual(report.dependency_state,'eligible')
        for key in ('coordinate_valuation_enabled','operational_authorization','real_data_eligible','real_coordinates_verified','distances_calculated'):
            self.assertIs(getattr(report,key),False)

    def test_readiness_blocks_unverified_missing_and_withdrawn_geography(self):
        for scenario,state in [('unverified_coordinate','insufficient_evidence'),('unverified_boundary','unsupported_geography'),
                               ('withdrawn_dependency','withdrawn'),('missing_provenance','insufficient_evidence')]:
            with self.subTest(scenario=scenario):self.assertEqual(self.assess(fixture(scenario)).state,state)
        data=fixture()
        data['feature_manifest']['references']['verification_status']='unverified'
        self.assertEqual(self.assess(data).state,'unsupported_geography')
        data['feature_manifest']['references']['verification_status']='withdrawn'
        self.assertEqual(self.assess(data).state,'withdrawn')

    def test_readiness_permission_and_observation_withdrawal_propagate(self):
        from backend.app.governance.synthetic_readiness import fixture as ready_fixture
        from backend.app.governance.readiness import manifest_sha256
        for scenario in ('withdrawn','revoked_observation'):
            data=fixture()
            previous=deepcopy(data['readiness_manifest'])
            adverse=ready_fixture(scenario)
            data['readiness_manifest']['permission_events']=adverse['permission_events']
            data['readiness_manifest']['observation_events']=adverse['observation_events']
            report=self.assess(data)
            self.assertEqual(report.state,'withdrawn')
            self.assertEqual(report.resolution.outcome,'resolved')
            self.assertFalse(report.coordinate_valuation_enabled)
            data['readiness_manifest'].update(revision=2,previous_sha256=manifest_sha256(previous))
            self.assertEqual(self.assess(data,previous_manifest=previous).state,'withdrawn')

    def test_feature_and_readiness_dependency_bindings_fail_closed(self):
        for name in ('boundary','references'):
            data=fixture()
            data['feature_manifest'][name]['sha256']='b'*64
            self.assertEqual(self.assess(data).state,'stale_dependency')
            data=fixture()
            data['feature_manifest'][name]['coverage_status']='unknown'
            self.assertEqual(self.assess(data).state,'insufficient_evidence')
        data=fixture()
        data['feature_manifest']['coordinate']=coordinate(10.6,20.6)
        self.assertIn('feature_coordinate_provenance_mismatch',self.assess(data).reason_codes)
        data=fixture()
        data['feature_manifest']['boundary']['verification_status']='incompatible'
        self.assertEqual(self.assess(data).state,'unsupported_geography')

    def test_stale_evidence_timestamps_and_boundary_versions(self):
        data=fixture()
        data['coordinate']['provenance']['recorded_at']='2026-11-11T00:00:00Z'
        data['coordinate']['verification']['verified_at']='2026-11-11T00:00:00Z'
        data['feature_manifest']['coordinate']=deepcopy(data['coordinate'])
        self.assertEqual(self.assess(data).state,'stale_dependency')
        data=fixture()
        data['boundaries']['version']='2.0.0'
        self.assertEqual(self.assess(data).state,'stale_dependency')

    def test_determinism_ring_orientation_component_order_and_immutability(self):
        data=fixture()
        before=deepcopy(data)
        report=self.assess(data)
        rng=random.Random(42)
        rng.shuffle(data['boundaries']['districts'])
        for district in data['boundaries']['districts']:
            district['components'].reverse()
            for component in district['components']:
                for r in [component['exterior']]+component['holes']:
                    vertices=r['vertices'][:-1]
                    vertices=vertices[1:]+vertices[:1]
                    vertices.reverse()
                    r['vertices']=vertices+[vertices[0]]
        data['feature_manifest']['features'].reverse()
        data['feature_manifest']['required_dependencies'].reverse()
        self.assertEqual(boundary_sha256(data['boundaries']),boundary_sha256(before['boundaries']))
        self.assertEqual(report,self.assess(data))
        self.assertEqual(before,fixture())
        json.dumps(report.model_dump(),allow_nan=False)

    def test_privacy_schema_revalidation_and_invalid_reports(self):
        data=coordinate()
        data['phone']='private-secret'
        result=self.resolve(data)
        self.assertNotIn('private',json.dumps(result.model_dump()))
        with self.assertRaises(ValidationError):DistrictResolution(outcome='outside_coverage',district_id='synthetic-district-alpha',reason_codes=[])
        point=Coordinate.model_validate(coordinate())
        self.assertEqual(self.resolve(point).outcome,'resolved')
        data=fixture()
        data['feature_manifest']['private']='secret'
        self.assertEqual(self.assess(data).state,'insufficient_evidence')

    def test_no_unauthorized_io_or_heavy_data_dependencies(self):
        with patch('builtins.open',side_effect=AssertionError('file')),patch('sqlite3.connect',side_effect=AssertionError('db')),\
             patch('socket.socket.connect',side_effect=AssertionError('network')),patch.object(Path,'open',side_effect=AssertionError('reference')),\
             patch.object(Path,'read_text',side_effect=AssertionError('reference')),patch.object(Path,'read_bytes',side_effect=AssertionError('model')):
            for scenario in SCENARIOS:self.assess(fixture(scenario))
            stream=io.StringIO()
            with redirect_stdout(stream):self.assertEqual(main(['--scenario','all']),0)
        self.assertIn('coordinate_valuation_enabled=false',stream.getvalue())
        code='from backend.app.datasets.synthetic_geometry_fixtures import fixture; import sys; assert not any(k.startswith(("sklearn","rdflib","backend.app.analytics","backend.app.datasets.geography","backend.app.db")) for k in sys.modules); print("isolated")'
        self.assertEqual(subprocess.check_output([sys.executable,'-B','-c',code]).strip(),b'isolated')

    def test_cli_json_and_cross_process_determinism(self):
        import os
        outputs=[subprocess.check_output([sys.executable,'-B','scripts/preview_synthetic_geometry.py','--json'],
                   env=dict(os.environ,PYTHONHASHSEED=seed)) for seed in ('1','42')]
        self.assertEqual(outputs[0],outputs[1])
        reports=json.loads(outputs[0])
        self.assertEqual(reports['shared_boundary']['resolution']['outcome'],'ambiguous_boundary')
        self.assertFalse(reports['interior']['coordinate_valuation_enabled'])
