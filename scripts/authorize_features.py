"""Step 4 eligibility preview; --commit explicitly appends an authorization. Never exports."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.db.feature_authorization_repository import authorize_features


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', required=True, type=Path)
    parser.add_argument('--metadata', required=True, type=Path)
    parser.add_argument('--commit', action='store_true')
    args = parser.parse_args(argv)
    try:
        report = authorize_features(args.db, json.loads(args.metadata.read_text(encoding='utf-8')), commit=args.commit)
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    except (ValueError, TypeError, KeyError, OSError, sqlite3.DatabaseError):
        print('Feature authorization refused: check request, permission, provenance, verification, schema and protected paths. No migration or export attempted.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
