# EUR/USD strategy laboratory index

All rows below are **exploratory research**, not live or provisional strategies. The same 2003–2026 history informed the data audit and rule design. A chronological 2022–2026 split within that history is not fresh confirmation. Broker time is inferred UTC.

| Wave | Rule | Current status | Evidence summary |
|---|---|---|---|
| 1 | H1 Asian range breakout | Exploratory; no promotion | Negative net pips in all three periods at 1.3-pip roundtrip cost. |
| 1 | H2 prior-weekday range reversal | Exploratory; no promotion | Positive train and validation, nearly flat test (+5.3 net pips); negative test at 2.0-pip cost. |
| 1 | H3 Sunday open revisit | Descriptive only | 1,140/1,221 revisits; no trade or executable P&L tested. |
| 1 | H4 five-day false break | Exploratory; no promotion | Positive test total, adjusted interval spans zero. |
| 1 | H5 Sunday gap fill | Exploratory; no promotion | Positive test adjusted interval, but negative earlier periods and unmeasured Sunday-open spreads. |
| 1 | D1 momentum/reversal baselines | Exploratory comparisons | Neither establishes stable positive net returns across periods. |
| 2 | W1 overlap-zone opening-range breakout | Exploratory M15 proxy; no promotion | Test mean +0.2452 pips at 1.3-pip cost, -0.4548 at 2.0; adjusted interval spans zero. |
| 2 | W2 London commitment continuation | Exploratory; no promotion | Test mean -1.9687 pips at base cost; adjusted interval below zero. |
| 2 | W3 D1 fair-value-gap fill | Exploratory; no promotion | Positive test mean follows negative train and validation; 277/647 trades use a Sunday partial D1 reference. |
| 2 | W4 inside-bar H4 breakout | Exploratory; no promotion | Negative validation and test means; adjusted test interval spans zero. |

Wave 1 definitions and variants are in [DATA_AUDIT.md](DATA_AUDIT.md) and [AUDIT_EXPERIMENT.md](AUDIT_EXPERIMENT.md), with full metrics in [audit_results.json](audit_results.json). Wave 1 has **no separately frozen specification** in this repository; the current `DATA_AUDIT.md` SHA-256 is `f72348516303c54a04bd396d06cb7fda2e096f36729dc6057cd57bbf115068ac`, a snapshot identifier rather than a preregistration hash. Wave 2 uses the byte-frozen [WAVE2_SPEC.md](WAVE2_SPEC.md), SHA-256 `eb233558fdde5bdb972cea8fa2aef206209950115aa0bc9f8c381db36a71f5b5`; see [WAVE2_REPORT.md](WAVE2_REPORT.md) and [wave2_results.json](wave2_results.json).

Before any Wave 2 promotion, the frozen specification requires at least six months of new paper-trading records after 2026-11-12 with verified timestamps, a tier-1 event-calendar exclusion check, and tick or bid/ask validation for W1. Source timezone metadata and executable cost/financing evidence remain unverified. Wave 1 also lacks fresh independent evidence, and H5 especially needs Sunday-open spread validation. None of these gates has been met. The combined equal-pip portfolio result is a diagnostic, not an allocation or risk recommendation. Sub-M15 scalping was not tested.
