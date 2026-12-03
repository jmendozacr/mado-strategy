"""Frozen exploratory Wave 2 EUR/USD rules and diagnostics."""

import argparse
import hashlib
import json
import math
import random
from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from research.simple_eurusd.experiment import Bar, load_bars
from research.simple_eurusd.audit_hypotheses import (
    SPLITS, by_day, financing, h1_trades, h2_trades, h4_trades, h5_trades, regime_map,
)

PIP = 10000
COSTS = (0.0, 0.9, 1.3, 2.0, 3.0, 5.0)
SPEC_SHA256 = "eb233558fdde5bdb972cea8fa2aef206209950115aa0bc9f8c381db36a71f5b5"
DATA_SHA256 = {
    "D1": "ac13961b6bdcee5f0d80531be3cbe25268a0d7f0f8dd75f062fbbfb1aa313300",
    "H4": "09f3bf873ca0ba251ffdc26dcf3902da18baf7eb2a508e011447e515891b7b10",
    "M15": "3cbc6b894edfdee9bcd6f036a378efd46c86d5c79400e62480d74ef607f6dcb5",
}


@dataclass(frozen=True)
class WaveTrade:
    rule: str
    entry: datetime
    exit: datetime
    direction: int
    entry_price: float
    exit_price: float
    reason: str
    gross_pips: float
    stop: float
    target: float
    gap_adversely_filled: bool


def settle_trade(bars: list[Bar], entry_index: int, direction: int, stop: float,
                 target: float, exit_index: int, rule: str, max_hours: float = 24) -> WaveTrade | None:
    if not 0 <= entry_index < exit_index < len(bars) or direction not in (-1, 1):
        return None
    entry, cutoff = bars[entry_index], bars[exit_index]
    if not 0 < (cutoff.time - entry.time).total_seconds() <= max_hours * 3600:
        return None
    if direction * (stop - entry.open) >= 0:
        return None
    if direction * (target - entry.open) <= 0:
        return None
    for index in range(entry_index, exit_index):
        candle = bars[index]
        stop_hit = candle.low <= stop if direction == 1 else candle.high >= stop
        target_hit = candle.high >= target if direction == 1 else candle.low <= target
        if stop_hit:
            price = min(stop, candle.open) if direction == 1 else max(stop, candle.open)
            reason = "stop"
        elif target_hit:
            price, reason = target, "target"
        else:
            continue
        return WaveTrade(rule, entry.time, candle.time, direction, entry.open, price,
                         reason, direction * (price - entry.open) * PIP, stop, target,
                         reason == "stop" and price != stop)
    return WaveTrade(rule, entry.time, cutoff.time, direction, entry.open, cutoff.open,
                     "time", direction * (cutoff.open - entry.open) * PIP,
                     stop, target, False)


def _exit_index(bars: list[Bar], indexes: list[int], entry_index: int, hour: int) -> int | None:
    cutoff = bars[entry_index].time.replace(hour=hour, minute=0, second=0)
    eligible = [i for i in indexes if i > entry_index and bars[i].time <= cutoff]
    if not eligible:
        return None
    exact = [i for i in eligible if bars[i].time == cutoff]
    return exact[0] if exact else eligible[-1]


def w1_trades(m15: list[Bar]) -> list[WaveTrade]:
    days, lookup, result = by_day(m15), {bar.time: i for i, bar in enumerate(m15)}, []
    for day, indexes in days.items():
        base = datetime.combine(day, datetime.min.time())
        times = [base + timedelta(hours=13, minutes=m) for m in (0, 15, 30, 45)]
        times.append(base + timedelta(hours=14))
        if any(t not in lookup for t in times):
            continue
        opening = [m15[lookup[t]] for t in times[:3]]
        high, low = max(b.high for b in opening), min(b.low for b in opening)
        width = high - low
        if width * PIP < 5:
            continue
        signal = m15[lookup[times[3]]]
        direction = 1 if signal.close > high + 0.0001 else -1 if signal.close < low - 0.0001 else 0
        if not direction:
            continue
        entry_index = lookup[times[4]]
        if result and m15[entry_index].time <= result[-1].exit:
            continue
        exit_index = _exit_index(m15, indexes, entry_index, 17)
        if exit_index is None:
            continue
        stop = low - 0.0005 if direction == 1 else high + 0.0005
        target = m15[entry_index].open + direction * 1.5 * width
        trade = settle_trade(m15, entry_index, direction, stop, target, exit_index, "W1")
        if trade:
            result.append(trade)
    return result


