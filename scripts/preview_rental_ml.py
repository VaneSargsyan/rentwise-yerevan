"""Synthetic-only in-memory rental ML preview; no saved artifacts or external input."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.analytics.rental_ml import train_research,predict_rent
from backend.app.ingestion.districts import DISTRICTS


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed',type=int,default=42)
    parser.add_argument('--groups-per-district',type=int,default=12)
    args=parser.parse_args(argv)
    try:
        model,report=train_research(seed=args.seed,groups_per_district=args.groups_per_district)
        report['example_predictions']=[] if model is None else [predict_rent(model,dict(district=sorted(DISTRICTS.values())[0],
            area_sqm=65,rooms=2,floor=floor,total_floors=9)) for floor in (0,None)]
        print(json.dumps(report,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False))
        return 0
    except (ValueError,TypeError):
        print('Synthetic research preview refused: invalid parameters.',file=sys.stderr)
        return 1


if __name__=='__main__':
    sys.exit(main())
