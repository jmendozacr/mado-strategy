"""Scheduled-session and daily-candle-close calendar helpers.

Protocol Amendment 1 (`docs/05-calendar-correction-protocol-amendment.md`).
Restates the same standing FX-week convention already documented elsewhere
in this repository -- `audit/trader-algorithm-fidelity/engine.py::
is_forex_weekend_ny`: "Standard forex week closure: Friday 17:00 NY
through Sunday 17:00 NY ... no charter defines this boundary" -- rather
than importing it: that module is this experiment's own read-only/
"uninspected" boundary (`docs/00-checkpoint-and-scope.md`), so the
convention is reimplemented independently here instead of taken as a
cross-experiment dependency.

No holiday/shortened-session calendar is encoded (none is available in
this offline repository); see the amendment doc for why a weekday data
gap stays `MISSING_DATA`, never inferred to be a holiday.
"""
from __future__ import annotations

from datetime import date, timedelta

_ONE_DAY = timedelta(days=1)


def is_scheduled_9am_session(ny_date: date) -> bool:
    """A 09:00 NY FX session is scheduled Monday-Friday only; Saturday
    and Sunday NY calendar dates are never scheduled sessions."""
    return ny_date.weekday() <= 4


def previous_trading_day(ny_date: date) -> date:
    """Steps back one calendar day at a time, skipping Saturday/Sunday,
    until a scheduled weekday is reached. Never returns `ny_date` itself."""
    prev = ny_date - _ONE_DAY
    while prev.weekday() >= 5:
        prev -= _ONE_DAY
    return prev


def daily_candle_close_dates(session_date: date) -> tuple[date, date]:
    """The two most recently completed daily-candle (17:00 NY) close
    dates strictly before the 09:00 NY session on `session_date` --
    (close_today, close_yesterday), per Protocol Amendment 1. A daily
    candle's own open is always 17:00 NY on the single preceding
    calendar day (never two days back -- for a Monday close that is
    Sunday, the documented FX week-open, correct by construction)."""
    close_today = previous_trading_day(session_date)
    close_yesterday = previous_trading_day(close_today)
    return close_today, close_yesterday
