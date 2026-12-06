"""Frozen Q3/SSMT exploratory experiment; see Q3_SSMT_SPEC.md."""

import argparse
import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

import pandas as pd


SPEC_SHA256 = "49b1c96991ee288c52c2682d2578eb33d584db1eaed13ae665c3d072b5d37ca1"
COSTS = (0, 0.9, 1.3, 2, 3, 5)
NY = ZoneInfo("America/New_York")


def classify(q1, q2, prior_ranges):
    opening, closing, high, low = q1
    _, close2, high2, low2 = q2
    if high <= low or high2 <= low2:
        return None
    swept_high, swept_low = high2 > high, low2 < low
    if swept_high and swept_low:
        return None
    if (swept_high or swept_low) and low < close2 < high:
        return ("AMDX", -1 if swept_high else 1)
    if (not swept_high and not swept_low and high2 < high and low2 > low
            and len(prior_ranges) == 20 and high - low > median(prior_ranges)
            and abs(closing - opening) >= (high - low) / 2 and closing != opening):
        return ("XAMD", -1 if closing > opening else 1)
    return None


def divergence(e, g, e_ref, g_ref, direction):
    if direction < 0:
        return e[2] > e_ref[2] and g[2] <= g_ref[2] and e[1] < e_ref[2]
    return e[3] < e_ref[3] and g[3] >= g_ref[3] and e[1] > e_ref[3]


def settle(direction, entry, stop, target, bars, time_open):
    for opening, high, low, _ in bars:
        if direction > 0:
            if opening <= stop:
                return opening, "gap_stop"
            if opening >= target:
                return target, "target"
            if low <= stop:
                return stop, "stop"
            if high >= target:
                return target, "target"
        else:
            if opening >= stop:
                return opening, "gap_stop"
            if opening <= target:
                return target, "target"
            if high >= stop:
                return stop, "stop"
            if low <= target:
                return target, "target"
    return time_open, "time"


