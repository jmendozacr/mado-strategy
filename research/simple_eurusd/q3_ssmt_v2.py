"""Post hoc source-aligned correction to the frozen Q3/SSMT experiment."""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

from research.simple_eurusd import q3_ssmt as v1


SPEC_SHA256 = "06e3ad9fa1aa77b52e10654341a6f474dac67c0169dbfcb5c47bd4dea7e52824"


def premium_filter(direction, close, *opens):
    return all(direction * (close - opening) < 0 for opening in opens)


def delayed_entry(signal_minute, available, cutoff):
    close_minute = signal_minute + 15
    fill_minute = close_minute + 15
    if close_minute in available and fill_minute in available and fill_minute <= cutoff:
        return fill_minute
    return None


def evaluate(eur, gbp):
    common = eur.index.intersection(gbp.index)
    eur, gbp = eur.loc[common], gbp.loc[common]
    local = common.tz_convert(v1.NY)
    days = defaultdict(dict)
    for timestamp, clock, ev, gv in zip(common, local, eur.itertuples(index=False, name=None), gbp.itertuples(index=False, name=None)):
        days[clock.date()][clock.hour * 60 + clock.minute] = (timestamp, ev, gv)
    ordered = sorted(days)
    prior_q1_ranges = []
    trades = []
    skips = defaultdict(int)
    last_exit = {}
    q1_minutes = range(18 * 60, 24 * 60, 15)
    q2_minutes = range(0, 6 * 60, 15)
    d3_minutes = range(6 * 60, 12 * 60, 15)
    s2_minutes = range(7 * 60 + 30, 9 * 60, 15)
    s3_minutes = range(9 * 60, 10 * 60 + 30, 15)
    for pos in range(1, len(ordered)):
        day, prior = ordered[pos], ordered[pos - 1]
        now, yesterday = days[day], days[prior]
        if (day - prior).days != 1 or day.weekday() >= 5:
            continue
        if any(m not in yesterday for m in q1_minutes):
            skips["missing_daily_q1"] += 1
            continue
        q1e = v1.quarter([yesterday[m][1] for m in q1_minutes])
        prior_q1_ranges.append(q1e[2] - q1e[3])
        if any(m not in now for m in list(q2_minutes) + list(d3_minutes) + [16 * 60 + 45]):
            skips["missing_current_day"] += 1
            continue
        q2e = v1.quarter([now[m][1] for m in q2_minutes])
        q2g = v1.quarter([now[m][2] for m in q2_minutes])
        profile = v1.classify(q1e, q2e, prior_q1_ranges[-21:-1])
        if profile is None:
            skips["unclassified"] += 1
            continue
        label, direction = profile
        daily_open = now[0][1][0]
        session_open = now[7 * 60 + 30][1][0]
        s2e = v1.quarter([now[m][1] for m in s2_minutes])
        s2g = v1.quarter([now[m][2] for m in s2_minutes])
        daily_armed = False
        daily_event_seen = False
        session_event_seen = False
        for i, minute in enumerate(d3_minutes):
            ev = now[minute][1]
            candidates = []
            if not daily_event_seen:
                daily_event_seen = v1.signal_at([now[m][1] for m in d3_minutes[:i + 1]],
                                                [now[m][2] for m in d3_minutes[:i + 1]], q2e, q2g, direction)
                if daily_event_seen:
                    daily_armed = True
                    if premium_filter(direction, ev[3], daily_open):
                        candidates.append(("daily", minute))
                    else:
                        skips["daily_true_open_filter"] += 1
            if minute in s3_minutes and not session_event_seen:
                session_prefix = [m for m in s3_minutes if m <= minute]
                session_event_seen = v1.signal_at([now[m][1] for m in session_prefix],
                                                  [now[m][2] for m in session_prefix], s2e, s2g, direction)
                if session_event_seen:
                    if daily_armed and premium_filter(direction, ev[3], daily_open, session_open):
                        candidates.append(("intersection", minute))
                    else:
                        skips["intersection_filter_or_arm"] += 1
            for rule, signal_minute in candidates:
                entry_minute = delayed_entry(signal_minute, now, 630 if rule == "intersection" else 720)
                if entry_minute is None:
                    skips[f"{rule}_missing_or_late_entry"] += 1
                    continue
                entry_time, entry_bar = now[entry_minute][0:2]
                entry = entry_bar[0]
                stop = (ev[2] - 0.0001) if direction > 0 else (ev[1] + 0.0001)
                risk = direction * (entry - stop)
                if risk <= 0 or (rule in last_exit and entry_time <= last_exit[rule]):
                    skips[f"{rule}_invalid_entry"] += 1
                    continue
                exit_time = now[16 * 60 + 45][0]
                if exit_time <= entry_time or (exit_time - entry_time).total_seconds() > 86400:
                    skips[f"{rule}_invalid_time_exit"] += 1
                    continue
                target = entry + direction * 3 * risk
                monitoring = [now[m][1] for m in range(entry_minute, 16 * 60 + 45, 15)]
                if len(monitoring) != (16 * 60 + 45 - entry_minute) // 15:
                    skips[f"{rule}_missing_monitoring"] += 1
                    continue
                fill, cause = v1.settle(direction, entry, stop, target, monitoring,
                                        now[16 * 60 + 45][1][0])
                trades.append({"rule": rule, "profile": label, "date": day.isoformat(),
                               "signal": now[signal_minute][0].isoformat(), "entry": entry_time.isoformat(),
                               "exit_limit": exit_time.isoformat(), "direction": direction,
                               "gross_pips": direction * (fill - entry) * 10000,
                               "risk_pips": risk * 10000, "exit_reason": cause,
                               "regime": "high" if q1e[2] - q1e[3] > median(prior_q1_ranges[-21:-1]) else "low"})
                last_exit[rule] = exit_time
    return trades, dict(skips), len(common)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    spec = Path(__file__).with_name("Q3_SSMT_V2_SPEC.md")
    if v1.sha(spec) != SPEC_SHA256:
        raise ValueError("V2 specification hash changed")
    v1_spec = spec.with_name("Q3_SSMT_SPEC.md")
    if v1.sha(v1_spec) != v1.SPEC_SHA256:
        raise ValueError("V1 specification hash changed")
    paths = {symbol: next(args.data_dir.glob(f"{symbol}_M15_*.csv")) for symbol in ("EURUSD", "GBPUSD")}
    frames = {symbol: v1.load(path) for symbol, path in paths.items()}
    trades, skips, aligned = evaluate(frames["EURUSD"], frames["GBPUSD"])
    original = json.loads(spec.with_name("q3_ssmt_results.json").read_text(encoding="utf-8"))
    v1_dates = {rule: {t["date"] for t in original["trades"] if t["rule"] == rule}
                for rule in ("daily", "intersection")}
    v2_dates = {rule: {t["date"] for t in trades if t["rule"] == rule}
                for rule in ("daily", "intersection")}
    payload = {"version": 2, "post_hoc": True, "spec_sha256": SPEC_SHA256,
               "v1_spec_sha256": v1.SPEC_SHA256,
               "v1_results_sha256": v1.sha(spec.with_name("q3_ssmt_results.json")),
               "data_sha256": {k: v1.sha(path) for k, path in paths.items()},
               "source_rows": {k: len(frame) for k, frame in frames.items()},
               "aligned_rows": aligned, "timezone": "UTC inferred, not source-confirmed",
               "costs_pips": v1.COSTS, "financing_pips": 0, "skips": skips,
               "overlap": {"v2_same_day_both": len(v2_dates["daily"] & v2_dates["intersection"]),
                           "v2_intersection_days": len(v2_dates["intersection"]),
                           "v2_daily_days": len(v2_dates["daily"]),
                           "v1_v2_intersection_same_day": len(v1_dates["intersection"] & v2_dates["intersection"]),
                           "v1_v2_daily_same_day": len(v1_dates["daily"] & v2_dates["daily"])},
               "results": v1.summarize(trades), "trades": trades}
    args.output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(trades)} V2 trades to {args.output}")


if __name__ == "__main__":
    main()
