"""Offline synthetic geographic approval examples. No URLs/files/models are fetched."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.governance.geographic_evidence import integrate_geographic_readiness
from backend.app.governance.synthetic_geographic_evidence import fixture,SCENARIOS,EVALUATED_AT


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario',choices=('all',)+SCENARIOS,default='all')
    parser.add_argument('--json',action='store_true')
    args=parser.parse_args(argv)
    names=SCENARIOS if args.scenario=='all' else (args.scenario,)
    reports={name:integrate_geographic_readiness(**fixture(name),evaluated_at=EVALUATED_AT) for name in names}
    if args.json:print(json.dumps(reports,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False))
    else:
        print('SYNTHETIC EVIDENCE ONLY — operational_authorization=false; real_data_eligible=false; coordinate_valuation_enabled=false')
        for name,report in reports.items():
            print(f"{name}: geographic={report['geographic_report']['state']} | readiness={report['state']} | reasons={', '.join(report['reason_codes']) or 'synthetic_evidence_consistent'}")
    return 0


if __name__=='__main__':sys.exit(main())
