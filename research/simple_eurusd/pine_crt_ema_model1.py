"""Independent, reproducible OHLC translation of owner-supplied Pine Model #1."""

import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

PIP = 0.0001
TICK = 0.00001
COSTS = (0, 0.9, 1.3, 2, 3, 5)
SOURCE_SHA = "97e91f60c106dc72dfc11000fac91e9168d341c5da49f577915616838ef1db86"


@dataclass(frozen=True)
class Bar:
    time: datetime
    open: float
    high: float
    low: float
    close: float


@dataclass(frozen=True)
class Trade:
    entry_time: datetime
    exit_time: datetime
    side: int
    entry: float
    exit: float
    stop: float
    target: float
    reason: str
    entry_bar: int
    exit_bar: int
    ambiguous: bool

    @property
    def gross_pips(self):
        return self.side * (self.exit - self.entry) / PIP

    @property
    def risk_pips(self):
        return abs(self.entry - self.stop) / PIP

    @property
    def hours(self):
        return (self.exit_time - self.entry_time).total_seconds() / 3600


def load_bars(path):
    bars = []
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        required = {"<DATE>", "<TIME>", "<OPEN>", "<HIGH>", "<LOW>", "<CLOSE>"}
        if set(reader.fieldnames or ()) != required:
            raise ValueError(f"Unexpected CSV columns: {path}")
        for row in reader:
            candle = Bar(
                datetime.strptime(row["<DATE>"] + " " + row["<TIME>"], "%Y.%m.%d %H:%M:%S"),
                *(float(row[key]) for key in ("<OPEN>", "<HIGH>", "<LOW>", "<CLOSE>")),
            )
            if bars and candle.time <= bars[-1].time:
                raise ValueError(f"Non-increasing timestamp: {path}")
            if candle.low <= 0 or min(candle.open, candle.close) < candle.low or max(candle.open, candle.close) > candle.high:
                raise ValueError(f"Invalid OHLC: {path} {candle.time}")
            bars.append(candle)
    return bars


def ema_step(previous, close, length):
    return close if previous is None else previous + (close - previous) * (2 / (length + 1))


def crt_side(c1, c2):
    inside = c1.low < c2.close < c1.high
    bull = inside and c2.low < c1.low
    bear = inside and c2.high > c1.high
    return int(bull) - int(bear)


def h4_start(time):
    return time.replace(hour=time.hour - time.hour % 4, minute=0, second=0, microsecond=0)


def execute_bar(bar, side, pending_entry, stop, target, path_mode="tv"):
    """Return (entry fill, exit fill, exit reason, ambiguous) for one OHLC bar."""
    high_first = abs(bar.open - bar.high) <= abs(bar.open - bar.low)
    points = (bar.open, bar.high, bar.low, bar.close) if high_first else (bar.open, bar.low, bar.high, bar.close)
    entry = None
    exit_price = None
    reason = None
    ambiguous = False
    if pending_entry is None:
        entry = None  # An existing position is already live.
    for k in range(3):
        start, end = points[k], points[k + 1]
        if pending_entry is not None and entry is None:
            marketable = start <= pending_entry if side == 1 else start >= pending_entry
            crosses = min(start, end) <= pending_entry <= max(start, end)
            if marketable or crosses:
                entry = start if marketable else pending_entry
                start = entry
                if marketable and ((side == 1 and entry <= stop) or (side == -1 and entry >= stop)):
                    return entry, entry, "stop", False
        if pending_entry is not None and entry is None:
            continue
        if k == 0 and pending_entry is None:
            if side == 1 and start <= stop or side == -1 and start >= stop:
                return None, start, "stop", False
            if side == 1 and start >= target or side == -1 and start <= target:
                return None, start, "target", False
        hit_stop = min(start, end) <= stop <= max(start, end)
        hit_target = min(start, end) <= target <= max(start, end)
        if hit_stop or hit_target:
            # With valid geometry, one monotonic leg cannot cross both from inside.
            if hit_stop and hit_target:
                first = stop if abs(start - stop) <= abs(start - target) else target
            else:
                first = stop if hit_stop else target
            exit_price = first
            reason = "stop" if first == stop else "target"
            break
    if pending_entry is not None and entry is not None:
        ambiguous = bar.low <= stop and bar.high >= target
    elif pending_entry is None:
        ambiguous = bar.low <= stop and bar.high >= target
    if path_mode == "stop_first" and ambiguous and (pending_entry is None or entry is not None):
        # A conservative intrabar path chooses a reachable stop whenever both
        # protective levels lie in the same OHLC candle after entry.
        exit_price, reason = stop, "stop"
    return entry, exit_price, reason, ambiguous


