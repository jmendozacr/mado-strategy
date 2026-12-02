# Results — Josué's two selected FVG zones on the persistent 1D CRT strategy

Scope: EURUSD, USDCAD, AUDUSD, 2015-01-01 onward (same standing scope decision as the rest of
this research line). Control = `pcrt.session.evaluate_session_arm_b`, imported unmodified.
Variant = Control's own decision, gated by a fresh touch of one of Josué's two selected zones
before the 09:00 window's own confirmation bar (protocol: `docs/01-protocol.md`, committed before
any outcome was computed).

## 0. Reconciliation (done first, before any new number)

**Control**, full 2015+ history, pooled across the three symbols:

| | Control |
|---|---|
| n_scheduled | 9,288 |
| ENTERED (filled) | 300 |
| closed trades | 299 |
| open trades | 1 |
| net R, closed trades | **+0.5347R** |

Matches the required reconciliation point (299 closed, 1 open, +0.53R closed) exactly.

**The prior lab's own unrestricted-zone gate**, reused from its own saved artifact
(`research/crt-fvg-touch-filter-09am/artifacts/fvgf_report.json`), never re-run:

`RR_FLOOR_REJECTED (349) + UNFILLED_ORDER (90) + ENTERED (300) = 739` sessions reached the touch
check; of those, `NO_FVG_TOUCH_BY_CONFIRMATION = 3` failed and **736 passed**. This is **739
reached / 736 passed / 3 failed** — matching the correction already applied to that lab's own
report (commit `10ebe95`), not the earlier, wrong "733/736" wording.

**This lab's own Variant**, run on the same 2015+ history, reaches that identical 739-session
population (`NO_FVG_TOUCH_BY_CONFIRMATION (600) + RR_FLOOR_REJECTED (74) + UNFILLED_ORDER (15) +
ENTERED (50) = 739`), confirming the touch-check population itself is unchanged by this new rule —
only what counts as a qualifying touch changed.

**Every one of the 139 sessions that passed Josué's own gate** (`RR_FLOOR_REJECTED` +
`UNFILLED_ORDER` + `ENTERED` under the Variant) was checked field-by-field against what Control
did for that same session (outcome, bias, sweep index, confirmation index, risk/reward, R
multiple, trade outcome): **0 mismatches**. The Variant is a pure, correctly-wired gate on top of
Control's own decision — it never invents a different trade.

## 1. Chart-selection validation (S8)

Both of Josué's own reviewed zones were reproduced **exactly** by the mechanical rule, forcing his
stated direction even where the production Control pipeline itself stops earlier:

| Session | Forced direction | Josué's zone | Mechanically selected? | Control's own outcome at 09:00 |
|---|---|---|---|---|
| EURUSD 2016-03-14 | bullish | D1 `[1.10349, 1.10803]` | **yes, exactly** | `NO_ACTIVE_CRT` |
| EURUSD 2019-08-27 | bearish | H4 `[1.11242, 1.11319]` | **yes, exactly** | `NO_SWEEP_BY_1300` |

For 2016-03-14, the rule additionally selected an H4 zone `[1.09861, 1.11364]` (age 2, straddling
the 05:00 high) alongside Josué's D1 zone (age 1, beyond the 05:00 low) — both are kept
simultaneously, as the protocol allows up to one zone per timeframe. Charts:
`charts/selection_EURUSD_2016-03-14.png`, `charts/selection_EURUSD_2019-08-27.png`.

A real implementation defect was caught by this exact check before it was fixed: the D1 zone's own
formation-close timestamp convention (`fvgf.zones.build_daily_ohlc_series` stores the candle's
CLOSE directly, not its open) was initially mishandled the same way as H4's open-based convention,
double-counting 24h and pushing a Friday close onto a Saturday — silently dropping the zone. Fixed
in commit `c0d3840`, with a regression test; re-running this exact check afterward is what produced
the two "yes, exactly" matches above.

## 2. Zone selection and touch, descriptive (real run, 739 reached-check sessions)

| | count |
|---|---|
| 0 selected zones | 8,982 (of 9,267 evaluable sessions; most sessions never reach the touch check at all) |
| 1 selected zone | 241 |
| 2 selected zones | 65 |
| opened the window already inside a selected zone | 183 |
| already fully filled before 09:00 | 135 |

Touch source, among the 139 sessions that DID register a qualifying touch:

