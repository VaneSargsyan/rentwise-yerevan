"""Offline WSE proposed-layout fixture preview; real-file reads remain denied."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.ingestion.wse_aggregate_csv import LICENSE_URL, SOURCE_URL, preview_file


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        print(json.dumps({'error': 'invalid_arguments'}))
        raise SystemExit(2)


def main(argv=None):
    parser = SafeParser(description=__doc__)
    parser.add_argument('--input', required=True)
    parser.add_argument('--approve-fixture-read', action='store_true')
    parser.add_argument('--publication-date', required=True)
    parser.add_argument('--publication-date-evidence', required=True)
    parser.add_argument('--evaluated-on', required=True)
    parser.add_argument('--dataset-version', required=True)
    parser.add_argument('--expected-sha256', required=True)
    args = parser.parse_args(argv)
    metadata = dict(source='wse_published_rental_aggregate', source_url=SOURCE_URL,
                    input_kind='constructed_fixture', dataset_version=args.dataset_version,
                    publication_date=args.publication_date, publication_date_evidence=args.publication_date_evidence,
                    observation_date='2026-11-01', evaluated_on=args.evaluated_on,
                    license_id='CC-BY-4.0', license_url=LICENSE_URL, license_scope='published_aggregate_only',
                    license_evidence_url=SOURCE_URL, attribution='WSE.AM Yerevan Rent and Sale Index, November 2026',
                    changes='Canonical district mapping; separate published currencies; no conversion',
                    expected_file_sha256=args.expected_sha256)
    try:
        result = preview_file(args.input, metadata, approve_fixture_read=args.approve_fixture_read)
    except Exception:
        print(json.dumps({'error': 'local_preview_unavailable', 'import_executed': False}))
        return 1
    print(json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