def sha(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load(path):
    frame = pd.read_csv(path, sep="\t")
    stamps = pd.to_datetime(frame["<DATE>"] + " " + frame["<TIME>"], format="%Y.%m.%d %H:%M:%S", utc=True)
    if stamps.duplicated().any() or not stamps.is_monotonic_increasing:
        raise ValueError(f"duplicate or unordered timestamps: {path}")
    for field in ("<OPEN>", "<HIGH>", "<LOW>", "<CLOSE>"):
        if frame[field].isna().any():
            raise ValueError(f"missing {field}: {path}")
    if ((frame["<HIGH>"] < frame[["<OPEN>", "<CLOSE>", "<LOW>"]].max(axis=1)) |
            (frame["<LOW>"] > frame[["<OPEN>", "<CLOSE>", "<HIGH>"]].min(axis=1))).any():
        raise ValueError(f"invalid OHLC: {path}")
    frame.index = stamps
    return frame[["<OPEN>", "<HIGH>", "<LOW>", "<CLOSE>"]]


def quarter(rows):
    return (rows[0][0], rows[-1][3], max(r[1] for r in rows), min(r[2] for r in rows))


def signal_at(e, g, ref_e, ref_g, direction):
    current_e = (e[0][0], e[-1][3], max(x[1] for x in e), min(x[2] for x in e))
    current_g = (g[0][0], g[-1][3], max(x[1] for x in g), min(x[2] for x in g))
    return (divergence(current_e, current_g, ref_e, ref_g, direction)
            and not divergence(current_e, current_g, ref_e, ref_g, -direction))


def period(stamp):
    if stamp < "2016-01-01":
        return "train"
    if stamp < "2022-01-01":
        return "validation"
    return "test"


def evaluate(eur, gbp):
    common = eur.index.intersection(gbp.index)
    eur, gbp = eur.loc[common], gbp.loc[common]
    local = common.tz_convert(NY)
    days = defaultdict(dict)
    for timestamp, clock, ev, gv in zip(common, local, eur.itertuples(index=False, name=None), gbp.itertuples(index=False, name=None)):
        days[clock.date()][clock.hour * 60 + clock.minute] = (timestamp, ev, gv)
    ordered = sorted(days)
    q1_ranges = []
    trades = []
    skips = defaultdict(int)
    last_exit = {}
    for pos in range(1, len(ordered)):
        day, prior = ordered[pos], ordered[pos - 1]
        now, yesterday = days[day], days[prior]
        if (day - prior).days != 1 or day.weekday() >= 5:
            continue
        q1_minutes = range(18 * 60, 24 * 60, 15)
        q2_minutes = range(0, 6 * 60, 15)
        d3_minutes = range(6 * 60, 12 * 60, 15)
        s2_minutes = range(7 * 60 + 30, 9 * 60, 15)
        s3_minutes = range(9 * 60, 10 * 60 + 30, 15)
        required = list(q1_minutes)
        if any(m not in yesterday for m in required):
            skips["missing_daily_q1"] += 1
            continue
        q1e = quarter([yesterday[m][1] for m in q1_minutes])
        q1_ranges.append(q1e[2] - q1e[3])
        if any(m not in now for m in list(q2_minutes) + list(d3_minutes) + [16 * 60 + 45]):
            skips["missing_current_day"] += 1
            continue
        q2e = quarter([now[m][1] for m in q2_minutes])
        q2g = quarter([now[m][2] for m in q2_minutes])
        profile = classify(q1e, q2e, q1_ranges[-21:-1])
        if profile is None:
            skips["unclassified"] += 1
            continue
        label, direction = profile
        daily_open, session_open = now[0][1][0], now[6 * 60][1][0]
        s2e = quarter([now[m][1] for m in s2_minutes])
        s2g = quarter([now[m][2] for m in s2_minutes])
        daily_armed = False
        session_event_seen = False
        done = set()
        for i, minute in enumerate(d3_minutes):
            ev, gv = now[minute][1:]
            daily = signal_at([now[m][1] for m in d3_minutes[:i + 1]],
                              [now[m][2] for m in d3_minutes[:i + 1]], q2e, q2g, direction)
            daily_armed |= daily
            true_open_ok = direction * (ev[3] - daily_open) > 0
            if daily and true_open_ok and "daily" not in done:
                candidate = ("daily", minute)
            else:
                candidate = None
            if minute in s3_minutes and not session_event_seen:
                session_prefix = [m for m in s3_minutes if m <= minute]
                session_event_seen = signal_at([now[m][1] for m in session_prefix],
                                               [now[m][2] for m in session_prefix], s2e, s2g, direction)
                candidates = ([("intersection", minute)] if session_event_seen and daily_armed
                              and true_open_ok and direction * (ev[3] - session_open) > 0 else [])
            else:
                candidates = []
            if candidate:
                candidates.append(candidate)
            for rule, signal_minute in candidates:
                done.add(rule)
                entry_minute = signal_minute + 15
                if entry_minute not in now or entry_minute > (630 if rule == "intersection" else 720):
                    skips[f"{rule}_missing_entry"] += 1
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
                fill, cause = settle(direction, entry, stop, target, monitoring, now[16 * 60 + 45][1][0])
                gross = direction * (fill - entry) * 10000
                trades.append({"rule": rule, "profile": label, "date": day.isoformat(),
                               "entry": entry_time.isoformat(), "exit_limit": exit_time.isoformat(),
                               "direction": direction, "gross_pips": gross, "risk_pips": risk * 10000,
                               "exit_reason": cause, "regime": "high" if q1e[2] - q1e[3] > median(q1_ranges[-21:-1]) else "low"})
                last_exit[rule] = exit_time
    return trades, dict(skips), len(common)


def interval(values, coverage=0.95):
    if len(values) < 2:
        return None
    rng = random.Random(20261205)
    n = len(values)
    length = max(1, min(20, n // 3))
    estimates = []
    for _ in range(600):
        sample = []
        while len(sample) < n:
            start = rng.randrange(n)
            sample.extend(values[(start + j) % n] for j in range(length))
        estimates.append(sum(sample[:n]) / n)
    estimates.sort()
    tail = (1 - coverage) / 2
    return [round(estimates[int(tail * (len(estimates) - 1))], 4),
            round(estimates[int((1 - tail) * (len(estimates) - 1))], 4)]


def summarize(trades):
    result = {}
    for rule in ("intersection", "daily"):
        result[rule] = {}
        for profile in ("AMDX", "XAMD", "pooled"):
            result[rule][profile] = {}
            selected = [t for t in trades if t["rule"] == rule and (t["profile"] == profile or profile == "pooled")]
            for split in ("train", "validation", "test"):
                rows = [t for t in selected if period(t["date"]) == split]
                by_cost = {}
                for cost in COSTS:
                    vals = [t["gross_pips"] - cost for t in rows]
                    by_cost[str(cost)] = {"trades": len(rows), "net_pips": round(sum(vals), 4),
                                          "net_r": round(sum(v / t["risk_pips"] for v, t in zip(vals, rows)), 4),
                                          "mean_pips": round(sum(vals) / len(vals), 4) if vals else None}
                base = [t["gross_pips"] - 1.3 for t in rows]
                result[rule][profile][split] = {"cost_sensitivity": by_cost,
                    "mean_95_ci_pips": interval(base),
                    "mean_98_75_ci_pips": interval(base, 0.9875) if split == "test" else None,
                    "yearly": {str(y): {"trades": sum(t["date"][:4] == str(y) for t in rows),
                                        "net_pips": round(sum(t["gross_pips"] - 1.3 for t in rows if t["date"][:4] == str(y)), 4)}
                               for y in sorted({int(t["date"][:4]) for t in rows})},
                    "regimes": {regime: {"trades": sum(t["regime"] == regime for t in rows),
                                         "net_pips": round(sum(t["gross_pips"] - 1.3 for t in rows if t["regime"] == regime), 4)}
                                for regime in ("high", "low")}}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    spec = Path(__file__).with_name("Q3_SSMT_SPEC.md")
    if sha(spec) != SPEC_SHA256:
        raise ValueError("frozen specification hash changed")
    paths = {symbol: next(args.data_dir.glob(f"{symbol}_M15_*.csv")) for symbol in ("EURUSD", "GBPUSD")}
    frames = {symbol: load(path) for symbol, path in paths.items()}
    counts = {symbol: len(frame) for symbol, frame in frames.items()}
    trades, skips, aligned = evaluate(frames["EURUSD"], frames["GBPUSD"])
    dates = {rule: {t["date"] for t in trades if t["rule"] == rule} for rule in ("daily", "intersection")}
    payload = {"spec_sha256": SPEC_SHA256, "data_sha256": {k: sha(v) for k, v in paths.items()},
               "source_rows": counts, "aligned_rows": aligned, "timezone": "UTC inferred, not source-confirmed",
               "costs_pips": COSTS, "financing_pips": 0, "skips": skips,
               "overlap": {"same_day_both": len(dates["daily"] & dates["intersection"]),
                           "intersection_days": len(dates["intersection"]), "daily_days": len(dates["daily"])},
               "results": summarize(trades), "trades": trades}
    args.output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(trades)} trades to {args.output}")


if __name__ == "__main__":
    main()
