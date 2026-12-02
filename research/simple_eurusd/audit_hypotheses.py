"""Exploratory EUR/USD OHLC hypotheses from the local data audit."""

import argparse
import hashlib
import json
import random
from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from research.simple_eurusd.experiment import Bar, Costs, load_bars, trades as daily_trades


PIP = 10000
SPLITS = {"train": (2003, 2015), "validation": (2016, 2021), "test": (2022, 2026)}
COSTS = (0.9, 1.3, 2.0)


@dataclass(frozen=True)
class Trade:
    rule: str
    entry: datetime
    exit: datetime
    direction: int
    entry_price: float
    exit_price: float
    reason: str
    gross_pips: float


def settle(bars: list[Bar], entry_index: int, direction: int, stop: float,
           target: float, last_index: int, rule: str,
           standing_orders_at_cutoff: bool = False) -> Trade | None:
    if not 0 <= entry_index <= last_index < len(bars):
        return None
    entry = bars[entry_index]
    if direction not in (-1, 1) or direction * (stop - entry.open) >= 0 or direction * (target - entry.open) <= 0:
        return None
    for index in range(entry_index, last_index + 1):
        candle = bars[index]
        stop_hit = candle.low <= stop if direction == 1 else candle.high >= stop
        target_hit = candle.high >= target if direction == 1 else candle.low <= target
        if stop_hit:
            # An adverse gap cannot fill at a better stop price than the open.
            price = min(stop, candle.open) if direction == 1 else max(stop, candle.open)
            reason = "stop"
        elif target_hit:
            price, reason = target, "target"
        else:
            continue
        return Trade(rule, entry.time, candle.time, direction, entry.open, price,
                     reason, direction * (price - entry.open) * PIP)
    if last_index + 1 >= len(bars):
        return None
    exit_bar = bars[last_index + 1]
    if standing_orders_at_cutoff and ((direction == 1 and exit_bar.open <= stop) or (direction == -1 and exit_bar.open >= stop)):
        price, reason = exit_bar.open, "stop"
    elif standing_orders_at_cutoff and ((direction == 1 and exit_bar.open >= target) or (direction == -1 and exit_bar.open <= target)):
        price, reason = target, "target"
    else:
        price, reason = exit_bar.open, "time"
    return Trade(rule, entry.time, exit_bar.time, direction, entry.open, price,
                 reason, direction * (price - entry.open) * PIP)


def by_day(bars: list[Bar]) -> dict[date, list[int]]:
    result = defaultdict(list)
    for index, candle in enumerate(bars):
        result[candle.time.date()].append(index)
    return result


def h1_trades(m15: list[Bar]) -> list[Trade]:
    days = by_day(m15)
    result = []
    for day, indexes in days.items():
        asian = [m15[i] for i in days.get(day - timedelta(days=1), []) if m15[i].time.hour >= 20]
        if not asian:
            continue
        high, low = max(b.high for b in asian), min(b.low for b in asian)
        width = high - low
        if width <= 0:
            continue
        other_low = other_high = False
        for index in indexes:
            bar = m15[index]
            if bar.time.hour >= 7:
                break
            other_low |= bar.low < low - 0.0005
            other_high |= bar.high > high + 0.0005
            direction = 1 if bar.close > high + 0.0005 else -1 if bar.close < low - 0.0005 else 0
            if not direction:
                continue
            if (direction == 1 and other_low) or (direction == -1 and other_high):
                break
            if index + 1 >= len(m15) or m15[index + 1].time.date() != day or m15[index + 1].time - bar.time != timedelta(minutes=15):
                break
            entry = m15[index + 1].open
            stop = bar.low if direction == 1 else bar.high
            if abs(entry - stop) <= 2 * width:
                trade = settle(m15, index + 1, direction, stop, entry + direction * width,
                               indexes[-1], "H1")
                if trade:
                    result.append(trade)
            break
    return result


