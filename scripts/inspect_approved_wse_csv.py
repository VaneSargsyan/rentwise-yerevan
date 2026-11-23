"""Explicit owner-approved local CSV inspection; never downloads or writes data."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.ingestion.wse_file_approval import _read_exact, inspect_approved_file
from backend.app.ingestion.dataset_readiness import _json_pairs


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        print(json.dumps({'error': 'invalid_arguments'}))
        raise SystemExit(2)


def _document(path):
    candidate = Path(path)
    if not candidate.is_absolute() or candidate.suffix != '.json' or '..' in candidate.parts:
        raise ValueError('explicit_json_metadata_required')
    return json.loads(_read_exact(str(candidate)).decode('utf-8'), object_pairs_hook=_json_pairs)


def main(argv=None):
    parser = SafeParser(description=__doc__)
    parser.add_argument('--input', required=True)
    parser.add_argument('--approval', required=True)
    parser.add_argument('--metadata', required=True)
    parser.add_argument('--evaluated-at', required=True)
    parser.add_argument('--confirm-owner-approval', action='store_true')
    args = parser.parse_args(argv)
    if not args.confirm_owner_approval:
        print(json.dumps({'decision': 'deny', 'reason_codes': ['owner_confirmation_required'], 'file_read': False}))
        return 1
    try:
        approval, metadata = _document(args.approval), _document(args.metadata)
        result = inspect_approved_file(args.input, metadata, approval, evaluated_at=args.evaluated_at)
    except Exception:
        print(json.dumps({'decision': 'deny', 'reason_codes': ['inspection_unavailable'], 'import_executed': False}))
        return 1
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return 0 if result.get('schema_status') in ('matches_proposed_canonical_layout', 'matches_published_russian_layout') else 1


if __name__ == '__main__':
    raise SystemExit(main())