| touch source | count |
|---|---|
| H4 only | 125 |
| D1 only | 10 |
| both (same bar) | 4 |

No-touch reason, among the 600 sessions that reached the check but did not pass:

| reason | count |
|---|---|
| no qualifying zone at all | 433 |
| a zone was selected but never touched by confirmation | 129 |
| touched, but only after confirmation (too late to count) | 38 |

Touch order, among the 139 touched sessions:

| order | count |
|---|---|
| sweep before touch | 81 |
| same M15 bar (order unresolved) | 33 |
| touch before sweep | 25 |

**Opening-inside-a-zone assumption dependence**: of the sessions with at least one selected zone,
**110** have their gate outcome (pass vs. fail) determined by the strict "exit-then-reentry"
assumption rather than the lenient "opening inside counts immediately" alternative — a
substantial fraction of this rule's own selectivity rides on that one research assumption.

## 3. Staged breakdown (descriptive; one pre-registered primary variant, S9)

Each stage adds exactly one decision on top of the last. Stage 1 and stage 5 are reused verbatim
from already-computed, previously-reported results (never recomputed here); stages 2-4 are
computed directly against the real 2015+ history, holding the touch rule at the lenient
first-overlap convention throughout (so the stage-4-to-5 delta isolates S5's strict assumption
alone).

| Stage | Rule added | Sessions reaching the check | Passed | Pass rate |
|---|---|---|---|---|
| 1 | Unrestricted historical zones (any known zone, any age) — the prior lab's own rule | 739 | 736 | 99.6% |
| 2 | + five-session age limit | 739 | 318 | 43.0% |
| 3 | + newest-per-timeframe selection | 739 | 256 | 34.6% |
| 4 | + location eligibility (no distance buffer) | 739 | 249 | 33.7% |
| 5 | + S5's fresh-touch (strict exit+reentry) handling — the complete primary variant | 739 | 139 | 18.8% |

**The five-session age limit is, by far, the single decision that drives this rule's selectivity**:
it alone drops the pass rate from 99.6% to 43.0% (a 56.6-point fall) — almost all of the
unrestricted rule's near-vacuous coverage comes from zones older than five trading sessions that
Josué's own rule was never meant to allow. The strict fresh-touch assumption (stage 4 -> 5) is the
second-largest driver (-14.9 points). Location eligibility (stage 3 -> 4) barely moves the needle
on its own (-1.0 point) — nearly every zone that survives the age limit and the newest-per-
timeframe selection is already on the correct side of the 09:00 open.

**One pre-registered expectation in S9 turned out to be wrong, and is corrected here rather than
re-litigated in the protocol**: S9 predicted that collapsing to the newest-qualifying-zone-per-
timeframe (stage 2 -> 3) "changes nothing about whether a session has a touch opportunity," since
any zone that would have been touched still exists somewhere in the unrestricted candidate pool.
That assumption is false when a timeframe has MORE THAN ONE age-eligible zone and the touch lands
on the older one, not the newest: collapsing to a single zone per timeframe discards that older
zone's own touch opportunity along with it. Empirically, this costs **62 sessions** (318 -> 256,
an 8.4-point drop) — a real, measured effect, not the zero the protocol anticipated.

## 4. Paired comparison (S10, primary metric)

**Primary metric**: net R per common evaluable instrument-session, Variant minus Control,
date-block bootstrap (5,000 resamples, seed `20261201`).

| | full population | unambiguous subset (excludes `CRT_DIRECTION_CONFLICT`/`state_uncertain`) |
|---|---|---|
| n date-blocks | 3,096 | 3,084 |
| point estimate, total R difference | **-12.88R** | **-14.98R** |
| 95% bootstrap CI | [-65.36R, +37.65R] | [-66.56R, +34.30R] |

The confidence interval straddles zero — this result does not reach conventional statistical
significance at the pooled, 3-symbol, 11-year level — but the point estimate is unambiguously
negative and economically large relative to Control's own total realized edge (+0.53R closed,
EURUSD alone; the pooled Control total across all three symbols is positive but modest, see §5).

**Excluded trades, split exactly as required** — never conflated:

| | count | Control R |
|---|---|---|
| filled trades Control took that this gate now rejects | **250** | **+12.88R** (real foregone value) |
| signals the gate rejects that Control never filled anyway (RR floor / unfilled order) | **350** | 0 (zero R either way) |
| new trades this gate adds that Control did not take | **0** | 0 (pure subset gate, by design) |