def h2_trades(daily: list[Bar], h4: list[Bar], cutoff: str = "weekly") -> list[Trade]:
    if cutoff not in ("daily", "weekly"):
        raise ValueError("H2 cutoff must be daily or weekly")
    days = by_day(h4)
    weekdays = [bar for bar in daily if bar.time.weekday() < 5]
    weekday_dates = [bar.time.date() for bar in weekdays]
    result = []
    for day, indexes in days.items():
        if day.weekday() >= 5 or h4[indexes[0]].time.hour != 0:
            continue
        position = bisect_left(weekday_dates, day) - 1
        if position < 0:
            continue
        signal = h4[indexes[0]]
        if indexes[0] + 1 >= len(h4) or h4[indexes[0] + 1].time.date() != day or h4[indexes[0] + 1].time.hour != 4:
            continue
        entry_index = indexes[0] + 1
        if result and h4[entry_index].time < result[-1].exit:
            continue
        if cutoff == "weekly":
            friday = day + timedelta(days=4 - day.weekday())
            friday_indexes = days.get(friday)
            if not friday_indexes:
                continue
            last_index = friday_indexes[-1]
        else:
            last_index = indexes[-1]
        reference = weekdays[position]
        direction = -1 if signal.close > reference.high else 1 if signal.close < reference.low else 0
        if not direction:
            continue
        stop = signal.high + 0.0005 if direction == -1 else signal.low - 0.0005
        target = reference.low if direction == -1 else reference.high
        trade = settle(h4, entry_index, direction, stop, target, last_index,
                       "H2" if cutoff == "weekly" else "H2_daily", cutoff == "weekly")
        if trade:
            result.append(trade)
    return result


def h3_frequency(m15: list[Bar]) -> list[tuple[date, bool]]:
    days = by_day(m15)
    result = []
    for sunday, indexes in days.items():
        if sunday.weekday() != 6 or m15[indexes[0]].time.hour not in (21, 22):
            continue
        opening = m15[indexes[0]].open
        closing = m15[indexes[-1]].close
        if closing == opening:
            continue
        week = [m15[i] for offset in range(1, 5) for i in days.get(sunday + timedelta(days=offset), [])]
        if not week:
            continue
        revisited = any(bar.high >= opening for bar in week) if closing < opening else any(bar.low <= opening for bar in week)
        result.append((sunday, revisited))
    return result


def h4_trades(daily: list[Bar], m15: list[Bar]) -> list[Trade]:
    days = by_day(m15)
    daily_dates = [bar.time.date() for bar in daily]
    result = []
    for day, indexes in days.items():
        position = bisect_left(daily_dates, day)
        if position < 5:
            continue
        prior = daily[position - 5:position]
        high, low = max(bar.high for bar in prior), min(bar.low for bar in prior)
        for index in indexes:
            signal = m15[index]
            if signal.time.hour >= 6:
                break
            short = signal.high > high and signal.close < high
            long = signal.low < low and signal.close > low
            if not short and not long:
                continue
            if short and long:
                break
            if index + 1 >= len(m15) or m15[index + 1].time.date() != day or m15[index + 1].time - signal.time != timedelta(minutes=15):
                break
            direction = 1 if long else -1
            stop = signal.low - 0.0005 if long else signal.high + 0.0005
            target = high if long else low
            trade = settle(m15, index + 1, direction, stop, target, indexes[-1], "H4")
            if trade:
                result.append(trade)
            break
    return result


