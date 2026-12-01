from pcrt_stats.report import ARM_A_FUNNEL, ARM_B_FUNNEL, funnel, max_drawdown, net_r_metrics


def _rec(outcome, **kwargs):
    base = {"outcome": outcome, "daily_bias": None, "r_multiple": None, "trade_outcome": None}
    base.update(kwargs)
    return base


def test_arm_a_funnel_stages_sum_correctly():
    sessions = {
        ("EURUSD", "2024-01-01"): _rec("MISSING_DATA"),
        ("EURUSD", "2024-01-02"): _rec("NO_DAILY_BIAS"),
        ("EURUSD", "2024-01-03"): _rec("NO_SWEEP_BY_1300"),
        ("EURUSD", "2024-01-04"): _rec("EXPIRED"),
        ("EURUSD", "2024-01-05"): _rec("RR_FLOOR_REJECTED"),
        ("EURUSD", "2024-01-08"): _rec("UNFILLED_ORDER"),
        ("EURUSD", "2024-01-09"): _rec("ENTERED", trade_outcome="win", r_multiple=3.0),
        ("EURUSD", "2024-01-10"): _rec("ENTERED", trade_outcome="open"),
    }
    result = funnel(sessions, ARM_A_FUNNEL)
    assert result["n_scheduled"] == 8
    assert result["n_missing_data"] == 1
    assert result["n_no_daily_bias"] == 1
    assert result["n_no_sweep_by_1300"] == 1
    assert result["n_expired"] == 1
    assert result["n_rr_floor_rejected"] == 1
    assert result["n_unfilled_order"] == 1
    assert result["n_filled"] == 2
    assert result["n_open_trades"] == 1
    assert result["n_closed_trades"] == 1


def test_arm_b_funnel_separates_no_bias_and_crt_resolved_before_confirmation():
    sessions = {
        ("EURUSD", "2024-01-01"): _rec("NO_ACTIVE_CRT"),
        ("EURUSD", "2024-01-02"): _rec("CRT_DIRECTION_CONFLICT"),
        ("EURUSD", "2024-01-03"): _rec("CRT_RESOLVED_BEFORE_CONFIRMATION"),
        ("EURUSD", "2024-01-04"): _rec("ENTERED", trade_outcome="loss", r_multiple=-1.0),
    }
    result = funnel(sessions, ARM_B_FUNNEL)
    assert result["n_no_bias"] == 2  # NO_ACTIVE_CRT + CRT_DIRECTION_CONFLICT
    assert result["n_crt_resolved_before_confirmation"] == 1
    assert result["n_filled"] == 1
    assert result["n_closed_trades"] == 1


def test_net_r_metrics_and_drawdown_share_the_zero_fill_convention():
    sessions = {
        ("EURUSD", "2024-01-01"): _rec("ENTERED", trade_outcome="win", r_multiple=4.0),
        ("EURUSD", "2024-01-02"): _rec("ENTERED", trade_outcome="loss", r_multiple=-1.0),
        ("EURUSD", "2024-01-03"): _rec("NO_SWEEP_BY_1300"),
        ("EURUSD", "2024-01-04"): _rec("MISSING_DATA"),
    }
    net_r = net_r_metrics(sessions)
    assert net_r["n_evaluable_sessions"] == 3  # MISSING_DATA excluded
    assert net_r["net_r_per_evaluable_session"] == 3.0
    assert net_r["win_rate_closed_trades"] == 0.5

    dd = max_drawdown(sessions)
    assert dd["max_drawdown_r"] == 1.0  # equity 4 -> 3, peak 4, trough 3
    assert dd["final_equity_r"] == 3.0
