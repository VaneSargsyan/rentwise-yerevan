"""Manual source-scoped WSE catalog pilot. No scheduling or public serving."""
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.governance.operational_authorization import AcquisitionArgumentParser
from backend.app.ingestion.wse_catalog import run_live


def main(argv=None):
    parser = AcquisitionArgumentParser(description=__doc__)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--staging-db', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = run_live(args.run_id, args.staging_db)
    except (ValueError, OSError, sqlite3.Error):
        print(json.dumps({'status': 'failed', 'reason': 'pilot_input_or_storage_refused'}))
        return 1
    print(json.dumps(result, sort_keys=True, ensure_ascii=False))
    return 0 if result['status'] == 'stored' and result['imported'] else 2


if __name__ == '__main__':
    sys.exit(main())