def h5_trades(m15: list[Bar]) -> list[Trade]:
    days = by_day(m15)
    result = []
    for sunday, indexes in days.items():
        if sunday.weekday() != 6 or len(indexes) < 2 or m15[indexes[0]].time.hour not in (21, 22):
            continue
        friday = days.get(sunday - timedelta(days=2))
        if not friday:
            continue
        first = m15[indexes[0]]
        second_index = indexes[1]
        if m15[second_index].time - first.time != timedelta(minutes=15):
            continue
        target = m15[friday[-1]].close
        gap = (first.open - target) * PIP
        if abs(gap) <= 10:
            continue
        direction = -1 if gap > 0 else 1
        if first.low <= target <= first.high:
            continue
        stop = first.high + 0.0005 if direction == -1 else first.low - 0.0005
        wednesday = sunday + timedelta(days=3)
        cutoff = days.get(wednesday)
        if not cutoff:
            continue
        trade = settle(m15, second_index, direction, stop, target, cutoff[-1], "H5")
        if trade:
            result.append(trade)
    return result


def financing(trade: Trade) -> float:
    return (trade.exit.date() - trade.entry.date()).days * (0.2 if trade.direction > 0 else 0.3)


def metrics(sample: list[Trade], roundtrip: float, uncertainty: bool = False,
            adjusted: bool = False) -> dict:
    if not sample:
        return {"trades": 0}
    values = [trade.gross_pips - roundtrip - financing(trade) for trade in sample]
    running = peak = drawdown = 0.0
    for value in values:
        running += value
        peak = max(peak, running)
        drawdown = max(drawdown, peak - running)
    result = {
        "trades": len(sample),
        "first_entry": sample[0].entry.date().isoformat(),
        "last_exit": sample[-1].exit.date().isoformat(),
        "gross_pips": round(sum(t.gross_pips for t in sample), 2),
        "roundtrip_pips": roundtrip,
        "financing_pips": round(sum(financing(t) for t in sample), 2),
        "net_pips": round(sum(values), 2),
        "mean_net_pips": round(sum(values) / len(values), 4),
        "win_rate": round(sum(value > 0 for value in values) / len(values), 4),
        "max_drawdown_pips": round(drawdown, 2),
        "exits": {reason: sum(t.reason == reason for t in sample) for reason in ("stop", "target", "time")},
    }
    if uncertainty:
        rng = random.Random(20261202)
        size = len(values)
        block = min(20, size)
        averages = []
        resamples = 5000 if adjusted else 500
        for _ in range(resamples):
            resample = []
            while len(resample) < size:
                start = rng.randrange(size)
                resample.extend(values[(start + offset) % size] for offset in range(block))
            averages.append(sum(resample[:size]) / size)
        averages.sort()
        result["mean_net_pips_block_bootstrap_95pct"] = [
            round(averages[int(0.025 * resamples)], 4),
            round(averages[int(0.975 * resamples) - 1], 4),
        ]
        if adjusted:
            result["mean_net_pips_block_bootstrap_99_17pct"] = [
                round(averages[int((0.05 / 6 / 2) * resamples)], 4),
                round(averages[int((1 - 0.05 / 6 / 2) * resamples) - 1], 4),
            ]
    return result


def regime_map(daily: list[Bar]) -> dict[date, str]:
    result = {}
    closes = [bar.close for bar in daily]
    for i in range(200, len(daily)):
        today = sum(closes[i - 199:i + 1]) / 200
        yesterday = sum(closes[i - 200:i]) / 200
        slope = today - yesterday
        result[daily[i].time.date()] = "up" if slope > 0.0003 else "down" if slope < -0.0003 else "range"
    return result


