from fvgf_stats.report import CONTROL_FUNNEL, VARIANT_FUNNEL, funnel, fvg_touch_breakdown, net_r_metrics


def _rec(outcome, **kwargs):
    base = {
        "outcome": outcome, "daily_bias": None, "r_multiple": None, "trade_outcome": None,
        "fvg_no_touch_reason": None, "touch_timeframes": (), "touch_before_sweep": None,
        "touch_at_1300_boundary": None,
    }
    base.update(kwargs)
    return base


def test_control_funnel_stages():
    sessions = {
        ("EURUSD", "2024-01-01"): _rec("MISSING_DATA"),
        ("EURUSD", "2024-01-02"): _rec("NO_ACTIVE_CRT"),
        ("EURUSD", "2024-01-03"): _rec("CRT_DIRECTION_CONFLICT"),
        ("EURUSD", "2024-01-04"): _rec("ENTERED", trade_outcome="win", r_multiple=2.0),
    }
    result = funnel(sessions, CONTROL_FUNNEL)
    assert result["n_missing_data"] == 1
    assert result["n_no_bias"] == 2
    assert result["n_closed_trades"] == 1


def test_variant_funnel_separates_fvg_touch_stage():
    sessions = {
        ("EURUSD", "2024-01-01"): _rec("NO_FVG_TOUCH_BY_CONFIRMATION", fvg_no_touch_reason="no_qualifying_zone"),
        ("EURUSD", "2024-01-02"): _rec("NO_FVG_TOUCH_BY_CONFIRMATION", fvg_no_touch_reason="zone_untouched"),
        ("EURUSD", "2024-01-03"): _rec("ENTERED", trade_outcome="win", r_multiple=3.0, touch_timeframes=("H4",)),
    }
    result = funnel(sessions, VARIANT_FUNNEL)
    assert result["n_no_fvg_touch_by_confirmation"] == 2
    assert result["n_closed_trades"] == 1

    breakdown = fvg_touch_breakdown(sessions)
    assert breakdown["no_touch_reasons"] == {"no_qualifying_zone": 1, "zone_untouched": 1}
    assert breakdown["touch_source_counts"] == {"('H4',)": 1}


def test_net_r_metrics_zero_fills_non_entered():
    sessions = {
        ("EURUSD", "2024-01-01"): _rec("NO_SWEEP_BY_1300"),
        ("EURUSD", "2024-01-02"): _rec("ENTERED", trade_outcome="win", r_multiple=2.0),
        ("EURUSD", "2024-01-03"): _rec("MISSING_DATA"),
    }
    result = net_r_metrics(sessions)
    assert result["n_evaluable_sessions"] == 2
    assert result["net_r_per_evaluable_session"] == 2.0