The entire -12.88R point estimate is accounted for exactly by the 250 excluded filled trades'
own Control R (sum = +12.8766R, matching the point estimate's magnitude to five decimal places) —
Josué's gate adds nothing Control did not already have, and removes 250 of Control's 300 filled
trades, worth +12.88R, while keeping only 50.

## 5. Outcome, by instrument and overall

| Symbol | Control closed / net R / win rate / max DD | Variant closed / net R / win rate / max DD |
|---|---|---|
| EURUSD | 98 (+1 open) / **+0.19R** / 36.7% / 13.82R | 17 / **-17.08R** / **5.9%** / 17.08R |
| USDCAD | 106 / **-3.96R** / 34.0% / 15.24R | 17 / **+4.46R** / 47.1% / 4.37R |
| AUDUSD | 95 / **+4.30R** / 37.9% / 11.81R | 16 / **+0.28R** / 37.5% / 3.95R |
| **Pooled** | 299 (+1 open) / **+0.53R** / 36.1% / 21.83R | 50 / **-12.34R** / 30.0% / 16.88R |

The pooled paired result is driven almost entirely by **EURUSD**: the Variant's own 17 EURUSD
trades win only **1 in 17** (5.9%), averaging **-1.00R per trade** — essentially a full stop on
nearly every trade this gate keeps for that symbol — while USDCAD and AUDUSD are roughly
neutral-to-slightly-worse on their own, smaller trade counts. This is not simply "fewer trades,
same edge": the kept EURUSD trades perform markedly worse than Control's own EURUSD average
(mean R/closed trade +0.00196), not merely fewer of the same quality.

By year (pooled, net R per evaluable session):

| Year | Control | Variant |
|---|---|---|
| 2015 | -3.43 | -1.44 |
| 2016 | -4.45 | -1.46 |
| 2017 | -0.91 | -3.80 |
| 2018 | -5.26 | -6.76 |
| 2019 | -3.15 | +1.61 |
| 2020 | +13.73 | +4.85 |
| 2021 | -6.11 | -1.49 |
| 2022 | +5.89 | -3.29 |
| 2023 | -14.16 | -3.54 |
| 2024 | +10.47 | +3.85 |
| 2025 | +3.50 | +2.42 |
| 2026 (partial) | +4.40 | -3.29 |

No single year of the Variant's own trade count (3-6 closed trades/year across all three symbols
combined) is large enough to draw a year-by-year conclusion on its own; the pooled 11-year result
above is the only one with enough closed trades (50) to be worth reading at all, and even that is
well short of the sample size this filter would need for a confident verdict either way.

## Two plain answers

**Did the mechanical rule select the zones Josué would have marked?** Yes, exactly, on both of the
two reviewed sessions — his stated D1 zone on 2016-03-14 and his stated H4 zone on 2019-08-27 were
each reproduced bound-for-bound by the mechanical rule (`docs/01-protocol.md` S2-S4), after a real
implementation bug in the D1 close-timestamp handling was caught and fixed by this very check
before any outcome was computed (commit `c0d3840`).

**What happened to the trades when only those zones counted?** The gate removed 250 of Control's
300 filled trades (worth +12.88R it would otherwise have kept) and added none, while keeping only
50 trades that performed markedly worse on their own (-12.34R net, 30% win rate) than Control's
average — concentrated almost entirely in EURUSD, where the 17 kept trades won only once. The
paired point estimate is net negative (-12.88R total across the full population), though the 95%
bootstrap CI [-65.36R, +37.65R] does not exclude zero at this sample size. **Requiring a fresh
touch of one of Josué's two selected zones did not identify a better subset of this strategy's
trades; if anything, on this data, it removed value without adding any.**

## Artifacts

- Protocol: `docs/01-protocol.md` (commit `4eaf930`)
- Implementation: `fvgsel/zones.py`, `fvgsel/session.py`, `fvgsel/orchestrate.py`
- Tests (15, all passing): `tests/`
- Stats: `fvgsel_stats/report.py`, `compare_versions.py`, `staged_breakdown.py`,
  `chart_selection_check.py`, `charts.py`
- Charts: `charts/selection_EURUSD_2016-03-14.png`, `charts/selection_EURUSD_2019-08-27.png`,
  `charts/retained_setup.png`, `charts/rejected_setup.png`
- Raw results (gitignored, regenerable): `artifacts/fvgsel_*.json`