def audit_data(m15, h4, m15_path, h4_path):
    h4_by_time = {b.time: b for b in h4}
    grouped = defaultdict(list)
    for b in m15:
        grouped[h4_start(b.time)].append(b)
    compared = mismatched = incomplete = 0
    examples = []
    for stamp, candle in h4_by_time.items():
        group = grouped.get(stamp, ())
        if len(group) != 16:
            incomplete += 1
            continue
        compared += 1
        aggregate = (group[0].open, max(b.high for b in group), min(b.low for b in group), group[-1].close)
        reference = (candle.open, candle.high, candle.low, candle.close)
        if any(abs(a - b) > 0.000011 for a, b in zip(aggregate, reference)):
            mismatched += 1
            if len(examples) < 5:
                examples.append(stamp.isoformat())
    return {
        "m15_count": len(m15), "h4_count": len(h4),
        "m15_first": m15[0].time.isoformat(), "m15_last": m15[-1].time.isoformat(),
        "h4_first": h4[0].time.isoformat(), "h4_last": h4[-1].time.isoformat(),
        "complete_h4_compared": compared, "h4_ohlc_mismatches": mismatched,
        "h4_incomplete_m15_groups": incomplete, "mismatch_examples": examples,
        "m15_sha256": hashlib.sha256(Path(m15_path).read_bytes()).hexdigest(),
        "h4_sha256": hashlib.sha256(Path(h4_path).read_bytes()).hexdigest(),
    }


def simulate(m15, h4, *, path_mode="tv", cap_hours=None):
    h4_index = {b.time: i for i, b in enumerate(h4)}
    ema = {length: None for length in (9, 21, 50, 200)}
    active = None
    pending = None
    position = None
    trades = []
    counts = Counter()
    last_h4 = None
    previous_close = None
    for i, bar in enumerate(m15):
        completed_on_bar = False
        for length in ema:
            ema[length] = ema_step(ema[length], bar.close, length)
        bull_stack = ema[9] > ema[21] > ema[50] > ema[200] and bar.close > ema[9]
        bear_stack = ema[9] < ema[21] < ema[50] < ema[200] and bar.close < ema[9]
        period = h4_start(bar.time)
        new_h4 = period != last_h4
        last_h4 = period

        # Broker emulator processes orders from prior closes before this close.
        if position is not None:
            if cap_hours is not None and bar.time >= position["time"] + timedelta(hours=cap_hours):
                trades.append(Trade(position["time"], bar.time, position["side"], position["entry"], bar.open,
                                    position["stop"], position["target"], "time_cap", position["bar"], i, False))
                position = None
                active = pending = None
                counts["time_cap_exits"] += 1
                completed_on_bar = True
            else:
                _, exit_price, reason, ambiguous = execute_bar(bar, position["side"], None, position["stop"], position["target"], path_mode)
                if exit_price is not None:
                    trades.append(Trade(position["time"], bar.time, position["side"], position["entry"], exit_price,
                                        position["stop"], position["target"], reason, position["bar"], i, ambiguous))
                    position = None
                    active = pending = None
                    counts["bracket_exits"] += 1
                    completed_on_bar = True
        elif pending is not None:
            fill, exit_price, reason, ambiguous = execute_bar(bar, pending["side"], pending["entry"], pending["stop"], pending["target"], path_mode)
            if fill is not None:
                counts["limit_fills"] += 1
                position = {"time": bar.time, "bar": i, "side": pending["side"], "entry": fill,
                            "stop": pending["stop"], "target": pending["target"]}
                pending = None
                active = None
                if exit_price is not None:
                    trades.append(Trade(bar.time, bar.time, position["side"], fill, exit_price, position["stop"],
                                        position["target"], reason, i, i, ambiguous))
                    position = None
                    counts["same_bar_exits"] += 1
                    completed_on_bar = True

        # A completed trade and fill clear Pine setup state at this close.
        if position is None and pending is None and not completed_on_bar and new_h4 and period in h4_index:
            h = h4_index[period]
            if h >= 2:
                side = crt_side(h4[h - 2], h4[h - 1])
                if side:
                    c1, c2 = h4[h - 2], h4[h - 1]
                    active = {"side": side, "bar": i, "sweep": c2.low if side == 1 else c2.high,
                              "stop": c2.low - TICK if side == 1 else c2.high + TICK,
                              "target": c1.high if side == 1 else c1.low,
                              "opposing": None}
                    counts["crt_activations"] += 1

        if active is not None and pending is None and position is None:
            side = active["side"]
            if side == 1 and bar.close < bar.open or side == -1 and bar.close > bar.open:
                active["opposing"] = (bar.high, bar.low, i)
            opposing = active["opposing"]
            directional = bar.close > bar.open if side == 1 else bar.close < bar.open
            stack = bull_stack if side == 1 else bear_stack
            if opposing and opposing[2] < i and directional and stack and previous_close is not None:
                edge = opposing[0] if side == 1 else opposing[1]
                displaced = bar.close > edge and previous_close <= edge if side == 1 else bar.close < edge and previous_close >= edge
                if displaced:
                    valid = active["stop"] < edge < active["target"] if side == 1 else active["target"] < edge < active["stop"]
                    if valid:
                        pending = {"side": side, "entry": edge, "stop": active["stop"], "target": active["target"], "bar": i}
                        counts["limit_submissions"] += 1
                    else:
                        counts["invalid_geometry_signals"] += 1

        if active is not None and position is None:
            side = active["side"]
            if pending is None:
                invalid = (i - active["bar"] > 64 or
                           (i > active["bar"] and (bar.low < active["sweep"] if side == 1 else bar.high > active["sweep"])) or
                           (bar.high >= active["target"] if side == 1 else bar.low <= active["target"]))
                if invalid:
                    counts["setup_failures"] += 1
                    active = None
            else:
                invalid = (i - pending["bar"] > 20 or not (bull_stack if side == 1 else bear_stack) or
                           (bar.low < active["sweep"] if side == 1 else bar.high > active["sweep"]) or
                           (i > pending["bar"] and (bar.high >= active["target"] if side == 1 else bar.low <= active["target"])))
                if invalid:
                    counts["limit_cancellations"] += 1
                    pending = active = None
        previous_close = bar.close
    counts["pending_at_end"] = int(pending is not None)
    counts["open_at_end"] = int(position is not None)
    return trades, dict(counts)


