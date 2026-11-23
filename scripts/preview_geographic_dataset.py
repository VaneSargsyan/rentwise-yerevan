"""Authorized geographic dataset preview; no database writes, network or CSV export."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.datasets.geography import geographic_dataset


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', required=True, type=Path)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--authorization-id', required=True)
    parser.add_argument('--purpose', required=True, choices=('statistical_analysis', 'ml_training', 'educational_presentation'))
    parser.add_argument('--evaluated-at', required=True)
    parser.add_argument('--noncommercial', action='store_true')
    parser.add_argument('--exclude-personal-data', action='store_true')
    parser.add_argument('--attribution', action='store_true')
    args = parser.parse_args(argv)
    try:
        _, report = geographic_dataset(args.db, ingestion_run_id=args.run_id, authorization_id=args.authorization_id,
            purpose=args.purpose, evaluated_at=args.evaluated_at, noncommercial=args.noncommercial,
            excludes_personal_data=args.exclude_personal_data, attribution=args.attribution)
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0 if report['outcome'] == 'ready' else 2
    except (ValueError, TypeError, KeyError, OSError, sqlite3.DatabaseError):
        print('Geographic preview refused: check explicit database, authorization, eligibility and reference data. No write or export attempted.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
