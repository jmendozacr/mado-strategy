"""S12: candle charts for the representative dated cases -- OHLC bars,
C1/C2 marked, target/protected levels, 09:00/13:00 session boundaries.
"""
from __future__ import annotations

import json
import sys
from datetime import timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

LAB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB_ROOT.parent.parent
DETECTOR_ROOT = REPO_ROOT / "detector"
AUDIT_ROOT = REPO_ROOT / "audit" / "2026-11-17-causal-lookahead-audit"
LPD_ROOT = REPO_ROOT / "research" / "loss-pattern-discovery"
for _path in (DETECTOR_ROOT, AUDIT_ROOT, LPD_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.dates as mdates  # noqa: E402

import causal_intrabar as ci  # noqa: E402
from extract.funnel_reconstruction import _load_symbol_data  # noqa: E402

_NY = ZoneInfo("America/New_York")
_UTC = ZoneInfo("UTC")


def _plot_candles(ax, candles):
    for c in candles:
        color = "#2a9d4a" if c.close >= c.open else "#d1495b"
        ax.plot([c.timestamp, c.timestamp], [c.low, c.high], color=color, linewidth=0.8)
        ax.plot(
            [c.timestamp, c.timestamp], [min(c.open, c.close), max(c.open, c.close)],
            color=color, linewidth=4, solid_capstyle="butt",
        )


def render_case_chart(
    symbol: str, session_date_iso: str, title: str, out_path: Path,
    hlines: dict[str, float], hours_before: int = 36, hours_after: int = 8,
) -> None:
    from datetime import date
    day = date.fromisoformat(session_date_iso)
    _, m15, _ = _load_symbol_data(symbol)
    current_open_ts = ci.ny_anchored_open_utc(day, 9)
    start = current_open_ts - timedelta(hours=hours_before)
    end = current_open_ts + timedelta(hours=hours_after)
    window = [c for c in m15.candles if start <= c.timestamp <= end]

    fig, ax = plt.subplots(figsize=(14, 6))
    _plot_candles(ax, window)
    for label, price in hlines.items():
        ax.axhline(price, linestyle="--", linewidth=1, label=f"{label} = {price:.5f}")
    ax.axvline(current_open_ts, color="black", linestyle=":", linewidth=1)
    ax.text(current_open_ts, ax.get_ylim()[1], " 09:00 NY", va="top", fontsize=8)
    thirteen = current_open_ts + timedelta(hours=4)
    ax.axvline(thirteen, color="black", linestyle=":", linewidth=1)
    ax.text(thirteen, ax.get_ylim()[1], " 13:00 NY", va="top", fontsize=8)

    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d %H:%M"))
    fig.autofmt_xdate()
    ax.set_title(f"{symbol} -- {title} -- {session_date_iso}")
    ax.legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=120)
    plt.close(fig)


def main() -> None:
    cases_path = LAB_ROOT / "artifacts" / "pcrt_representative_cases.json"
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    charts_dir = LAB_ROOT / "charts"

    case = cases.get("persistence_enables_setup")
    if case:
        crt = case["supporting_crts"][0] if case["supporting_crts"] else {}
        hlines = {"C1 target": crt.get("target"), "C2 protected level": crt.get("protected_level")} if crt else {}
        hlines = {k: v for k, v in hlines.items() if v is not None}
        render_case_chart(
            case["symbol"], case["date"], "persistence enables a setup Arm A missed",
            charts_dir / "persistence_enables_setup.png", hlines,
        )

    case = cases.get("intraday_touch_prevents_confirmation")
    if case:
        crt = case["supporting_crts"][0] if case["supporting_crts"] else {}
        hlines = {"C1 target": crt.get("target"), "C2 protected level": crt.get("protected_level")} if crt else {}
        hlines = {k: v for k, v in hlines.items() if v is not None}
        render_case_chart(
            case["symbol"], case["date"], "intraday target touch prevents confirmation",
            charts_dir / "intraday_touch_prevents_confirmation.png", hlines,
        )

    # 72 such conflicts were found in the real run -- too many to chart
    # individually and review; the full dated list is reported in
    # docs/02-results.md, and only a representative sample (one per
    # instrument plus two more) is rendered here.
    conflicts = cases.get("conflicts_that_would_change_the_trade", [])
    seen_symbols: set[str] = set()
    sample = []
    for c in conflicts:
        if c["symbol"] not in seen_symbols:
            sample.append(c)
            seen_symbols.add(c["symbol"])
    for c in conflicts:
        if len(sample) >= 5:
            break
        if c not in sample:
            sample.append(c)

    for i, conflict in enumerate(sample):
        render_case_chart(
            conflict["symbol"], conflict["date"], "competing CRTs -- choice would change the trade",
            charts_dir / f"conflict_changes_trade_{i}.png", {},
        )

    print(f"charts written to {charts_dir}")


if __name__ == "__main__":
    main()
