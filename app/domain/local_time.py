"""Local calendar day of the institution (America/Sao_Paulo); storage stays in UTC.

Only the *calendar day* shown to people and the day boundaries of period
filters use the local clock. Every stored instant remains timezone-aware UTC.
"""
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    LOCAL_TIMEZONE = ZoneInfo("America/Sao_Paulo")
except ZoneInfoNotFoundError:  # no tz database installed (e.g. Windows without tzdata)
    # Brazil has had no daylight saving time since 2019, so the fixed offset is
    # right for current data. Installing `tzdata` restores the full history.
    LOCAL_TIMEZONE = timezone(timedelta(hours=-3), "BRT")


def local_date(instant: datetime) -> date:
    """Calendar day, on the local clock, of a stored instant (naive means UTC)."""
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=timezone.utc)
    return instant.astimezone(LOCAL_TIMEZONE).date()


def local_datetime(instant: datetime) -> datetime:
    """A stored instant (naive means UTC) on the local clock, for display."""
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=timezone.utc)
    return instant.astimezone(LOCAL_TIMEZONE)


def local_day_start_utc(day: date) -> datetime:
    """The UTC instant at which the local calendar day begins."""
    return datetime.combine(day, time.min, LOCAL_TIMEZONE).astimezone(timezone.utc)
