"""Offline acquisition preview. No files, DBs, collectors or source services loaded."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.governance.synthetic_acquisition import SCENARIOS, preview


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario',choices=('all',)+SCENARIOS,default='all')
    parser.add_argument('--json',action='store_true')
    args=parser.parse_args(argv)
    names=SCENARIOS if args.scenario=='all' else (args.scenario,)
    reports={name:preview(name) for name in names}
    if args.json:
        print(json.dumps(reports,sort_keys=True,indent=2,allow_nan=False))
    else:
        print('OFFLINE TEST ONLY — operational_authorization=false; real_data_eligible=false')
        for name,report in reports.items():
            print(f"{name}: {report['outcome']} | {', '.join(report['reason_codes'])}")
    return 0


if __name__=='__main__':
    sys.exit(main())
