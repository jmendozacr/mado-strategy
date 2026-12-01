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
    from nkl.orchestrate import run_symbol

    symbol = sys.argv[1] if len(sys.argv) > 1 else None
    if symbol is None or symbol not in SYMBOLS:
        raise SystemExit(f"usage: python build_and_save.py <symbol in {SYMBOLS}>")

    result = run_symbol(symbol)
    artifacts_dir = LAB_ROOT / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    out_path = artifacts_dir / f"nkl_sessions_{symbol}.json"
    out_path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")

    from collections import Counter
    counts_a = Counter(r["version_a"]["outcome"] for r in result["sessions"].values())
    counts_b = Counter(r["version_b"]["outcome"] for r in result["sessions"].values())
    non_identical = sum(1 for r in result["sessions"].values() if r["identity_preserved"] is False)
    print(json.dumps({
        "symbol": symbol, "n_sessions": len(result["sessions"]),
        "version_a_outcome_counts": dict(counts_a), "version_b_outcome_counts": dict(counts_b),
        "s14_identity_violations": non_identical,
    }, indent=2))
    return result


if __name__ == "__main__":
    main()
