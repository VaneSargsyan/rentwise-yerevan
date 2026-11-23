"""Constructed offline import-contract preview; never reads a dataset."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.ingestion.dataset_readiness import constructed_fixture, preview_contract


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kind', choices=('aggregate', 'listing', 'all'), default='all')
    args = parser.parse_args(argv)
    reports = []
    for kind in (('aggregate', 'listing') if args.kind == 'all' else (args.kind,)):
        metadata, rows = constructed_fixture(kind)
        reports.append(preview_contract(metadata, json.dumps(rows)))
    print(json.dumps(reports, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
