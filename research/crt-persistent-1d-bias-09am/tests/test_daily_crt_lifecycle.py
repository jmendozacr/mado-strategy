from datetime import date

from conftest import daily_candle_bucket, ny_ts

from nkl.bias_htf import build_daily_candles

from pcrt.daily_crt_lifecycle import (
    build_lifecycle, detect_formations, live_crts_at_index, resolve_direction_at,
)

MON, TUE, WED, THU, FRI = (
    date(2024, 6, 3), date(2024, 6, 4), date(2024, 6, 5), date(2024, 6, 6), date(2024, 6, 7),
)
NEXT_MON = date(2024, 6, 10)


def _series(days_and_ohlc):
    """days_and_ohlc: list of (day, high, low, close). Builds one
    concatenated M15 series spanning all of them (96 bars/day)."""
    candles = []
    for day, high, low, close in days_and_ohlc:
        candles += daily_candle_bucket(day, high=high, low=low, close=close)
    timestamps = [c.timestamp for c in candles]
    return tuple(candles), timestamps


def test_formation_persists_through_a_neutral_day():
    days = [MON, TUE, WED]
    series, timestamps = _series([
        (MON, 1.10, 1.08, 1.09),    # C1
        (TUE, 1.105, 1.085, 1.095),  # C2: sweeps MON's high, closes inside -> bearish CRT forms
        (WED, 1.10, 1.09, 1.095),    # neutral vs TUE: no sweep -- CRT must stay live through this
    ])
    daily = build_daily_candles(timestamps, series, days)
    crts = build_lifecycle(days, daily, series, timestamps)

    assert len(crts) == 1
    crt = crts[0]
    assert crt.direction == "bearish"
    assert crt.target == 1.08  # MON's low (C1)
    assert crt.protected_level == 1.105  # TUE's high (C2)
    assert crt.resolution == "LIVE_AT_DATA_END"

    # Query liveness at WED's 09:00 bar -- still live.
    wed_0900_ts = ny_ts(WED.year, WED.month, WED.day, 9)
    k = timestamps.index(wed_0900_ts)
    assert crt in live_crts_at_index(crts, k)


def test_formation_persists_across_a_weekend():
    # trading_days_covered already skips Sat/Sun -- no special-cased weekend logic in resolve_crt;
    # this proves persistence survives the Fri -> Mon jump unassisted.
    full_days = [THU, FRI, NEXT_MON]
    series, timestamps = _series([
        (THU, 1.10, 1.08, 1.09),
        (FRI, 1.105, 1.085, 1.095),   # bearish forms (THU=C1, FRI=C2)
        (NEXT_MON, 1.10, 1.09, 1.095),  # neutral vs FRI -- no new formation, no touch, no invalidation
    ])
    daily = build_daily_candles(timestamps, series, full_days)
    crts = build_lifecycle(full_days, daily, series, timestamps)
    assert len(crts) == 1
    assert crts[0].resolution == "LIVE_AT_DATA_END"

    mon_0900_ts = ny_ts(NEXT_MON.year, NEXT_MON.month, NEXT_MON.day, 9)
    k = timestamps.index(mon_0900_ts)
    assert crts[0] in live_crts_at_index(crts, k)


def test_overnight_target_touch_completes_before_next_session():
    days = [MON, TUE, WED]
    series, timestamps = _series([
        (MON, 1.10, 1.08, 1.09),
        (TUE, 1.105, 1.085, 1.095),  # bearish forms, target = 1.08
        (WED, 1.10, 1.079, 1.095),   # WED's own low touches 1.079 <= target(1.08) -- somewhere overnight
    ])
    daily = build_daily_candles(timestamps, series, days)
    crts = build_lifecycle(days, daily, series, timestamps)
    assert crts[0].resolution == "COMPLETED"

    wed_0900_ts = ny_ts(WED.year, WED.month, WED.day, 9)
    k_wed_0900 = timestamps.index(wed_0900_ts)
    # The touch (bucket's own bar index 0, carrying the override) happens at WED's open (17:00 NY TUE),
    # which is before WED's own 09:00 -- so by WED's 09:00 session the CRT must already read not-live.
    assert crts[0] not in live_crts_at_index(crts, k_wed_0900)


def test_wick_breach_of_protected_level_does_not_invalidate_only_a_close_beyond_does():
    days = [MON, TUE, WED, THU]
    series, timestamps = _series([
        (MON, 1.10, 1.08, 1.09),
        (TUE, 1.105, 1.085, 1.095),   # bearish forms, protected_level = 1.105
        (WED, 1.110, 1.09, 1.100),    # WED wicks ABOVE 1.105 (to 1.110) but closes back at 1.100 -- NOT invalidated
        (THU, 1.108, 1.095, 1.107),   # THU closes strictly above 1.105 -- NOW invalidated
    ])
    daily = build_daily_candles(timestamps, series, days)
    crts = build_lifecycle(days, daily, series, timestamps)
    crt = crts[0]
    assert crt.resolution == "INVALIDATED"
    # resolved at THU's own close index (= series length, THU being the last bucket), not WED's wick
    assert crt.resolved_at_index == len(timestamps)


