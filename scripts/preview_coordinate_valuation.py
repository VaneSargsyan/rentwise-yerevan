"""Offline invented coordinate valuation. No server, files, network or real data."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.analytics.coordinate_valuation import SyntheticCoordinateService


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--json',action='store_true');args=parser.parse_args(argv)
    service=SyntheticCoordinateService()
    cases={'interior':(10.5,20.5,None),'high_asking':(10.5,20.5,1200000.),'low_asking':(10.5,20.5,30000.),
        'outside':(15.,25.,None),'hole':(11.5,21.5,None),'shared_boundary':(10.5,24.,None),'missing_provenance':(10.7,20.7,None)}
    reports={name:service.evaluate(dict(latitude=lat,longitude=lon,area_sqm=60.,rooms=2,floor=0,total_floors=9,
        asking_monthly_rent_amd=asking)).model_dump(mode='json') for name,(lat,lon,asking) in cases.items()}
    if args.json:print(json.dumps(reports,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False))
    else:
        print('INVENTED COORDINATES ONLY — operational_authorization=false; real_data_eligible=false; coordinate_valuation_enabled=false; verified_fair_market_rent=false')
        for name,report in reports.items():
            estimate=report['estimate'];comparison=report['asking_price_comparison']
            print(f"{name}: {report['outcome']} | AMD={estimate['estimated_monthly_rent_amd'] if estimate else None} | comparison={comparison['classification'] if comparison else None} | {', '.join(report['reason_codes'])}")
        print('Grouped synthetic validation:',json.dumps(service._metrics(),sort_keys=True))
        print('Distances are explanatory straight-line context; no geographic predictor or real-world accuracy is established.')
    return 0 if reports['interior']['outcome']=='synthetic_research_estimate' else 1


if __name__=='__main__':sys.exit(main())
