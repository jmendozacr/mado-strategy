"""Small, causal open-to-open EUR/USD daily research experiment."""

import argparse
import csv
import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class Bar:
    time: datetime
    open: float
    high: float
    low: float
    close: float


@dataclass(frozen=True)
class Costs:
    spread: float
    slippage: float
    long_financing: float
    short_financing: float

    def __post_init__(self):
        if min(asdict(self).values()) < 0:
            raise ValueError("Costs must be nonnegative pips")


@dataclass(frozen=True)
class Trade:
    entry: datetime
    exit: datetime
    direction: int
    gross_pips: float
    net_pips: float


def load_bars(path: Path) -> list[Bar]:
    bars = []
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source, delimiter="\t")
        required = {"<DATE>", "<TIME>", "<OPEN>", "<HIGH>", "<LOW>", "<CLOSE>"}
        if not reader.fieldnames or set(reader.fieldnames) != required:
            raise ValueError("Expected tab-separated MT5 date, time, OHLC columns")
        for row in reader:
            bar = Bar(
                datetime.strptime(row["<DATE>"] + " " + row["<TIME>"], "%Y.%m.%d %H:%M:%S"),
                float(row["<OPEN>"]), float(row["<HIGH>"]),
                float(row["<LOW>"]), float(row["<CLOSE>"]),
            )
            if bars and bar.time <= bars[-1].time:
                raise ValueError("Bars must have unique increasing timestamps")
            if min(bar.open, bar.close) < bar.low or max(bar.open, bar.close) > bar.high or bar.low <= 0:
                raise ValueError("Invalid OHLC candle")
            bars.append(bar)
    if len(bars) < 3:
        raise ValueError("At least three bars are required")
    return bars


def trades(bars: list[Bar], hypothesis: str, lookback: int, costs: Costs) -> list[Trade]:
    if hypothesis not in ("momentum", "reversal") or lookback < 1:
        raise ValueError("Unsupported hypothesis or lookback")
    result = []
    for i in range(lookback + 1, len(bars) - 1):
        signal = bars[i - 1].close - bars[i - 1 - lookback].close
        if signal == 0:
            continue
        direction = (1 if signal > 0 else -1) * (1 if hypothesis == "momentum" else -1)
        gross = direction * (bars[i + 1].open - bars[i].open) * 10000
        days = (bars[i + 1].time - bars[i].time).total_seconds() / 86400
        financing = (costs.long_financing if direction > 0 else costs.short_financing) * days
        net = gross - costs.spread - 2 * costs.slippage - financing
        result.append(Trade(bars[i].time, bars[i + 1].time, direction, gross, net))
    return result


def summarize(all_trades: list[Trade], start: datetime, end: datetime) -> dict:
    sample = [t for t in all_trades if start <= t.entry < end and t.exit <= end]
    if not sample:
        return {"trades": 0}
    net = [t.net_pips for t in sample]
    gross = [t.gross_pips for t in sample]
    wins = sum(value > 0 for value in net)
    peak = drawdown = running = 0.0
    for value in net:
        running += value
        peak = max(peak, running)
        drawdown = max(drawdown, peak - running)
    gains = sum(value for value in net if value > 0)
    losses = -sum(value for value in net if value < 0)
    return {
        "trades": len(net),
        "first_entry": sample[0].entry.date().isoformat(),
        "last_exit": sample[-1].exit.date().isoformat(),
        "gross_pips": round(sum(gross), 2),
        "net_pips": round(sum(net), 2),
        "mean_net_pips": round(sum(net) / len(net), 4),
        "win_rate": round(wins / len(net), 4),
        "profit_factor": round(gains / losses, 4) if losses else None,
        "max_drawdown_pips": round(drawdown, 2),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--spread", type=float, default=0.8)
    parser.add_argument("--slippage", type=float, default=0.1)
    parser.add_argument("--long-financing", type=float, default=0.2)
    parser.add_argument("--short-financing", type=float, default=0.3)
    args = parser.parse_args()
    bars = load_bars(args.data)
    base = Costs(args.spread, args.slippage, args.long_financing, args.short_financing)
    periods = {
        "train": (datetime(2003, 1, 1), datetime(2017, 1, 1)),
        "validation": (datetime(2017, 1, 1), datetime(2022, 1, 1)),
        "test": (datetime(2022, 1, 1), datetime(2027, 1, 1)),
    }
    results = {}
    for name, lookback in (("momentum_20", 20), ("reversal_1", 1)):
        hypothesis = name.split("_")[0]
        cases = {
            "zero_cost": Costs(0, 0, 0, 0),
            "base": base,
            "double_cost": Costs(*(2 * value for value in asdict(base).values())),
        }
        results[name] = {
            case: {period: summarize(trades(bars, hypothesis, lookback, cost), *bounds)
                   for period, bounds in periods.items()}
            for case, cost in cases.items()
        }
    print(json.dumps({
        "source": str(args.data),
        "sha256": hashlib.sha256(args.data.read_bytes()).hexdigest(),
        "bars": len(bars),
        "first_bar": bars[0].time.isoformat(),
        "last_bar": bars[-1].time.isoformat(),
        "base_costs_pips": asdict(base),
        "results": results,
    }, indent=2))


if __name__ == "__main__":
    main()
