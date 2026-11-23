"""Offline synthetic weekly workflow, invoked manually or by a synthetic cron job."""
import argparse,json
from datetime import datetime
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.datasets import weekly_runner as runner
from backend.app.datasets.weekly_runner_contracts import NAMES, ZONE
from backend.app.db import workflow_journal as journal

REFUSAL_REASONS = frozenset({
    'period_fixture_conflict', 'attempt_identity_conflict', 'reconcile_required',
    'explicit_retry_required', 'invalid_retry', 'invalid_attempt_clock', 'invalid_attempt_id',
    'attempt_not_started', 'inventory_identity_mismatch', 'explicit_inventory_seed_required',
    'inventory_not_enrolled', 'inventory_unavailable', 'workflow_unavailable',
    'future_fixture', 'not_found',
    'outside_synthetic_cron_day',
})


class SafeParser(argparse.ArgumentParser):
    def error(self,message):
        print(json.dumps(dict(error='invalid_workflow_arguments')))
        raise SystemExit(2)


def main(argv=None):
    parser=SafeParser(description=__doc__)
    parser.add_argument('command',choices=('init-journal','list-fixtures','preview','run','run-current-week','list-attempts','show-attempt','show-events','reconcile'))
    parser.add_argument('--journal',type=Path)
    parser.add_argument('--inventory-db',type=Path)
    parser.add_argument('--period')
    parser.add_argument('--fixture',choices=NAMES)
    parser.add_argument('--attempt-id')
    parser.add_argument('--retry-of')
    parser.add_argument('--at',help='Explicit injected attempt/evaluation clock; default is current UTC')
    parser.add_argument('--status',choices=journal.STATUSES)
    parser.add_argument('--limit',type=int,default=20)
    parser.add_argument('--offset',type=int,default=0)
    args=parser.parse_args(argv)
    try:
        if args.command=='list-fixtures':result=dict(input_kind='synthetic_only',fixture_version='1.0.0',fixtures=list(NAMES),operational_authorization=False)
        else:
            if args.journal is None:raise ValueError('Explicit journal required')
            if args.command in ('init-journal','preview','run','run-current-week','reconcile') and args.inventory_db is None:raise ValueError('Explicit inventory required')
            if args.command=='init-journal':result=runner.initialize(args.journal,args.inventory_db)
            elif args.command=='run-current-week':
                if any(value is not None for value in (args.period,args.fixture,args.attempt_id,args.retry_of,args.status)):
                    raise ValueError('Synthetic cron fixes the fixture and attempt identity')
                at = runner._clock(args.at)
                local = datetime.fromisoformat(at).astimezone(ZONE)
                if local.weekday() != 3:
                    raise journal.Error('outside_synthetic_cron_day')
                year, week, _ = local.isocalendar()
                period = f'{year:04d}-W{week:02d}'
                result = runner.run(args.journal, args.inventory_db, fixture_name='positive',
                                    period=period, attempt_id=f'synthetic-attempt-cron-{period}', at=at)
            elif args.command in ('preview','run'):
                if not args.fixture or not args.period:raise ValueError('Period and fixture required')
                params=dict(fixture_name=args.fixture,period=args.period,at=args.at)
                if args.command=='run':params.update(attempt_id=args.attempt_id,retry_of=args.retry_of)
                result=getattr(runner,args.command)(args.journal,args.inventory_db,**params)
            elif args.command=='reconcile':result=runner.reconcile(args.journal,args.inventory_db,attempt_id=args.attempt_id,at=args.at)
            elif args.command in ('show-attempt','show-events'):
                if not args.attempt_id or not journal.ATTEMPT.fullmatch(args.attempt_id):raise ValueError('Invalid attempt ID')
                if args.command=='show-attempt':
                    result=journal.detail(args.journal,args.attempt_id)
                else:
                    if not 1<=args.limit<=50 or not 0<=args.offset<=1000:raise ValueError('Invalid pagination')
                    result=journal.history(args.journal,args.attempt_id,limit=args.limit,offset=args.offset)
            else:
                if not 1<=args.limit<=50 or not 0<=args.offset<=1000:raise ValueError('Invalid pagination')
                result=journal.listing(args.journal,status=args.status,limit=args.limit,offset=args.offset)
        print(json.dumps(result,sort_keys=True,ensure_ascii=False))
        if args.command != 'show-events':
            if result.get('attempt',{}).get('status')=='failed':return 1
            if result.get('attempt',{}).get('status') in ('started','interrupted'):return 3
        return 0
    except Exception as exc:
        reason = exc.code if isinstance(exc, journal.Error) and exc.code in REFUSAL_REASONS else 'invalid_or_unavailable'
        print(json.dumps(dict(error='synthetic_workflow_refused', reason=reason,
                              message='Check explicit paths, fixture/period, initialization, retry and reconciliation context.')))
        return 2


if __name__=='__main__':sys.exit(main())
