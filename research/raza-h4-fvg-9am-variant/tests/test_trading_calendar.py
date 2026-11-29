from datetime import date, datetime, timedelta

from raza_h4fvg.trading_calendar import daily_candle_close_dates, is_scheduled_9am_session, previous_trading_day
from raza_h4fvg.daily_bias import _daily_open_utc


def test_saturday_and_sunday_have_no_scheduled_session():
    assert is_scheduled_9am_session(date(2026, 3, 7)) is False  # Saturday
    assert is_scheduled_9am_session(date(2026, 3, 8)) is False  # Sunday


def test_weekdays_have_a_scheduled_session():
    for d in (date(2026, 3, 2), date(2026, 3, 3), date(2026, 3, 4), date(2026, 3, 5), date(2026, 3, 6)):
        assert is_scheduled_9am_session(d) is True


def test_previous_trading_day_skips_weekend():
    assert previous_trading_day(date(2024, 6, 10)) == date(2024, 6, 7)  # Monday -> Friday
    assert previous_trading_day(date(2024, 6, 11)) == date(2024, 6, 10)  # Tuesday -> Monday
    assert previous_trading_day(date(2024, 6, 8)) == date(2024, 6, 7)  # Saturday -> Friday
    assert previous_trading_day(date(2024, 6, 9)) == date(2024, 6, 7)  # Sunday -> Friday


def test_monday_session_candles_close_friday_and_thursday():
    monday = date(2024, 6, 10)
    close_today, close_yesterday = daily_candle_close_dates(monday)
    assert close_today == date(2024, 6, 7)  # Friday
    assert close_yesterday == date(2024, 6, 6)  # Thursday


def test_tuesday_session_candles_close_monday_and_friday():
    tuesday = date(2024, 6, 11)
    close_today, close_yesterday = daily_candle_close_dates(tuesday)
    assert close_today == date(2024, 6, 10)  # Monday
    assert close_yesterday == date(2024, 6, 7)  # Friday


def test_midweek_sessions_unaffected_by_the_correction():
    """Wednesday/Thursday/Friday session dates: identical to the original
    fixed calendar-day arithmetic (session_date - 1 / - 2 for close dates),
    since no weekend is crossed -- the correction only changes Monday and
    Tuesday session dates."""
    for session_date in (date(2024, 6, 12), date(2024, 6, 13), date(2024, 6, 14)):  # Wed, Thu, Fri
        close_today, close_yesterday = daily_candle_close_dates(session_date)
        assert close_today == session_date - timedelta(days=1)
        assert close_yesterday == session_date - timedelta(days=2)


def test_dst_transition_weekend_preserves_correct_utc_offset():
    """2026-03-08 is the US "spring forward" Sunday (2nd Sunday of March).
    A daily candle closing the Thursday before (2026-03-05, EST, UTC-5)
    and the Thursday after (2026-03-12, EDT, UTC-4) must each resolve
    through zoneinfo, never a fixed UTC offset."""
    pre_transition_close = _daily_open_utc(date(2026, 3, 5))
    post_transition_close = _daily_open_utc(date(2026, 3, 12))
    assert pre_transition_close == datetime(2026, 3, 5, 22, 0)  # 17:00 NY EST -> 22:00 UTC
    assert post_transition_close == datetime(2026, 3, 12, 21, 0)  # 17:00 NY EDT -> 21:00 UTC
