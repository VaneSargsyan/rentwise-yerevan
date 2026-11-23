"""Synthetic test data only; no live API access or production database writes."""
import hashlib
import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock, patch

import requests

from backend.app.db.database import DB_PATH, initialize_database
from backend.app.db.ingestion_repository import commit_ingestion
from backend.app.db.listing_repository import upsert_listing
from backend.app.ingestion.districts import DISTRICTS, normalize_district
from backend.app.ingestion.exchange_rates import ExchangeRate, fetch_rate, parse_cba_xml, cba_request_body
from backend.app.ingestion.validation import normalize_record
from backend.app.ingestion.wse_client import SourceError, fetch_properties, make_session, read_fixture, validate_payload, parse_property_response, retry_configuration
from backend.app.ingestion.wse_pipeline import process_properties
from scripts.ingest_wse import main

FIXTURE = Path(__file__).parent / "fixtures/wse/synthetic_properties.json"
OBSERVED = "2026-11-01T12:00:00+00:00"  # Synthetic scenario, not a source capture claim.
BASE = read_fixture(FIXTURE)[0]


def xml(rate="400", amount="1", day="2026-11-01", iso="USD"):
    # Deliberately mocked rate: never used as real-world exchange-rate evidence.
    return (f'<Result><CurrentDate>{day}T00:00:00</CurrentDate><Rates><ExchangeRate>'
            f'<ISO>{iso}</ISO><Rate>{rate}</Rate><Amount>{amount}</Amount>'
            '</ExchangeRate></Rates></Result>').encode()


class TestWseClient(unittest.TestCase):
    def test_valid_request_and_timeout(self):
        # Network entry is now intentionally deny-only; offline decoder retained.
        self.assertEqual(parse_property_response('application/json; charset=utf-8', json.dumps([BASE])), [BASE])
        self.assertEqual(retry_configuration()['timeout'], (10, 45))
        session = Mock()
        with self.assertRaisesRegex(SourceError, 'Acquisition denied'):
            fetch_properties(session)
        session.get.assert_not_called()

    def test_network_http_json_and_content_errors(self):
        for failure in (requests.Timeout(), requests.ConnectionError(), requests.HTTPError()):
            session = Mock()
            session.get.side_effect = failure
            with self.assertRaisesRegex(SourceError, 'Acquisition denied'):
                fetch_properties(session)
            session.get.assert_not_called()
        with self.assertRaisesRegex(SourceError, 'invalid JSON'):
            parse_property_response('application/json', 'private response')
        with self.assertRaises(SourceError):
            parse_property_response('text/html', 'private response')

    def test_bad_envelopes_and_fixture(self):
        for payload in ({"data": []}, None, [1], "bad"):
            with self.assertRaises(SourceError):
                validate_payload(payload)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            path.write_text("not json")
            with self.assertRaises(SourceError):
                read_fixture(path)

    def test_retry_policy(self):
        retry = retry_configuration()
        self.assertEqual(retry['total'], 2)
        self.assertIn(429, retry['status_forcelist'])
        self.assertTrue(retry['respect_retry_after_header'])
        with patch('requests.Session') as constructor:
            with self.assertRaisesRegex(SourceError, 'Acquisition denied'):
                make_session()
            constructor.assert_not_called()


