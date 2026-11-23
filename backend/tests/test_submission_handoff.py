"""Packaging boundaries; no real rental data or dependency tree is read."""
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from scripts import build_submission_handoff as handoff


class HandoffTests(unittest.TestCase):
    def test_allowlist_preserves_research_source_and_excludes_runtime(self):
        names = handoff.selected_files()
        self.assertIn('frontend/src/research/research.css', names)
        self.assertIn('frontend/legacyProxy.js', names)
        self.assertIn('backend/tests/fixtures/wse/synthetic_properties.json', names)
        self.assertTrue(set(handoff.REFERENCES).issubset(names))
        for name in names:
            self.assertFalse(set(Path(name).parts) & {'incoming', 'node_modules', 'venv', '.venv', '__pycache__', 'dist', 'evidence'})
            self.assertNotIn(Path(name).suffix, {'.csv', '.db', '.sqlite3', '.pkl', '.log'})

    def test_archive_roundtrip_members_and_hash_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'source'; source.mkdir()
            (source / 'safe.py').write_text('value = 1\n')
            with patch.object(handoff, 'ROOT', source), patch.object(handoff, 'selected_files', return_value=['safe.py']):
                report = handoff.build(Path(directory) / 'output')
            with tarfile.open(report['archive']) as tar:
                self.assertEqual(tar.getnames(), ['rentwise-yerevan/HANDOFF_FILES.json', 'rentwise-yerevan/safe.py'])
                self.assertEqual(tar.extractfile('rentwise-yerevan/safe.py').read(), b'value = 1\n')
                manifest = json.load(tar.extractfile('rentwise-yerevan/HANDOFF_FILES.json'))
                self.assertEqual(set(manifest['files']), {'safe.py'})

    def test_private_key_pattern_refuses_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'source'; source.mkdir()
            (source / 'unsafe.py').write_text('-----BEGIN ' + 'PRIVATE KEY-----')
            with patch.object(handoff, 'ROOT', source), patch.object(handoff, 'selected_files', return_value=['unsafe.py']):
                with self.assertRaisesRegex(ValueError, 'credential_pattern_in_source'):
                    handoff.build(Path(directory) / 'output')
