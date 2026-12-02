"""S9: candle charts for one retained (ENTERED) and one rejected
(NO_FVG_TOUCH_BY_CONFIRMATION) setup, marking the 09:00 zone, sweep,
touch, and confirmation times.
"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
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
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

import causal_intrabar as ci  # noqa: E402
from extract.funnel_reconstruction import _load_symbol_data  # noqa: E402

SYMBOLS = ("EURUSD", "USDCAD", "AUDUSD")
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


def find_case(outcome_name: str) -> dict | None:
    for symbol in SYMBOLS:
        path = LAB_ROOT / "artifacts" / f"fvgf_sessions_{symbol}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        for day_key, rec in data["sessions"].items():
            if rec["variant"]["outcome"] == outcome_name:
                return {"symbol": symbol, "date": day_key, "variant": rec["variant"], "control": rec["control"]}
    return None


def render_case_chart(symbol: str, session_date_iso: str, title: str, case: dict, out_path: Path) -> None:
    day = date.fromisoformat(session_date_iso)
    _, m15, _ = _load_symbol_data(symbol)
    m15_timestamps = [c.timestamp for c in m15.candles]
    current_open_ts = ci.ny_anchored_open_utc(day, 9)
    start = current_open_ts - timedelta(hours=8)
    end = current_open_ts + timedelta(hours=8)
    window = [c for c in m15.candles if start <= c.timestamp <= end]

    fig, ax = plt.subplots(figsize=(14, 6))
    _plot_candles(ax, window)

    v = case["variant"]
    for label, price in (("reference high", v.get("reference_high")), ("reference low", v.get("reference_low"))):
        if price is not None:
            ax.axhline(price, linestyle="--", linewidth=1, color="#888", label=f"{label} = {price:.5f}")

    def mark(idx, label, color):
        if idx is None or idx >= len(m15_timestamps):
            return
        ts = m15_timestamps[idx]
        ax.axvline(ts, color=color, linestyle=":", linewidth=1.3)
        ax.text(ts, ax.get_ylim()[1], f" {label}", va="top", fontsize=8, color=color, rotation=90)

    mark(v.get("sweep_index"), "sweep", "#e07a00")
    mark(v.get("touch_index"), "FVG touch", "#1565c0")
    mark(v.get("confirmation_index"), "confirm", "#6a1b9a")
    ax.axvline(current_open_ts, color="black", linestyle=":", linewidth=1)
    ax.text(current_open_ts, ax.get_ylim()[1], " 09:00 NY", va="top", fontsize=8)

    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d %H:%M"))
    fig.autofmt_xdate()
    ax.set_title(f"{symbol} -- {title} -- {session_date_iso}")
    ax.legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=120)
    plt.close(fig)


def main() -> None:
    charts_dir = LAB_ROOT / "charts"
    retained = find_case("ENTERED")
    if retained:
        render_case_chart(
            retained["symbol"], retained["date"], "retained setup (FVG touched, gate passed)",
            retained, charts_dir / "retained_setup.png",
        )
        print("retained:", retained["symbol"], retained["date"])
    else:
        print("no ENTERED Variant session found")

    rejected = find_case("NO_FVG_TOUCH_BY_CONFIRMATION")
    if rejected:
        render_case_chart(
            rejected["symbol"], rejected["date"], "rejected setup (no qualifying FVG touch)",
            rejected, charts_dir / "rejected_setup.png",
        )
        print("rejected:", rejected["symbol"], rejected["date"])
    else:
        print("no NO_FVG_TOUCH_BY_CONFIRMATION Variant session found")


if __name__ == "__main__":
    main()