def summary(trades, cost):
    if not trades:
        return {"count": 0}
    values = [t.gross_pips - cost for t in trades]
    rvalues = [value / t.risk_pips for value, t in zip(values, trades)]
    mean = sum(values) / len(values)
    variance = sum((x - mean) ** 2 for x in values) / (len(values) - 1) if len(values) > 1 else 0
    half_width = 1.96 * math.sqrt(variance / len(values))
    return {"count": len(values), "net_pips": round(sum(values), 2), "net_R": round(sum(rvalues), 2),
            "expectancy_pips": round(mean, 3), "expectancy_R": round(sum(rvalues) / len(values), 3),
            "ci95_mean_pips": [round(mean - half_width, 3), round(mean + half_width, 3)],
            "win_rate": round(sum(x > 0 for x in values) / len(values), 3),
            "over_24h_count": sum(t.hours > 24 for t in trades),
            "over_24h_fraction": round(sum(t.hours > 24 for t in trades) / len(trades), 3),
            "median_hours": round(sorted(t.hours for t in trades)[len(trades) // 2], 2),
            "ambiguous_trades": sum(t.ambiguous for t in trades)}


def split_name(time):
    return "train" if time < datetime(2015, 1, 1) else "validation" if time < datetime(2021, 1, 1) else "test"


def result(trades, counts):
    splits = {name: [t for t in trades if split_name(t.entry_time) == name] for name in ("train", "validation", "test")}
    return {
        "counts": counts,
        "splits": {name: {str(cost): summary(items, cost) for cost in COSTS} for name, items in splits.items()},
        "all": {str(cost): summary(trades, cost) for cost in COSTS},
        "annual": {str(year): summary([t for t in trades if t.entry_time.year == year], 1.3)
                   for year in sorted({t.entry_time.year for t in trades})},
        "exit_reasons": dict(Counter(t.reason for t in trades)),
    }


DATA_M15 = "D:/Josué/Desktop/data/EURUSD_M15_200305042100_202611122345.csv"
DATA_H4 = "D:/Josué/Desktop/data/EURUSD_H4_200305050000_202611122000.csv"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--m15", default=DATA_M15)
    parser.add_argument("--h4", default=DATA_H4)
    parser.add_argument("--output", default="research/simple_eurusd/pine_crt_ema_model1_results.json")
    args = parser.parse_args()
    source = Path(__file__).with_name("pine_crt_ema_model1_reference.pine")
    if hashlib.sha256(source.read_bytes()).hexdigest() != SOURCE_SHA:
        raise ValueError("Owner Pine source SHA-256 differs from the frozen specification")
    m15, h4 = load_bars(args.m15), load_bars(args.h4)
    outputs = {}
    for name, mode, cap in (("primary_tv_path", "tv", None), ("primary_stop_first", "stop_first", None),
                            ("time_cap_24h_tv_path", "tv", 24)):
        outputs[name] = result(*simulate(m15, h4, path_mode=mode, cap_hours=cap))
    report = {"source_sha256": SOURCE_SHA, "data_audit": audit_data(m15, h4, args.m15, args.h4), "results": outputs}
    Path(args.output).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({name: value["all"]["1.3"] for name, value in outputs.items()}, indent=2))


if __name__ == "__main__":
    main()
