"""Source permissions only. Preview by default; never migrates a database."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.db.permission_repository import (
    database_path, evaluate_database, manage_permission, permission_connection,
)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', required=True, type=Path)
    sub = parser.add_subparsers(dest='operation', required=True)
    sub.add_parser('status', help='Read-only schema and permission counts; no migration')
    evaluate = sub.add_parser('evaluate', help='Read-only permission decision')
    evaluate.add_argument('--source', required=True)
    evaluate.add_argument('--purpose', required=True)
    evaluate.add_argument('--observed-at', required=True)
    evaluate.add_argument('--evaluated-at', required=True)
    evaluate.add_argument('--noncommercial', action='store_true')
    evaluate.add_argument('--exclude-personal-data', action='store_true')
    evaluate.add_argument('--attribution', action='store_true')
    for name in ('evidence', 'grant', 'event'):
        command = sub.add_parser(name, help='Preview metadata, or explicitly commit')
        command.add_argument('--metadata', required=True, type=Path,
                             help='Allowlisted metadata JSON only; never correspondence')
        command.add_argument('--commit', action='store_true')
    args = parser.parse_args(argv)
    try:
        if args.operation == 'status':
            path = database_path(args.db)
            with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as c:
                c.execute('PRAGMA query_only=ON')
                available = c.execute("SELECT 1 FROM sqlite_master WHERE name='governance_schema_versions' AND type='table'").fetchone()
            report = {'mode': 'report-only', 'schema_available': bool(available), 'migration_attempted': False}
            if available:
                with permission_connection(args.db) as c:
                    report['counts'] = {name: c.execute(f'SELECT COUNT(*) FROM {name}').fetchone()[0]
                                        for name in ('source_permission_evidence', 'source_permission_grants', 'source_permission_events')}
        elif args.operation == 'evaluate':
            report = evaluate_database(args.db, source=args.source, purpose=args.purpose,
                observed_at=args.observed_at, evaluated_at=args.evaluated_at,
                noncommercial=args.noncommercial, excludes_personal_data=args.exclude_personal_data,
                attribution=args.attribution)
        else:
            try:
                data = json.loads(args.metadata.read_text(encoding='utf-8'))
            except (OSError, UnicodeError, ValueError):
                raise ValueError('Cannot read valid metadata JSON; do not supply correspondence') from None
            report = manage_permission(args.db, args.operation, data, commit=args.commit)
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    except (ValueError, OSError, sqlite3.DatabaseError):
        # Never echo filenames, SQL values, private metadata or response bodies on errors.
        print('Permission operation refused: check metadata, scope, database schema and path. No automatic migration was attempted.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
