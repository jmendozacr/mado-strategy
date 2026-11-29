from datetime import datetime

from raza_9am_model1.pipeline import classify_confirming_close, reference_open_ts_for


def test_close_strictly_inside_is_inside():
    assert classify_confirming_close(1.1050, 1.1000, 1.1100) == "INSIDE"


def test_close_strictly_outside_above_is_outside():
    assert classify_confirming_close(1.1150, 1.1000, 1.1100) == "OUTSIDE"


def test_close_strictly_outside_below_is_outside():
    assert classify_confirming_close(1.0950, 1.1000, 1.1100) == "OUTSIDE"


def test_close_exactly_on_high_boundary_is_exact_boundary():
    assert classify_confirming_close(1.1100, 1.1000, 1.1100) == "EXACT_BOUNDARY"


def test_close_exactly_on_low_boundary_is_exact_boundary():
    assert classify_confirming_close(1.1000, 1.1000, 1.1100) == "EXACT_BOUNDARY"


def test_close_within_tolerance_of_high_boundary_is_exact_boundary():
    # 1e-9 tolerance, symmetric
    assert classify_confirming_close(1.1100 + 5e-10, 1.1000, 1.1100) == "EXACT_BOUNDARY"


def test_close_just_beyond_tolerance_of_high_boundary_is_outside():
    assert classify_confirming_close(1.1100 + 5e-8, 1.1000, 1.1100) == "OUTSIDE"


def test_reference_open_is_same_ny_calendar_day_at_0500():
    # 9AM model: reference (05:00 NY) and current (09:00 NY) share the SAME NY day.
    # 2024-06-10 09:00 NY (EDT, UTC-4) -> 13:00 UTC.
    current_open_ts = datetime(2024, 6, 10, 13, 0)
    ref_open = reference_open_ts_for(current_open_ts)
    # 05:00 NY EDT -> 09:00 UTC, same calendar day.
    assert ref_open == datetime(2024, 6, 10, 9, 0)


def test_reference_open_handles_dst_transition_correctly():
    # 2026-03-09 is the Monday after the US "spring forward" (2026-03-08).
    # 09:00 NY EDT on 2026-03-09 -> 13:00 UTC.
    current_open_ts = datetime(2026, 3, 9, 13, 0)
    ref_open = reference_open_ts_for(current_open_ts)
    # 05:00 NY EDT -> 09:00 UTC (already past the transition).
    assert ref_open == datetime(2026, 3, 9, 9, 0)
