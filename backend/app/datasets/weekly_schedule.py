"""Pure due-time calculations, no scheduler activation or workers."""
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from .weekly_contracts import WeeklyPolicy
from ..governance.permission_policy import utc

ZONE=ZoneInfo('Asia/Yerevan')


def _local_slot(day,policy):
    naive=datetime(day.year,day.month,day.day,policy.hour,policy.minute)
    candidates=[]
    for fold in (0,1):
        aware=naive.replace(tzinfo=ZONE,fold=fold)
        stamp=utc(aware.isoformat())
        back=datetime.fromisoformat(stamp).astimezone(ZONE)
        if back.replace(tzinfo=None)==naive and stamp not in candidates:candidates.append(stamp)
    if len(candidates)!=1:raise ValueError('Ambiguous or nonexistent local scheduled time')
    return candidates[0]


def next_weekly_run(after,policy,*,inclusive=False):
    policy=WeeklyPolicy.model_validate(policy.model_dump() if isinstance(policy,WeeklyPolicy) else policy)
    if type(inclusive) is not bool:raise ValueError('Explicit inclusive flag required')
    at=utc(after);day=datetime.fromisoformat(at).astimezone(ZONE).date()
    for offset in range(8):
        candidate=day+timedelta(days=offset)
        if candidate.weekday()==policy.weekday:
            stamp=_local_slot(candidate,policy)
            if stamp>at or (inclusive and stamp==at):
                return dict(schema_version='1.0.0',timezone=policy.timezone,scheduled_at=stamp,
                    local_scheduled_at=datetime.fromisoformat(stamp).astimezone(ZONE).isoformat(),
                    schedule_version=policy.version,operational_authorization=False,real_data_eligible=False,coordinate_valuation_enabled=False)
    raise ValueError('No supported slot')


def validate_slot(stamp,policy):
    normalized=utc(stamp)
    return next_weekly_run(normalized,policy,inclusive=True)['scheduled_at']==normalized