def report(trade_sets: dict[str, list[Trade]], weekly: list[tuple[date, bool]], daily: list[Bar]) -> dict:
    regimes = regime_map(daily)
    daily_dates = [bar.time.date() for bar in daily]
    output = {}
    for name, all_trades in trade_sets.items():
        result = {}
        for cost in COSTS:
            periods = {}
            for period, (start, end) in SPLITS.items():
                sample = [t for t in all_trades if start <= t.entry.year <= end and t.exit.year <= end]
                adjusted = (name != "H2_daily" and period == "test" and cost == 1.3)
                periods[period] = metrics(sample, cost, True, adjusted)
            result[str(cost)] = periods
        yearly = {str(year): metrics([t for t in all_trades if t.entry.year == year and t.exit.year == year], 1.3)
                  for year in range(2003, 2027)}
        by_regime = defaultdict(list)
        for trade in all_trades:
            pos = bisect_left(daily_dates, trade.entry.date()) - 1
            if pos >= 0:
                by_regime[regimes.get(daily_dates[pos], "warmup")].append(trade)
        result["yearly_base"] = yearly
        result["regime_base"] = {key: metrics(group, 1.3) for key, group in by_regime.items()}
        output[name] = result
    weeks = len(weekly)
    revisits = sum(hit for _, hit in weekly)
    # Wilson score interval for a binomial proportion (descriptive, not a trade edge).
    p = revisits / weeks if weeks else 0
    z = 1.96
    center = (p + z * z / (2 * weeks)) / (1 + z * z / weeks) if weeks else 0
    half = z * ((p * (1 - p) / weeks + z * z / (4 * weeks * weeks)) ** 0.5) / (1 + z * z / weeks) if weeks else 0
    h3_regimes = defaultdict(lambda: {"weeks": 0, "revisited": 0})
    for sunday, hit in weekly:
        pos = bisect_left(daily_dates, sunday) - 1
        label = regimes.get(daily_dates[pos], "warmup") if pos >= 0 else "warmup"
        h3_regimes[label]["weeks"] += 1
        h3_regimes[label]["revisited"] += hit
    output["H3_frequency"] = {
        "weeks": weeks, "revisited": revisits, "frequency": round(p, 4),
        "wilson_95pct": [round(center - half, 4), round(center + half, 4)],
        "by_period": {period: {"weeks": len([w for w in weekly if start <= w[0].year <= end]),
                              "revisited": sum(hit for day, hit in weekly if start <= day.year <= end)}
                      for period, (start, end) in SPLITS.items()},
        "by_year": {str(year): {"weeks": sum(day.year == year for day, _ in weekly),
                               "revisited": sum(hit for day, hit in weekly if day.year == year)}
                    for year in range(2003, 2027)},
        "by_regime": dict(h3_regimes),
    }
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    paths = {tf: next(args.data_dir.glob(f"EURUSD_{tf}_*.csv")) for tf in ("D1", "H4", "M15")}
    daily, h4, m15 = (load_bars(paths[tf]) for tf in ("D1", "H4", "M15"))
    trade_sets = {"H1": h1_trades(m15), "H2": h2_trades(daily, h4, "weekly"),
                  "H2_daily": h2_trades(daily, h4, "daily"),
                  "H4": h4_trades(daily, m15), "H5": h5_trades(m15)}
    for name, hypothesis, lookback in (("D1_momentum_20", "momentum", 20),
                                      ("D1_reversal_1", "reversal", 1)):
        baseline = daily_trades(daily, hypothesis, lookback, Costs(0, 0, 0, 0))
        trade_sets[name] = [Trade(name, t.entry, t.exit, t.direction, 0, 0, "time", t.gross_pips)
                            for t in baseline]
    payload = {
        "exploratory": True,
        "source_files": {tf: str(path) for tf, path in paths.items()},
        "source_sha256": {tf: hashlib.sha256(path.read_bytes()).hexdigest() for tf, path in paths.items()},
        "counts": {"D1": len(daily), "H4": len(h4), "M15": len(m15)},
        "splits": SPLITS,
        "cost_scenarios_roundtrip_pips": COSTS,
        "financing_pips_per_midnight": {"long": 0.2, "short": 0.3},
        "bootstrap": {"resamples_95pct": 500, "resamples_adjusted_test": 5000,
                      "block_trades": 20, "seed": 20261202,
                      "adjustment": "Bonferroni 0.05 / 6 for H1, H2, H4, H5, and two D1 baselines"},
        "results": report(trade_sets, h3_frequency(m15), daily),
    }
    args.output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