def w2_trades(h4: list[Bar]) -> list[WaveTrade]:
    days, lookup, result = by_day(h4), {bar.time: i for i, bar in enumerate(h4)}, []
    for day, indexes in days.items():
        if day.weekday() >= 5:
            continue
        base = datetime.combine(day, datetime.min.time())
        times = [base + timedelta(hours=h) for h in (0, 8, 12)]
        if any(t not in lookup for t in times):
            continue
        displacement = h4[lookup[times[1]]].close - h4[lookup[times[0]]].open
        if abs(displacement) * PIP < 15:
            continue
        direction = 1 if displacement > 0 else -1
        entry_index = lookup[times[2]]
        if result and h4[entry_index].time <= result[-1].exit:
            continue
        exit_index = _exit_index(h4, indexes, entry_index, 20)
        if exit_index is None:
            continue
        entry = h4[entry_index].open
        trade = settle_trade(h4, entry_index, direction,
                             entry - direction * 0.5 * abs(displacement),
                             entry + direction * 1.5 * abs(displacement), exit_index, "W2")
        if trade:
            result.append(trade)
    return result


def w3_trades(daily: list[Bar], h4: list[Bar]) -> list[WaveTrade]:
    days, lookup, result = by_day(h4), {bar.time: i for i, bar in enumerate(h4)}, []
    for i in range(2, len(daily) - 1):
        signal, earlier, next_day = daily[i], daily[i - 2], daily[i + 1].time.date()
        if signal.time.weekday() == 6:
            continue
        bearish = signal.high < earlier.low
        bullish = signal.low > earlier.high
        if bearish == bullish:
            continue
        bottom, top = (signal.high, earlier.low) if bearish else (earlier.high, signal.low)
        if (top - bottom) * PIP < 15:
            continue
        entry_time = datetime.combine(next_day, datetime.min.time()) + timedelta(hours=4)
        if entry_time not in lookup:
            continue
        entry_index = lookup[entry_time]
        if result and entry_time <= result[-1].exit:
            continue
        exit_index = _exit_index(h4, days.get(next_day, []), entry_index, 16)
        if exit_index is None:
            continue
        direction = 1 if bearish else -1
        entry, midpoint = h4[entry_index].open, (bottom + top) / 2
        if bottom <= entry <= top or direction * (midpoint - entry) * PIP < 10:
            continue
        trade = settle_trade(h4, entry_index, direction, entry - direction * 0.0015,
                             midpoint, exit_index, "W3")
        if trade:
            result.append(trade)
    return result


def w4_trades(daily: list[Bar], h4: list[Bar]) -> list[WaveTrade]:
    days, lookup, result = by_day(h4), {bar.time: i for i, bar in enumerate(h4)}, []
    for i in range(1, len(daily) - 1):
        inside, parent, next_day = daily[i], daily[i - 1], daily[i + 1].time.date()
        if inside.time.weekday() == 6 or not (inside.high < parent.high and inside.low > parent.low):
            continue
        if (inside.high - inside.low) * PIP < 10:
            continue
        base = datetime.combine(next_day, datetime.min.time())
        for hour in (0, 4, 8, 12):
            signal_index = lookup.get(base + timedelta(hours=hour))
            if signal_index is None:
                continue
            signal = h4[signal_index]
            direction = 1 if signal.close > inside.high + 0.0001 else -1 if signal.close < inside.low - 0.0001 else 0
            if not direction:
                continue
            entry_index = lookup.get(base + timedelta(hours=hour + 4))
            if entry_index is None or (result and h4[entry_index].time <= result[-1].exit):
                break
            exit_index = _exit_index(h4, days.get(next_day, []), entry_index, 20)
            if exit_index is None:
                break
            entry = h4[entry_index].open
            stop = inside.low - 0.0005 if direction == 1 else inside.high + 0.0005
            parent_target = parent.high if direction == 1 else parent.low
            target = entry + direction * max(direction * (parent_target - entry), 0.0010)
            trade = settle_trade(h4, entry_index, direction, stop, target, exit_index, "W4")
            if trade:
                result.append(trade)
            break
    return result


def _net(trade, cost: float) -> float:
    return trade.gross_pips - cost - financing(trade)