def test_exact_boundary_close_does_not_invalidate_exact_boundary_touch_does_complete():
    days = [MON, TUE, WED]
    series, timestamps = _series([
        (MON, 1.10, 1.08, 1.09),
        (TUE, 1.105, 1.085, 1.095),   # bearish forms, protected_level=1.105, target=1.08
        (WED, 1.105, 1.08, 1.105),    # WED closes EXACTLY at protected_level (not invalidated) and
                                       # WED's own low is EXACTLY the target (1.08) -- an exact touch completes
    ])
    daily = build_daily_candles(timestamps, series, days)
    crts = build_lifecycle(days, daily, series, timestamps)
    # target-touch is checked before that day's own close-invalidation, so an exact-touch day
    # completes the CRT rather than ever reaching the (non-firing) exact-boundary close check.
    assert crts[0].resolution == "COMPLETED"


def test_overlapping_same_direction_crts_count_both_opposing_directions_conflict():
    days = [MON, TUE, WED, THU, FRI]
    series, timestamps = _series([
        (MON, 1.20, 1.10, 1.15),
        (TUE, 1.21, 1.11, 1.15),     # bearish #1 forms (MON/TUE): target=1.10, protected=1.21
        (WED, 1.205, 1.115, 1.16),   # vs TUE: no sweep (1.205<1.21, 1.115>1.11) -- neutral, CRT #1 persists
        (THU, 1.21, 1.12, 1.17),     # bearish #2 forms (WED/THU): sweeps WED's high(1.205), closes inside -- target=WED.low(1.115)
        (FRI, 1.205, 1.125, 1.17),   # neutral vs THU -- both CRTs persist, both bearish
    ])
    daily = build_daily_candles(timestamps, series, days)
    crts = build_lifecycle(days, daily, series, timestamps)
    assert len(crts) == 2
    assert all(c.direction == "bearish" for c in crts)

    fri_0900_ts = ny_ts(FRI.year, FRI.month, FRI.day, 9)
    k = timestamps.index(fri_0900_ts)
    bias = resolve_direction_at(crts, k)
    assert bias.direction == "bearish"
    assert bias.reason == "OK"
    assert bias.n_live_same_direction == 2


def test_opposing_direction_overlap_is_a_conflict_never_resolved():
    days = [MON, TUE, WED, THU]
    series, timestamps = _series([
        (MON, 1.20, 1.10, 1.15),
        (TUE, 1.21, 1.11, 1.15),     # bearish forms (MON/TUE): target=1.10, protected=1.21
        (WED, 1.20, 1.105, 1.15),    # vs TUE: sweeps TUE's LOW (1.11) and closes inside -- bullish forms: target=1.21, protected=1.105
        (THU, 1.195, 1.11, 1.15),    # neutral vs WED -- both CRTs persist, opposing directions
    ])
    daily = build_daily_candles(timestamps, series, days)
    crts = build_lifecycle(days, daily, series, timestamps)
    assert {c.direction for c in crts} == {"bearish", "bullish"}

    thu_0900_ts = ny_ts(THU.year, THU.month, THU.day, 9)
    k = timestamps.index(thu_0900_ts)
    bias = resolve_direction_at(crts, k)
    assert bias.direction is None
    assert bias.reason == "CRT_DIRECTION_CONFLICT"


def test_missing_daily_data_sets_tracking_gap_without_inferring_invalidation():
    days = [MON, TUE, WED, THU]
    series, timestamps = _series([
        (MON, 1.10, 1.08, 1.09),
        (TUE, 1.105, 1.085, 1.095),  # bearish forms, protected_level=1.105, target=1.08
        (WED, 1.10, 1.09, 1.095),    # placeholder -- will be corrupted below to simulate missing data
        (THU, 1.102, 1.092, 1.098),  # neutral, not invalidating, not touching
    ])
    # Corrupt WED's bucket so `build_daily_candles` cannot reconstruct it: truncate its own
    # 96-bar bucket (the 3rd of the four concatenated buckets) down to 10 bars.
    mon_tue_bars = 96 * 2
    wed_bars = series[mon_tue_bars:mon_tue_bars + 96]
    corrupted = series[:mon_tue_bars] + wed_bars[:10] + series[mon_tue_bars + 96:]
    corrupted_ts = [c.timestamp for c in corrupted]

    daily = build_daily_candles(corrupted_ts, corrupted, days)
    assert daily[2] is None  # WED's own candle could not be reconstructed

    crts = build_lifecycle(days, daily, corrupted, corrupted_ts)
    assert crts[0].tracking_gap is True
    assert crts[0].resolution == "LIVE_AT_DATA_END"  # never inferred as invalidated from a gap