class TestWseNormalization(unittest.TestCase):
    def test_exact_filtering(self):
        rows = [BASE]
        for key, value in (("transaction_type", "daily_rent"), ("transaction_type", "sale"),
                           ("city", "Гюмри"), ("property_type", "house"), ("status", "inactive")):
            rows.append(dict(BASE, **{key: value}))
        result = process_properties(rows)
        self.assertEqual(result.summary["accepted"], 1)
        self.assertEqual(result.summary["excluded"], 5)

    def test_all_districts(self):
        self.assertEqual(len(DISTRICTS), 12)
        for source, canonical in DISTRICTS.items():
            self.assertEqual(normalize_district(" " + source + " "), canonical)
            self.assertEqual(normalize_district(canonical), canonical)
        self.assertIsNone(normalize_district("unknown"))

    def test_numeric_and_missing_values(self):
        for key in ("price", "area", "rooms", "floor", "total_floors", "latitude", "longitude"):
            for value in (None, "", True, "NaN", "Infinity", "bad", "1e-9999", "1e9999"):
                with self.subTest(key=key, value=value):
                    result = process_properties([dict(BASE, **{key: value})])
                    self.assertEqual(result.summary["rejected"], 1)
        for key in ("price", "area", "rooms", "total_floors"):
            self.assertEqual(process_properties([dict(BASE, **{key: 0})]).summary["rejected"], 1)
        self.assertEqual(process_properties([dict(BASE, rooms=2.5)]).summary["rejected"], 1)
        self.assertEqual(process_properties([dict(BASE, latitude=91)]).summary["rejected"], 1)

    def test_suspicion_rules(self):
        for update in ({"area": 3}, {"area": 420}, {"floor": 10}, {"floor": -1},
                       {"latitude": 40.9}, {"district": "unknown"}, {"price": 24000000},
                       {"currency": "EUR"}):
            self.assertEqual(process_properties([dict(BASE, **update)]).summary["quarantined"], 1)
        self.assertEqual(process_properties([dict(BASE, floor=0)]).summary["accepted"], 1)

    def test_currency_conversion_and_missing_rate(self):
        row = dict(BASE, price=800, currency="USD", price_usd=1)
        self.assertEqual(process_properties([row]).summary["quarantined"], 1)
        rate = ExchangeRate(Decimal("400"), Decimal("1"), date(2026, 11, 1))
        result = process_properties([row], rate, OBSERVED)
        self.assertEqual(result.items[0]["listing"]["monthly_rent_amd"], 320000)
        self.assertEqual(result.items[0]["provenance"]["fx_date"], "2026-11-01")
        with self.assertRaises(ValueError):
            process_properties([row], rate)

    def test_duplicates_are_reviewed(self):
        result = process_properties([BASE, dict(BASE), dict(BASE, id=2)])
        self.assertEqual(result.summary["quarantined"], 3)
        self.assertEqual(result.summary["duplicate_ids"], 1)
        self.assertEqual(result.summary["possible_duplicate_records"], 3)

    def test_privacy_and_determinism(self):
        row = dict(BASE, contact_name="SECRET", agent={"phone": "SECRET"},
                   description="SECRET", title="SECRET", address="SECRET", contact_phone="SECRET")
        result = process_properties([row])
        self.assertNotIn("SECRET", json.dumps(result.items))
        self.assertEqual(result.fingerprint, process_properties([BASE]).fingerprint)
        self.assertIsNone(result.items[0]["listing"]["source_url"])
        self.assertNotIn("collected_at", result.items[0]["listing"])


class TestCbaRates(unittest.TestCase):
    def test_units_and_dates(self):
        rate = parse_cba_xml(xml(rate="40000", amount="100"), date(2026, 11, 2))
        self.assertEqual(rate.convert(800), Decimal("320000.00"))
        for content in (b"bad", xml(rate="-1"), xml(amount="0"), xml(iso="EUR"),
                        xml(day="2026-11-03"), xml(day="2026-10-01"), xml(rate="NaN")):
            with self.assertRaises(SourceError):
                parse_cba_xml(content, date(2026, 11, 2))

    def test_mocked_cba_request(self):
        self.assertEqual(parse_cba_xml(xml(), date(2026, 11, 1)).rate, Decimal('400'))
        self.assertIn(b'<ISO>USD</ISO>', cba_request_body(date(2026, 11, 1)))
        session = Mock()
        session.post.side_effect = requests.Timeout()
        with self.assertRaisesRegex(SourceError, 'Acquisition denied'):
            fetch_rate(date(2026, 11, 1), session)
        session.post.assert_not_called()


