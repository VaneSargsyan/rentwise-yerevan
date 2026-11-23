"""Offline invented weekly lifecycle only. No scheduler, data files or persistence."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.datasets.synthetic_weekly import preview
from backend.app.datasets.weekly_schedule import next_weekly_run


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json',action='store_true')
    args=parser.parse_args(argv)
    report=preview()
    if args.json:print(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False))
    else:
        print('SYNTHETIC SIMULATION ONLY — operational_authorization=false; real_data_eligible=false; coordinate_valuation_enabled=false')
        for result in report['results']:
            print(f"{result['audit']['run_id']}: {result['outcome']} | {', '.join(result['reason_codes']) or 'no_blockers'}")
            publication=result['publication']
            if publication:
                print(f"  inventory: {publication['inventory_before']} -> {publication['inventory_after']}; eligible={publication['preparation']['included_count']}; review_items={publication['review_count']}")
                print(f"  outliers: {publication['outliers']['classification_counts']}")
                for transition in publication['transitions']:
                    if transition['new_status'] in ('inactive','missing_pending_retirement'):
                        print(f"  {transition['listing_id']}: {transition['new_status']} | {', '.join(transition['reason_codes'])}")
        print('withdrawal control:',report.get('withdrawal_control'))
        print('review history:',report['audit']['review_status_counts'])
        policy=dict(version='1.0.0',timezone='Asia/Yerevan',weekday=1,hour=10,minute=0)
        due=next_weekly_run('2026-11-17T06:00:00Z',policy)
        print(f"next proposed slot: {due['scheduled_at']} ({due['local_scheduled_at']}); no scheduler activated")
    return 0 if [r['outcome'] for r in report['results']]==['committed','idempotent_replay','blocked','committed','committed','blocked'] else 1


if __name__=='__main__':sys.exit(main())
