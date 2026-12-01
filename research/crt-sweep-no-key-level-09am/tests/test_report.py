from nkl_stats.report import funnel, max_drawdown, net_r_metrics


def _rec(outcome, **kwargs):
    base = {
        "outcome": outcome, "daily_bias": None, "bias_reason": None, "bias_source": None,
        "reference_high": None, "reference_low": None, "sweep_index": None, "confirmation_index": None,
        "confirmed_at_1300_boundary": None, "completed_h4_crt_label": None, "risk_reward": None,
        "r_multiple": None, "trade_outcome": None,
    }
    base.update(kwargs)
    return base


def test_funnel_stages_sum_correctly():
    sessions = {
        ("EURUSD", "2024-01-01"): _rec("MISSING_DATA"),
        ("EURUSD", "2024-01-02"): _rec("NO_DAILY_BIAS"),
        ("EURUSD", "2024-01-03"): _rec("NO_SWEEP_BY_1300"),
        ("EURUSD", "2024-01-04"): _rec("EXPIRED"),
        ("EURUSD", "2024-01-05"): _rec("RR_FLOOR_REJECTED"),
        ("EURUSD", "2024-01-08"): _rec("UNFILLED_ORDER"),
        ("EURUSD", "2024-01-09"): _rec("ENTERED", trade_outcome="win", r_multiple=3.0),
        ("EURUSD", "2024-01-10"): _rec("ENTERED", trade_outcome="open", r_multiple=None),
    }
    result = funnel(sessions)
    assert result["n_scheduled"] == 8
    assert result["n_missing_data"] == 1
    assert result["n_evaluable"] == 7
    assert result["n_no_daily_bias"] == 1
    assert result["n_daily_bias_resolved"] == 6
    assert result["n_no_sweep_by_1300"] == 1
    assert result["n_directional_sweep_observed"] == 5
    assert result["n_expired"] == 1
    assert result["n_m15_confirmed"] == 4
    assert result["n_rr_floor_rejected"] == 1
    assert result["n_rr_qualified"] == 3
    assert result["n_unfilled_order"] == 1
    assert result["n_filled"] == 2
    assert result["n_open_trades"] == 1
    assert result["n_closed_trades"] == 1


def test_net_r_metrics_zero_fills_non_entered_and_separates_open():
    sessions = {
        ("EURUSD", "2024-01-01"): _rec("NO_SWEEP_BY_1300"),
        ("EURUSD", "2024-01-02"): _rec("ENTERED", trade_outcome="win", r_multiple=4.0),
        ("EURUSD", "2024-01-03"): _rec("ENTERED", trade_outcome="loss", r_multiple=-1.0),
        ("EURUSD", "2024-01-04"): _rec("ENTERED", trade_outcome="open", r_multiple=None),
        ("EURUSD", "2024-01-05"): _rec("MISSING_DATA"),  # excluded from evaluable
    }
    result = net_r_metrics(sessions)
    assert result["n_evaluable_sessions"] == 4  # MISSING_DATA excluded
    assert result["n_closed_trades"] == 2
    assert result["n_open_trades"] == 1
    assert result["net_r_per_evaluable_session"] == 3.0  # 0 + 4 + (-1) + 0 (open contributes 0 here)
    assert result["net_r_closed_trades_only"] == 3.0
    assert result["win_rate_closed_trades"] == 0.5


def test_max_drawdown_tracks_peak_to_trough():
    sessions = {
        ("EURUSD", "2024-01-01"): _rec("ENTERED", trade_outcome="win", r_multiple=3.0),
        ("EURUSD", "2024-01-02"): _rec("ENTERED", trade_outcome="loss", r_multiple=-1.0),
        ("EURUSD", "2024-01-03"): _rec("ENTERED", trade_outcome="loss", r_multiple=-4.0),
        ("EURUSD", "2024-01-04"): _rec("ENTERED", trade_outcome="win", r_multiple=2.0),
    }
    result = max_drawdown(sessions)
    # equity: 3, 2, -2, 0 -- peak 3, trough -2 -> drawdown 5
    assert result["max_drawdown_r"] == 5.0
    assert result["final_equity_r"] == 0.0
    assert result["n_trades_in_curve"] == 4
