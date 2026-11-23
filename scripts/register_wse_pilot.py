"""Inspect the sealed WSE receipt or register a privately evidenced AMD cohort."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.datasets.wse_pilot_registration import _read_evidence, register_pilot


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage-db', required=True, type=Path)
    parser.add_argument('--governance-db', type=Path)
    parser.add_argument('--denomination-metadata', type=Path)
    parser.add_argument('--denomination-evidence', type=Path)
    parser.add_argument('--operator')
    parser.add_argument('--commit', action='store_true')
    args = parser.parse_args(argv)
    if ((args.denomination_metadata is not None and not (args.denomination_evidence and args.operator))
            or (args.commit and not (args.governance_db and args.denomination_metadata))):
        parser.error('Registration requires denomination metadata, its evidence, an operator and a new governance path')
    try:
        metadata = json.loads(_read_evidence(args.denomination_metadata)) if args.denomination_metadata else None
        report = register_pilot(args.stage_db, args.governance_db, metadata=metadata,
                                evidence=args.denomination_evidence, operator=args.operator, commit=args.commit)
    except (ValueError, TypeError, KeyError, OSError, sqlite3.Error):
        print('Registration refused. Check pilot authority, receipt, denomination evidence and private paths.', file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