def _bootstrap(values: list[float], resamples: int) -> dict:
    rng = random.Random(20261202)
    size, block = len(values), min(20, len(values))
    means = []
    for _ in range(resamples):
        sampled = []
        while len(sampled) < size:
            start = rng.randrange(size)
            sampled.extend(values[(start + offset) % size] for offset in range(block))
        means.append(sum(sampled[:size]) / size)
    means.sort()
    result = {"mean_net_pips_block_bootstrap_95pct": [round(means[int(0.025 * resamples)], 4),
                                                       round(means[int(0.975 * resamples) - 1], 4)]}
    if resamples == 5000:
        result["mean_net_pips_block_bootstrap_98_75pct"] = [
            round(means[int(0.00625 * resamples)], 4),
            round(means[int(0.99375 * resamples) - 1], 4),
        ]
    return result


def metrics(sample: list, cost: float, bootstrap: int = 0) -> dict:
    if not sample:
        return {"trades": 0}
    sample = sorted(sample, key=lambda t: (t.entry, t.exit))
    values = [_net(t, cost) for t in sample]
    running = peak = drawdown = 0.0
    for value in values:
        running += value
        peak = max(peak, running)
        drawdown = max(drawdown, peak - running)
    gains = sum(v for v in values if v > 0)
    losses = -sum(v for v in values if v < 0)
    result = {
        "trades": len(sample), "first_entry": sample[0].entry.isoformat(),
        "last_exit": max(t.exit for t in sample).isoformat(),
        "gross_pips": round(sum(t.gross_pips for t in sample), 2),
        "roundtrip_pips": cost, "financing_pips": round(sum(financing(t) for t in sample), 2),
        "net_pips": round(sum(values), 2), "mean_net_pips": round(sum(values) / len(values), 4),
        "win_rate": round(sum(v > 0 for v in values) / len(values), 4),
        "profit_factor": round(gains / losses, 4) if losses else None,
        "max_drawdown_pips": round(drawdown, 2),
        "exits": {reason: sum(t.reason == reason for t in sample) for reason in ("stop", "target", "time")},
        "gap_adversely_filled": sum(getattr(t, "gap_adversely_filled", False) for t in sample),
    }
    if bootstrap:
        result.update(_bootstrap(values, bootstrap))
    return result


def _betacf(a: float, b: float, x: float) -> float:
    qab, qap, qam = a + b, a + 1, a - 1
    c, d, h = 1.0, 1.0 - qab * x / qap, 1.0
    if abs(d) < 1e-30:
        d = 1e-30
    d = 1.0 / d
    h = d
    for m in range(1, 201):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < 1e-30:
            d = 1e-30
        c = 1.0 + aa / c
        if abs(c) < 1e-30:
            c = 1e-30
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < 1e-30:
            d = 1e-30
        c = 1.0 + aa / c
        if abs(c) < 1e-30:
            c = 1e-30
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 3e-12:
            break
    return h


def _student_t_pvalue(r: float, n: int) -> float | None:
    if n < 3:
        return None
    if abs(r) >= 1:
        return 0.0
    x = 1 - r * r
    a, b = (n - 2) / 2, 0.5
    factor = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
                      + a * math.log(x) + b * math.log1p(-x))
    return factor * _betacf(a, b, x) / a if x < (a + 1) / (a + b + 2) else 1 - factor * _betacf(b, a, 1 - x) / b


def overlap_pair(first: list, second: list) -> dict:
    pairs = [(a, b) for a in first for b in second if a.entry < b.exit and b.entry < a.exit]
    days = {max(a.entry, b.entry).date() for a, b in pairs}
    x = [_net(a, 1.3) for a, _ in pairs]
    y = [_net(b, 1.3) for _, b in pairs]
    n = len(pairs)
    if n >= 3:
        xm, ym = sum(x) / n, sum(y) / n
        covariance = sum((u - xm) * (v - ym) for u, v in zip(x, y))
        variance = math.sqrt(sum((u - xm) ** 2 for u in x) * sum((v - ym) ** 2 for v in y))
        r = covariance / variance if variance else None
    else:
        r = None
    return {"overlap_days": len(days),
            "temporal_overlap_rate": round(len(days) / min(len(first), len(second)), 4) if first and second else None,
            "concurrent_pearson_r": round(r, 4) if r is not None else None,
            "concurrent_n": n,
            "two_sided_t_pvalue": round(_student_t_pvalue(r, n), 6) if r is not None else None,
            "underpowered": n < 30}


