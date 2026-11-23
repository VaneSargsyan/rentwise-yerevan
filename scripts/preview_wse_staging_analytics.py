"""Read-only local analytics and pending reviews for one approved WSE stage run."""
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.datasets.wse_staging import analyze_wse_staging
from backend.app.governance.operational_authorization import AcquisitionArgumentParser


def main(argv=None):
    parser = AcquisitionArgumentParser(description=__doc__)
    parser.add_argument('--staging-db', type=Path, required=True)
    parser.add_argument('--governance-db', type=Path, required=True)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--authorization-id', required=True)
    parser.add_argument('--mode', choices=('fixture_only', 'real_data'), required=True)
    parser.add_argument('--evaluated-at', help='Optional fixture clock. Real mode uses the server clock.')
    args = parser.parse_args(argv)
    try:
        report = analyze_wse_staging(args.staging_db, args.governance_db, run_id=args.run_id,
                                     authorization_id=args.authorization_id, evaluated_at=args.evaluated_at,
                                     mode=args.mode)
    except (ValueError, KeyError, TypeError, OSError, sqlite3.Error):
        print(json.dumps({'status': 'denied', 'reason': 'wse_analytics_unavailable_or_ineligible'}))
        return 2
    report['eligible_count'] = len(report.pop('eligible_observations'))
    print(json.dumps(report, ensure_ascii=False, allow_nan=False, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
