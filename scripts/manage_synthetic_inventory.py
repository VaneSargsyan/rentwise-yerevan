"""Explicit offline synthetic inventory operations. Only built-in scenarios, no input files."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.db import synthetic_inventory as store
from backend.app.datasets.synthetic_inventory import Batch,Removal,initial_batch

SCENARIOS={'absence-1':('2026-11-02T12:00:00Z','complete'),'absence-2':('2026-11-03T12:00:00Z','complete'),
 'absence-3':('2026-11-09T12:00:00Z','complete'),'restore':('2026-11-10T12:00:00Z','complete'),
 'unavailable':('2026-11-11T12:00:00Z','complete'),'partial':('2026-11-12T12:00:00Z','partial'),
 'failed':('2026-11-13T12:00:00Z','failed'),'temporary-error':('2026-11-14T12:00:00Z','temporary_error'),
 'removal':('2026-11-15T12:00:00Z','complete')}


def scenario(path,name):
    stamp,outcome=SCENARIOS[name];original=initial_batch().observations
    obs=original if name in ('restore','unavailable') else tuple(o for o in original if o.source_listing_id!='1')
    if name=='unavailable':obs=tuple(o.model_copy(update={'availability':'temporarily_unavailable'}) if o.source_listing_id=='1' else o for o in obs)
    if outcome in ('failed','temporary_error'):obs=()
    return Batch(id='synthetic-inventory-'+name,operation_id='synthetic-inventory-'+name,captured_at=stamp,
        evidence_reference='synthetic-inventory-evidence-'+name,outcome=outcome,observations=obs,
        removals=(Removal(source_listing_id='1',evidence_reference='synthetic-explicit-removal'),) if name=='removal' else (),
        expected_revisions=store.revisions(path))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db',type=Path,required=True)
    parser.add_argument('operation',choices=('init','seed','status','replay','cleanup-preview','cleanup'))
    parser.add_argument('--scenario',choices=tuple(SCENARIOS))
    parser.add_argument('--at',help='Explicit timezone-aware synthetic evaluation clock')
    parser.add_argument('--operation-id',help='Required synthetic identifier for cleanup writes')
    args=parser.parse_args(argv)
    try:
        if args.operation=='init':result=store.initialize(args.db)
        elif args.operation=='seed':result=store.seed(args.db)
        elif args.operation=='status':result=store.listing(args.db)
        elif args.operation=='replay':
            if not args.scenario:raise ValueError('Scenario required')
            batch=scenario(args.db,args.scenario)
            result=store.apply_batch(args.db,batch,at=args.at or batch.captured_at)
        else:
            if not args.at:raise ValueError('Evaluation time required')
            result=store.cleanup(args.db,at=args.at,operation_id=args.operation_id,
                expected_revisions=store.revisions(args.db),dry_run=args.operation=='cleanup-preview')
        print(json.dumps(result,sort_keys=True,ensure_ascii=False));return 0
    except Exception:
        print('Synthetic inventory operation refused. Check initialization, evidence order and revision context.',file=sys.stderr);return 1


if __name__=='__main__':sys.exit(main())
