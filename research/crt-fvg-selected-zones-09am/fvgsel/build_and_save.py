"""Per-symbol orchestration, one process per symbol -- same OOM
workaround used throughout this research line."""
from __future__ import annotations

import json
import sys
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))
SYMBOLS = ("EURUSD", "USDCAD", "AUDUSD")


def main() -> dict:
    from fvgsel.orchestrate import run_symbol

    symbol = sys.argv[1] if len(sys.argv) > 1 else None
    if symbol is None or symbol not in SYMBOLS:
        raise SystemExit(f"usage: python build_and_save.py <symbol in {SYMBOLS}>")

    result = run_symbol(symbol)
    artifacts_dir = LAB_ROOT / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    out_path = artifacts_dir / f"fvgsel_sessions_{symbol}.json"
    out_path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")

    from collections import Counter
    counts_control = Counter(r["control"]["outcome"] for r in result["sessions"].values())
    counts_variant = Counter(r["variant"]["outcome"] for r in result["sessions"].values())
    print(json.dumps({
        "symbol": symbol, "n_sessions": len(result["sessions"]),
        "n_h4_fvgs": result["n_h4_fvgs"], "n_d1_fvgs": result["n_d1_fvgs"],
        "control_outcome_counts": dict(counts_control), "variant_outcome_counts": dict(counts_variant),
    }, indent=2))
    return result


if __name__ == "__main__":
    main()
