"""Academic evidence reports exercise real synthetic code with no source I/O."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from backend.app.research import create_research_app

PREFIX = '/api/research/synthetic/lab'


class LabEvidenceTests(TestCase):
    def test_reports_and_loopback_boundary(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp).resolve() / 'synthetic-workflow-lab.sqlite3'
            app = create_research_app(workflow_db_path=path)
            with TestClient(app, base_url='http://127.0.0.1:8001', client=('127.0.0.1', 50001)) as client:
                report = client.get(PREFIX + '/parsing').json()
                self.assertEqual((report['accepted'], report['quarantined'], report['imported']), (1, 1, 0))
                self.assertEqual(report['examples'][1]['reason'], 'area_unverified')
                self.assertNotIn('https://', str(report))
                self.assertEqual(client.post(PREFIX + '/parsing').status_code, 405)
                self.assertEqual(client.get(PREFIX + '/pipeline?source=real').status_code, 422)
                metrics = client.get(PREFIX + '/pipeline').json()
                self.assertEqual(metrics['training_kind'], 'synthetic_only')
                self.assertGreater(metrics['split']['test_groups'], 0)
                self.assertIn('mae_amd', metrics['test_metrics'][metrics['selected_model']])
                self.assertNotIn('observation_ids', str(metrics))
                schedule = client.get(PREFIX + '/schedule').json()
                self.assertEqual(schedule['journal_status'], 'unavailable')
                self.assertIsNone(schedule['next_run'])
                self.assertIsNone(schedule['last_success'])
                self.assertFalse(path.exists())
            with TestClient(app, base_url='http://127.0.0.1:8001', client=('192.0.2.1', 50001)) as client:
                self.assertEqual(client.get(PREFIX + '/parsing').status_code, 403)