def report(wave: dict[str, list[WaveTrade]], prior: dict[str, list], daily: list[Bar]) -> dict:
    regimes = regime_map(daily)
    daily_dates = [bar.time.date() for bar in daily]
    output = {}
    for rule, trades in wave.items():
        cases = {}
        for cost in COSTS:
            cases[str(cost)] = {}
            for period, (start, end) in SPLITS.items():
                sample = [t for t in trades if start <= t.entry.year <= end and t.exit.year <= end]
                cases[str(cost)][period] = metrics(sample, cost, 5000 if period == "test" else 500)
        yearly = {str(year): metrics([t for t in trades if t.entry.year == t.exit.year == year], 1.3)
                  for year in range(2003, 2027)}
        labels = defaultdict(list)
        for trade in trades:
            pos = bisect_left(daily_dates, trade.entry.date()) - 1
            label = regimes.get(daily_dates[pos], "warmup") if pos >= 0 else "warmup"
            labels[label].append(trade)
        train_drawdown = cases["1.3"]["train"].get("max_drawdown_pips", 0)
        consecutive = worst = 0
        large_loss = []
        for year, row in yearly.items():
            consecutive = consecutive + 1 if row.get("net_pips", 0) < 0 else 0
            worst = max(worst, consecutive)
            if row.get("net_pips", 0) < -(2 * train_drawdown / 13):
                large_loss.append(year)
        cases["yearly_base"] = yearly
        cases["regime_base"] = {label: metrics(group, 1.3) for label, group in labels.items()}
        cases["stability_warnings"] = {"more_than_three_consecutive_loss_years": worst > 3,
                                       "max_consecutive_loss_years": worst,
                                       "single_year_loss_exceeds_threshold": large_loss}
        output[rule] = cases
    pairs = {}
    for wname, wtrades in wave.items():
        for hname, htrades in prior.items():
            pairs[f"{wname}-{hname}"] = overlap_pair(wtrades, htrades)
        for other, other_trades in wave.items():
            if other > wname:
                pairs[f"{wname}-{other}"] = overlap_pair(wtrades, other_trades)
    portfolio = sorted([trade for group in (*wave.values(), *prior.values()) for trade in group],
                       key=lambda t: (t.entry, t.exit, t.rule))
    return {"wave2": output, "overlap": pairs,
            "equal_pip_portfolio_diagnostic": metrics(portfolio, 1.3)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    spec = Path(__file__).with_name("WAVE2_SPEC.md")
    if hashlib.sha256(spec.read_bytes()).hexdigest() != SPEC_SHA256:
        raise ValueError("Frozen Wave 2 spec checksum mismatch")
    paths = {tf: args.data_dir / f"EURUSD_{tf}_{suffix}.csv" for tf, suffix in (
        ("D1", "200305050000_202611120000"),
        ("H4", "200305050000_202611122000"),
        ("M15", "200305042100_202611122345"))}
    actual_hashes = {tf: hashlib.sha256(path.read_bytes()).hexdigest() for tf, path in paths.items()}
    if actual_hashes != DATA_SHA256:
        raise ValueError(f"Source data checksum mismatch: {actual_hashes}")
    daily, h4, m15 = (load_bars(paths[tf]) for tf in ("D1", "H4", "M15"))
    wave = {"W1": w1_trades(m15), "W2": w2_trades(h4),
            "W3": w3_trades(daily, h4), "W4": w4_trades(daily, h4)}
    prior = {"H1": h1_trades(m15), "H2": h2_trades(daily, h4),
             "H4": h4_trades(daily, m15), "H5": h5_trades(m15)}
    payload = {"exploratory": True, "timezone": "inferred UTC", "spec_sha256": SPEC_SHA256,
               "source_sha256": actual_hashes, "source_files": {tf: str(p) for tf, p in paths.items()},
               "cost_scenarios_roundtrip_pips": COSTS, "splits": SPLITS,
               "bootstrap": {"block_trades": 20, "seed": 20261202,
                             "train_validation_resamples": 500, "test_resamples": 5000,
                             "test_family_adjusted_ci": "98.75% (Bonferroni 0.05/4)"},
               "results": report(wave, prior, daily)}
    args.output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
