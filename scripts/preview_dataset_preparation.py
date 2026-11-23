"""Offline invented dataset preparation. No data files, databases, network or models."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.datasets.preparation import DatasetPreparer
from backend.app.datasets.synthetic_preparation import fixture,SCENARIOS,EVALUATED_AT


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario',choices=('all',)+SCENARIOS,default='demonstration')
    parser.add_argument('--json',action='store_true')
    args=parser.parse_args(argv)
    names=SCENARIOS if args.scenario=='all' else (args.scenario,)
    reports={name:DatasetPreparer().prepare(fixture(name),evaluated_at=EVALUATED_AT).report.model_dump(mode='json') for name in names}
    if args.json:print(json.dumps(reports,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False))
    else:
        print('SYNTHETIC COHORTS ONLY — operational_authorization=false; real_data_eligible=false; coordinate_valuation_enabled=false')
        for name,r in reports.items():
            print(f"{name}: {r['status']} | included={r['included_count']} | excluded={r['excluded_occurrences']} | review={r['review_occurrences']} | withheld={r['withheld_occurrences']}")
            for group in r['groups']:
                if group['classification']!='distinct_property':print(f"  {group['classification']}: {', '.join(group['observation_ids'])} | {', '.join(group['reason_codes'])}")
    return 0


if __name__=='__main__':sys.exit(main())
