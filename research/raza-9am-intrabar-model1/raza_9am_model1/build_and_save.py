"""Per-symbol orchestration, full 2015+ history, one process per symbol
-- same OOM workaround used throughout this lab and its siblings.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))


def main() -> dict:
    from raza_9am_model1.pipeline import SYMBOLS, run_symbol

    symbol = sys.argv[1] if len(sys.argv) > 1 else None
    if symbol is None or symbol not in SYMBOLS:
        raise SystemExit(f"usage: python build_and_save.py <symbol in {SYMBOLS}>")

    result = run_symbol(symbol)
    artifacts_dir = LAB_ROOT / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    out_path = artifacts_dir / f"raza_9am_model1_{symbol}.json"
    out_path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")

    from collections import Counter
    cohort_counts = Counter(r["cohort"] for r in result["signals"].values())
    close_counts = Counter(r["close_position"] for r in result["signals"].values())
    print(json.dumps({
        "symbol": symbol, "n_confirmed": result["n_confirmed"],
        "cohort_counts": dict(cohort_counts), "close_position_counts": dict(close_counts),
        "dedup_check": result["dedup_check"],
    }, indent=2, default=str))
    return result


if __name__ == "__main__":
    main()
