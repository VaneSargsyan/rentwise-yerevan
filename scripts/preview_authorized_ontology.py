"""Permission-gated, report-only ontology integration. No RDF files or database writes."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.knowledge.authorized_ontology import build_authorized_ontology


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', required=True, type=Path)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--authorization-id', required=True)
    parser.add_argument('--purpose', required=True, choices=('statistical_analysis','ml_training','educational_presentation'))
    parser.add_argument('--evaluated-at', required=True)
    parser.add_argument('--noncommercial', action='store_true')
    parser.add_argument('--exclude-personal-data', action='store_true')
    parser.add_argument('--attribution', action='store_true')
    args = parser.parse_args(argv)
    try:
        _, report = build_authorized_ontology(args.db, ingestion_run_id=args.run_id,
            authorization_id=args.authorization_id, purpose=args.purpose, evaluated_at=args.evaluated_at,
            noncommercial=args.noncommercial, excludes_personal_data=args.exclude_personal_data, attribution=args.attribution)
        print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False))
        return 0 if report['outcome']=='ready' else 2
    except (ValueError, TypeError, KeyError, OSError, OverflowError, sqlite3.DatabaseError):
        print('Ontology integration refused: check explicit request, eligibility and audited reference data. No migration, database write or RDF export attempted.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
