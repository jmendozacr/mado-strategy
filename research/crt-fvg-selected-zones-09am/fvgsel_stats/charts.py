"""S8 chart-selection validation charts for the two reviewed EURUSD
sessions, plus S9-style retained/rejected setup charts (same idiom as
`crt-fvg-touch-filter-09am/fvgf_stats/charts.py`).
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
for _path in (LAB_ROOT, DETECTOR_ROOT, AUDIT_ROOT, LPD_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

import causal_intrabar as ci  # noqa: E402
from extract.funnel_reconstruction import _load_symbol_data  # noqa: E402

from fvgsel_stats.chart_selection_check import REPLAYS, check_replay  # noqa: E402
from fvgsel.orchestrate import build_common  # noqa: E402

SYMBOLS = ("EURUSD", "USDCAD", "AUDUSD")
_NY = ZoneInfo("America/New_York")
_UTC = ZoneInfo("UTC")
_ZONE_COLORS = {"D1": "#1565c0", "H4": "#e07a00"}


def _plot_candles(ax, candles):
    for c in candles:
        color = "#2a9d4a" if c.close >= c.open else "#d1495b"
        ax.plot([c.timestamp, c.timestamp], [c.low, c.high], color=color, linewidth=0.8)
        ax.plot(
            [c.timestamp, c.timestamp], [min(c.open, c.close), max(c.open, c.close)],
            color=color, linewidth=4, solid_capstyle="butt",
        )


def render_selection_chart(replay: dict, ctx: dict, result: dict, out_path: Path) -> None:
    """The S8 chart: the 05:00-09:00 reference range, every zone the
    variant's own `select_zones` actually chose (forcing Josue's stated
    direction, same as `chart_selection_check.check_replay`), each
    zone's formation time, age, bounds, and location/selection reason."""
    m15 = ctx["m15"]
    current_open_ts = ci.ny_anchored_open_utc(replay["date"], 9)
    start = current_open_ts - timedelta(days=8)
    end = current_open_ts + timedelta(hours=8)
    window = [c for c in m15.candles if start <= c.timestamp <= end]

    fig, ax = plt.subplots(figsize=(15, 6.5))
    _plot_candles(ax, window)

    ax.axhline(result["reference_high"], linestyle="--", linewidth=1, color="#888",
               label=f"05:00-09:00 high = {result['reference_high']:.5f}")
    ax.axhline(result["reference_low"], linestyle="--", linewidth=1, color="#888",
               label=f"05:00-09:00 low = {result['reference_low']:.5f}")
    ax.axhline(result["open_price_0900"], linestyle=":", linewidth=1, color="#444",
               label=f"09:00 open = {result['open_price_0900']:.5f}")

    for z in result["zones_selected"]:
        color = _ZONE_COLORS.get(z["timeframe"], "#777")
        ax.axhspan(z["bottom"], z["top"], alpha=0.15, color=color,
                   label=f"{z['timeframe']} zone [{z['bottom']:.5f}-{z['top']:.5f}] age={z['age_sessions']} ({z['location_category']})")
        formed_at = z["formation_closed_at"]
        if isinstance(formed_at, str):
            from datetime import datetime
            formed_at = datetime.fromisoformat(formed_at)
        ax.axvline(formed_at, color=color, linestyle="-.", linewidth=1.2)
        ax.text(formed_at, z["top"], f" {z['timeframe']} formed", fontsize=8, color=color, va="bottom")

    ax.axvline(current_open_ts, color="black", linestyle=":", linewidth=1)
    ax.text(current_open_ts, ax.get_ylim()[1], " 09:00 NY", va="top", fontsize=8)

    josue = result["josue_zone"]
    match_note = "MATCHED" if result["josue_zone_was_selected"] else "NOT SELECTED"
    ax.set_title(
        f"{replay['symbol']} {replay['date']} -- forced direction={replay['direction']} -- "
        f"Josue's {josue['timeframe']} zone [{josue['bottom']:.5f}-{josue['top']:.5f}]: {match_note} "
        f"-- control outcome at 09:00: {result['control_outcome_at_0900']}"
    )
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d %H:%M"))
    fig.autofmt_xdate()
    ax.legend(loc="upper left", fontsize=7, ncol=2)
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=120)
    plt.close(fig)


def render_selection_charts() -> list[dict]:
    results = []
    out = []
    for symbol in {r["symbol"] for r in REPLAYS}:
        ctx = build_common(symbol)
        for replay in REPLAYS:
            if replay["symbol"] != symbol:
                continue
            result = check_replay(replay, ctx)
            results.append(result)
            out_path = LAB_ROOT / "charts" / f"selection_{replay['symbol']}_{replay['date'].isoformat()}.png"
            render_selection_chart(replay, ctx, result, out_path)
            out.append(str(out_path))
    return out


def find_case(outcome_name: str) -> dict | None:
    for symbol in SYMBOLS:
        path = LAB_ROOT / "artifacts" / f"fvgsel_sessions_{symbol}.json"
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


def render_setup_charts() -> list[str]:
    out = []
    retained = find_case("ENTERED")
    if retained:
        path = LAB_ROOT / "charts" / "retained_setup.png"
        render_case_chart(retained["symbol"], retained["date"], "retained setup (selected-zone touch, gate passed)", retained, path)
        out.append(str(path))
    rejected = find_case("NO_FVG_TOUCH_BY_CONFIRMATION")
    if rejected:
        path = LAB_ROOT / "charts" / "rejected_setup.png"
        render_case_chart(rejected["symbol"], rejected["date"], "rejected setup (no selected-zone touch by confirmation)", rejected, path)
        out.append(str(path))
    return out


def main() -> dict:
    selection_charts = render_selection_charts()
    setup_charts = render_setup_charts()
    for p in selection_charts + setup_charts:
        print("wrote", p)
    return {"selection_charts": selection_charts, "setup_charts": setup_charts}


if __name__ == "__main__":
    main()
