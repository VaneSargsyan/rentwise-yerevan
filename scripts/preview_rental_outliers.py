"""Report-only MAD comparisons using built-in synthetic fixtures; no external data."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.analytics.rental_outliers import detect_outliers
from backend.app.analytics.synthetic_outliers import fixture
from backend.app.analytics.synthetic_rentals import RUN_ID,AUTHORIZATION_ID,EVALUATED_AT


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture',choices=('demonstration','empty'),default='demonstration')
    parser.add_argument('--minimum-peers',type=int,default=5)
    parser.add_argument('--score-threshold',type=float,default=3.5)
    args=parser.parse_args(argv)
    try:
        report=detect_outliers(fixture(args.fixture),ingestion_run_id=RUN_ID,
            authorization_id=AUTHORIZATION_ID,evaluated_at=EVALUATED_AT,
            minimum_peers=args.minimum_peers,score_threshold=args.score_threshold)
        print(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False))
        return 0
    except (ValueError,TypeError):
        print('Outlier preview refused: invalid synthetic reporting parameters.',file=sys.stderr)
        return 1


if __name__=='__main__':
    sys.exit(main())
