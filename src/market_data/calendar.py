import exchange_calendars as xcals
import pandas as pd


def sessions_between(start, end, calendar="XNYS", now=None):
    """Completed regular sessions in [start, end); dates retain exchange-day meaning."""
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    cal = xcals.get_calendar(
        calendar, start=start - pd.Timedelta(days=7), end=end + pd.Timedelta(days=7)
    )
    sessions = cal.sessions[(cal.sessions >= start) & (cal.sessions < end)]
    now = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
    now = now.tz_localize("UTC") if now.tzinfo is None else now.tz_convert("UTC")
    # Leave a short buffer for the daily bar to settle after the scheduled close.
    completed = [s for s in sessions if cal.session_close(s) + pd.Timedelta(minutes=30) <= now]
    index = pd.DatetimeIndex(completed, name="date")
    return index.tz_localize(None).normalize()
