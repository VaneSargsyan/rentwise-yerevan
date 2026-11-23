"""Offline synthetic enforcement; no collection/storage/training/serving actually occurs."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.governance.enforcement import EnforcementBoundary,SyntheticCallback
from backend.app.governance.synthetic_enforcement import fixture,SCENARIOS,demo_callback,revocation_demo


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario',choices=('all','revocation_demo')+SCENARIOS,default='all')
    parser.add_argument('--json',action='store_true')
    args=parser.parse_args(argv)
    names=SCENARIOS if args.scenario=='all' else (() if args.scenario=='revocation_demo' else (args.scenario,))
    reports={name:EnforcementBoundary().serving(callback=SyntheticCallback(demo_callback),**fixture(name)).report for name in names}
    if args.scenario in ('all','revocation_demo'):reports['revocation_demo']=revocation_demo()
    if args.json:print(json.dumps(reports,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False))
    else:
        print('SYNTHETIC CALLBACKS ONLY — operational_authorization=false; real_data_eligible=false; coordinate_valuation_enabled=false')
        for name,report in reports.items():
            if name=='revocation_demo':
                print(f"revocation_demo: before={report['before']['outcome']} | after_reuse={report['after_reuse']['outcome']} | after_fresh={report['after_fresh']['outcome']}")
            else:
                print(f"{name}: {report['decision']['decision']} | callback_executed={report['callback_executed']} | reasons={', '.join(report['reason_codes']) or 'synthetic_dependencies_consistent'}")
    return 0


if __name__=='__main__':sys.exit(main())
