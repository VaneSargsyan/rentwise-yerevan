"""Read-only descriptive statistics using built-in synthetic fixtures only."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.analytics.rental_statistics import summarize_rentals
from backend.app.analytics.synthetic_rentals import fixture,RUN_ID,AUTHORIZATION_ID,EVALUATED_AT


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture',choices=('basic','empty','single','all-districts'),default='basic')
    parser.add_argument('--minimum-index-records',type=int,default=3)
    args=parser.parse_args(argv)
    try:
        report=summarize_rentals(fixture(args.fixture),ingestion_run_id=RUN_ID,authorization_id=AUTHORIZATION_ID,
            evaluated_at=EVALUATED_AT,minimum_index_records=args.minimum_index_records)
        print(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False))
        return 0
    except (ValueError,TypeError):
        print('Statistics preview refused: check synthetic fixture and reporting parameters. No database, file or network input is supported.',file=sys.stderr)
        return 1


if __name__=='__main__':
    sys.exit(main())