class TestWseDatabase(unittest.TestCase):
    def test_staging_upsert_review_and_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "staging.db"
            initialize_database(path)
            result = process_properties(read_fixture(FIXTURE), observed_at=OBSERVED)
            commit_ingestion(result, path)
            with sqlite3.connect(path) as connection:
                connection.execute("UPDATE listings SET verification_status='verified', usage_permission='granted'")
                first = connection.execute("SELECT first_seen FROM listings").fetchone()[0]
            commit_ingestion(result, path)
            with sqlite3.connect(path) as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM listings").fetchone()[0], 1)
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM listing_review_items").fetchone()[0], 18)
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM listing_provenance").fetchone()[0], 2)
                self.assertEqual(connection.execute("SELECT first_seen,verification_status,usage_permission FROM listings").fetchone(), (first, "verified", "granted"))
                self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_atomic_rollback_including_migration(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "staging.db"
            initialize_database(path)
            result = process_properties([BASE], observed_at=OBSERVED)
            with patch("backend.app.db.ingestion_repository.upsert_listing", side_effect=RuntimeError("failure")):
                with self.assertRaises(RuntimeError):
                    commit_ingestion(result, path)
            with sqlite3.connect(path) as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM listings").fetchone()[0], 0)
                self.assertIsNone(connection.execute("SELECT name FROM sqlite_master WHERE name='ingestion_runs'").fetchone())

    def test_older_replay_is_blocked(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "staging.db"
            initialize_database(path)
            commit_ingestion(process_properties([BASE], observed_at=OBSERVED), path)
            with self.assertRaisesRegex(ValueError, "Older observations"):
                commit_ingestion(process_properties([BASE], observed_at="2026-10-31T12:00:00+00:00"), path)
            with sqlite3.connect(path) as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM ingestion_runs").fetchone()[0], 1)

    def test_privacy_in_persisted_review_and_listing(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "staging.db"
            initialize_database(path)
            rows = [dict(BASE, contact_phone="SECRET", description="SECRET"),
                    dict(BASE, id=99, area=3, agent={"contact": "SECRET"})]
            commit_ingestion(process_properties(rows, observed_at=OBSERVED), path)
            with sqlite3.connect(path) as connection:
                self.assertNotIn("SECRET", "\n".join(connection.iterdump()))

    def test_existing_repository_call(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "staging.db"
            initialize_database(path)
            listing = normalize_record(BASE)[0]
            self.assertEqual(upsert_listing(listing, path), "wse:1")
            self.assertEqual(upsert_listing(listing, path), "wse:1")

    def test_production_blocked_and_timestamp_required(self):
        result = process_properties([BASE])
        with self.assertRaisesRegex(ValueError, "production"):
            commit_ingestion(result, DB_PATH)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "staging.db"
            initialize_database(path)
            with self.assertRaisesRegex(ValueError, "timestamp"):
                commit_ingestion(result, path)

    def test_dry_run_never_opens_database_or_network(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.db"
            with patch("sqlite3.connect", side_effect=AssertionError("DB opened")), \
                 patch("requests.Session.request", side_effect=AssertionError("network")), redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(["--fixture", str(FIXTURE), "--db", str(missing)]), 0)
            self.assertFalse(missing.exists())
            report = json.loads(out.getvalue())
            self.assertEqual(report["summary"]["accepted"], 1)
            self.assertEqual(report["summary"]["rejected"], 1)
            self.assertEqual(report["summary"]["quarantined"], 8)

    def test_actual_production_bytes_unchanged_by_dry_run(self):
        before = hashlib.sha256(DB_PATH.read_bytes()).hexdigest() if DB_PATH.exists() else None
        with redirect_stdout(io.StringIO()):
            main(["--fixture", str(FIXTURE)])
        after = hashlib.sha256(DB_PATH.read_bytes()).hexdigest() if DB_PATH.exists() else None
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
