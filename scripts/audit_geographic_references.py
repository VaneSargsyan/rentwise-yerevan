"""Offline read-only reference integrity/provenance report. No database access."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.datasets.reference_audit import audit_references, REFERENCE_PATH, AUDIT_PATH


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--references', type=Path, default=REFERENCE_PATH)
    parser.add_argument('--audit', type=Path, default=AUDIT_PATH)
    args = parser.parse_args(argv)
    try:
        report = audit_references(args.references, args.audit)
        print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
        return 0 if report['integrity'] == 'passed' else 2
    except (ValueError, TypeError, KeyError, OSError, OverflowError):
        print('Reference audit refused: missing, malformed or unsupported local reference/provenance files. No files modified.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
