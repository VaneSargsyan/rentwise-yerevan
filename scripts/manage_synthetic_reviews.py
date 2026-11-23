"""Explicit offline initialization/seeding of an isolated synthetic review journal."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.db import synthetic_reviews as store


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db',type=Path,required=True)
    parser.add_argument('operation',choices=('init','seed','status'))
    args=parser.parse_args(argv)
    try:
        result=(store.initialize(args.db) if args.operation=='init' else
                store.seed(args.db) if args.operation=='seed' else
                dict(input_kind='synthetic_only',total=store.listing(args.db,limit=1)['total']))
        print(json.dumps(result,sort_keys=True));return 0
    except Exception:
        print('Synthetic review store unavailable or request refused. No external data was accessed.',file=sys.stderr)
        return 1


if __name__=='__main__':sys.exit(main())
