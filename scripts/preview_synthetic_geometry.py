"""Offline invented geometry demonstration. No files, reference data, models or APIs."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.datasets.synthetic_geometry import assess_geographic_readiness
from backend.app.datasets.synthetic_geometry_fixtures import fixture,SCENARIOS,EVALUATED_AT


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario',choices=('all',)+SCENARIOS,default='all')
    parser.add_argument('--json',action='store_true')
    args=parser.parse_args(argv)
    names=SCENARIOS if args.scenario=='all' else (args.scenario,)
    reports={name:assess_geographic_readiness(**fixture(name),evaluated_at=EVALUATED_AT).model_dump() for name in names}
    if args.json:
        print(json.dumps(reports,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False))
    else:
        print('INVENTED SYNTHETIC GEOMETRY ONLY — real_data_eligible=false; coordinate_valuation_enabled=false')
        for name,report in reports.items():
            resolution=report['resolution']
            print(f"{name}: {resolution['outcome']} | district={resolution['district_id']} | readiness={report['state']} | reasons={', '.join(report['reason_codes']) or 'synthetic_dependencies_consistent'}")
    return 0


if __name__=='__main__':
    sys.exit(main())
