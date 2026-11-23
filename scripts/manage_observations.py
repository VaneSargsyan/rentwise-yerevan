"""Step 3 only: report-only preview by default, explicit capture and verification writes."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.db.observation_repository import manage_observation, observation_status


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', required=True, type=Path)
    sub = parser.add_subparsers(dest='operation', required=True)
    status = sub.add_parser('status')
    status.add_argument('--observation-id', required=True)
    for operation in ('capture', 'verify'):
        command = sub.add_parser(operation)
        command.add_argument('--metadata', required=True, type=Path)
        command.add_argument('--commit', action='store_true')
    args = parser.parse_args(argv)
    try:
        if args.operation == 'status':
            report = observation_status(args.db, args.observation_id)
        else:
            data = json.loads(args.metadata.read_text(encoding='utf-8'))
            report = manage_observation(args.db, args.operation, data, commit=args.commit)
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    except (ValueError, TypeError, KeyError, OSError, sqlite3.DatabaseError):
        print('Observation operation refused: check metadata, provenance, current data, schema and path. No migration attempted.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
