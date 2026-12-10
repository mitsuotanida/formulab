from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from app.config import settings


def tz() -> ZoneInfo:
    return ZoneInfo(settings.app_timezone)


def now_local() -> datetime:
    return datetime.now(tz())


def today_local() -> date:
    return now_local().date()


def next_reset_local() -> datetime:
    """Instante (hora local) en que se renuevan las intervenciones diarias."""
    n = now_local()
    return datetime.combine(n.date() + timedelta(days=1), datetime.min.time(), tzinfo=tz())
