from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo


def zone(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(name or "Africa/Harare")
    except Exception:
        return ZoneInfo("Africa/Harare")


def now_local(tz_name: str | None) -> datetime:
    return datetime.now(zone(tz_name))


def today_local(tz_name: str | None):
    return now_local(tz_name).date()


def week_start_utc(tz_name: str | None) -> datetime:
    now = now_local(tz_name)
    start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return start.astimezone(timezone.utc)
