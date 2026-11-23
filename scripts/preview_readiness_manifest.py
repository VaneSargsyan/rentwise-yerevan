"""Offline invented dependency reports; no files, coordinates, models or real grants."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.governance.readiness import evaluate_readiness,USES
from backend.app.governance.synthetic_readiness import fixture,SCENARIOS,EVALUATED_AT


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario',choices=('all',)+SCENARIOS,default='all')
    parser.add_argument('--purpose',choices=USES,default='public_prediction_serving')
    parser.add_argument('--json',action='store_true')
    args=parser.parse_args(argv)
    names=SCENARIOS if args.scenario=='all' else (args.scenario,)
    reports={name:evaluate_readiness(fixture(name),evaluated_at=EVALUATED_AT,purpose=args.purpose) for name in names}
    if args.json:
        print(json.dumps(reports,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False))
    else:
        print('SYNTHETIC-ONLY SIMULATION — operational_authorization=false; real_data_eligible=false')
        for name,report in reports.items():
            print(f"{name}: {report['state']} | reasons: {', '.join(report['reason_codes']) or 'synthetic_dependencies_consistent'}")
    return 0


if __name__=='__main__':
    sys.exit(main())
