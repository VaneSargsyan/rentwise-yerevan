from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

SOURCE = "WSE.AM"

TIMEZONE = "Asia/Yerevan"

WEEKDAY = 3
HOUR = 12
MINUTE = 5

MAX_CATALOG_REQUESTS = 2
MAX_DETAIL_REQUESTS = 30

MINIMUM_COLLECTION_INTERVAL = timedelta(days=7)

FIRST_ALLOWED_AT = datetime(
    2026, 12, 10, 12, 5,
    tzinfo=ZoneInfo(TIMEZONE)
)


def next_run(after=None):

    if after is None:
        after = datetime.now(timezone.utc)

    if after.tzinfo is None:
        raise ValueError("Timezone required")

    local = after.astimezone(ZoneInfo(TIMEZONE))

    for offset in range(8):

        day = local.date() + timedelta(days=offset)

        if day.weekday() != WEEKDAY:
            continue

        candidate = datetime(
            day.year, day.month, day.day,
            HOUR, MINUTE,
            tzinfo=ZoneInfo(TIMEZONE)
        )

        if candidate > local and candidate >= FIRST_ALLOWED_AT:
            return candidate

    if local < FIRST_ALLOWED_AT:
        return FIRST_ALLOWED_AT

    raise ValueError("Schedule unavailable")


def collection_allowed(last_attempt, now):

    if now.tzinfo is None:
        raise ValueError("Timezone required")

    if now < FIRST_ALLOWED_AT:
        return False

    if last_attempt is None:
        return True

    if last_attempt.tzinfo is None:
        raise ValueError("Timezone required")

    return now - last_attempt >= MINIMUM_COLLECTION_INTERVAL


def policy():

    return {
        "source": SOURCE,
        "frequency": "weekly",
        "timezone": TIMEZONE,
        "weekday": "Thursday",
        "time": "12:05",
        "max_catalog_requests": MAX_CATALOG_REQUESTS,
        "max_detail_requests": MAX_DETAIL_REQUESTS,
        "minimum_interval_days": 7,
        "first_allowed_at": FIRST_ALLOWED_AT.isoformat(),
        "next_run": next_run().isoformat(),
        "noncommercial": True,
        "local_only": True,
        "personal_data": False,
        "redistribution": False,
        "archive_from_partial_sample": False
    }
