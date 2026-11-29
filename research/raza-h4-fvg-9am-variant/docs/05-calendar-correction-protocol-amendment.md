# Protocol Amendment 1 — Calendar Correction

**Dated and committed before any corrected trade outcome is computed**, per this lab's own
standing discipline (`docs/01-protocol.md`'s own framing). Amends `docs/01-protocol.md` only
where stated below; every other rule (strategy, instruments, evaluation window, costs, execution
model) is unchanged and still governs.

## What was wrong

Two independent calendar errors, found by review of the published baseline (`7e60f96`):

1. **The denominator counted non-trading calendar dates as sessions.** `raza_h4fvg/orchestrate.py`
   enumerated every NY calendar date from the first to the last M15 timestamp, one record per
   date, with no weekday filter. Of 13,002 total instrument-date records, 3,714 (28.6%) fall on a
   Saturday or Sunday NY calendar date, when no 09:00 NY FX session is ever scheduled.
2. **The two daily candles were selected by subtracting a fixed number of calendar days from the
   session date**, not by stepping back to the two most recently completed TRADING-day candles.
   `raza_h4fvg/daily_bias.py::daily_bias_for_session` computed `today_open = session_date - 2
   days`, `yesterday_open = session_date - 3 days`. For a Monday session date this opens the
   "today" candle at 17:00 NY on the preceding Saturday; for a Tuesday session date, on the
   preceding Sunday. Neither is a real daily-candle open, so the 96-bar M15 completeness check
   (`complete_candle_with_close`) always fails on those two weekdays and returns `None`, forcing
   `MISSING_DATA` -> `NO_DAILY_BIAS` on **every** Monday and **every** Tuesday in the sample,
   regardless of what the market actually did. Wednesday/Thursday/Friday session dates were
   unaffected: `session_date - 2`/`- 3` days lands on real weekdays for all three.

Verified directly against `artifacts/h4fvg_sessions_{EURUSD,USDCAD,AUDUSD}.json` (preserved at
`artifacts/baseline_7e60f96/` before any further run): 13,002 total records, 10,638
`NO_DAILY_BIAS`, of which 5,683 carry `reason=MISSING_DATA`; of those 5,683, exactly 1,857 fall on
a Monday and exactly 1,857 fall on a Tuesday — i.e. **every** Monday and **every** Tuesday in the
12-year, 3-pair sample, with no exception. 3,714 of the 13,002 total records (1,857 Saturdays +
1,857 Sundays) are weekend dates that should never have been enumerated as sessions at all.

## Corrected definitions

### Scheduled 09:00 NY session

A 09:00 NY FX session is scheduled on NY calendar date `D` if and only if `D.weekday() <= 4`
(Monday=0 .. Friday=4). Saturday and Sunday NY calendar dates are never scheduled sessions and are
never enumerated, never recorded under any outcome, and never counted in any denominator.

This is the same standing engineering convention already documented elsewhere in this repository
-- `audit/trader-algorithm-fidelity/engine.py::is_forex_weekend_ny` states it explicitly: "Standard
forex week closure: Friday 17:00 NY through Sunday 17:00 NY... no charter defines this boundary."
09:00 NY falls inside that closure on every Saturday (all day) and every Sunday (09:00 < the
17:00 NY week-open); it never falls inside it on Friday (09:00 < the 17:00 NY week-close). The two
conditions ("weekday <= 4" and "not inside the documented Fri-17:00..Sun-17:00 closure") agree
exactly for a 09:00 NY instant -- this amendment states the simpler, date-level form. The function
itself is not imported: `audit/trader-algorithm-fidelity/` is this experiment's own
`00-checkpoint-and-scope.md` read-only/"uninspected" boundary (the paused 30-session human pilot),
so the convention is restated independently in a new `raza_h4fvg/trading_calendar.py`, not pulled in as a
cross-experiment dependency.

### The daily candle pair (Step 1 of `docs/01-protocol.md`, corrected)

A daily candle, anchored to 17:00 NY close, can close only on a scheduled weekday (`weekday() <=
4`); its own open is always 17:00 NY on the single preceding calendar day (never two days back --
for a Monday close that preceding day is Sunday, the documented FX week-open, which is correct by
construction, not a special case).

Given a 09:00 NY session on date `S`, define:

- `close_date_1 = previous_trading_day(S)` -- step back one calendar day at a time from `S`,
  skipping Saturday/Sunday, until a weekday is reached.
- `close_date_2 = previous_trading_day(close_date_1)`.
- Candle 1 (`C_today`, the latest completed daily candle) spans `[17:00 NY (close_date_1 - 1
  day), 17:00 NY close_date_1]`.
- Candle 2 (`C_yesterday`, the preceding one) spans `[17:00 NY (close_date_2 - 1 day), 17:00 NY
  close_date_2]`.

Worked out: for an ordinary Wednesday/Thursday/Friday session date this reduces to exactly the
original `session_date - 2 days` / `session_date - 3 days` arithmetic (verified identical by
direct calculation for every non-Monday/Tuesday weekday) -- the amendment changes outcomes only on
Monday and Tuesday session dates:

| Session date `S` | `close_date_1` (`C_today`) | `close_date_2` (`C_yesterday`) |
|---|---|---|
| Monday | Friday | Thursday |
| Tuesday | Monday | Friday |
| Wednesday | Tuesday | Monday |
| Thursday | Wednesday | Tuesday |
| Friday | Thursday | Wednesday |

This is the ordinary case. Everything else in Step 1 (sweep/close classification, the
bullish/bearish/`NO_DAILY_BIAS` decision table) is unchanged.

### Weekends

Handled structurally, not as a data question: a Saturday/Sunday NY calendar date is never a
scheduled session (see above), so it is never evaluated, never classified, and never appears in
any count. This is the correction for Error 1.

### Documented holidays and shortened sessions

**No authoritative external FX holiday/shortened-session calendar is available in this offline
repository**, and none is fabricated here. This amendment does not hardcode a holiday list (no
Christmas, New Year's, Good Friday, etc. exception table). Consequently: a scheduled weekday
session (Monday-Friday) whose required daily-candle M15 data is structurally incomplete --
`complete_candle_with_close` returns `None` for `C_today` and/or `C_yesterday` -- is still
classified `MISSING_DATA`, exactly as the existing code already does for genuine data gaps, but
it is now understood and reported as a **data-quality exclusion requiring explicit review**, never
silently inferred to be a market holiday. The corrected report (`docs/06-...`) lists the full,
dated set of these weekday `MISSING_DATA` exclusions and quantifies them separately from ordinary
`NOT_INSIDE`/`NO_SWEEP`/`DOUBLE_SWEEP` no-bias outcomes, so a reader can independently check any of
them against an external calendar later. **A missing M15 bar alone is never treated as sufficient
evidence of a holiday by this code.**

### DST

`raza_h4fvg/daily_bias.py::_daily_open_utc` (and `causal_intrabar.ny_anchored_open_utc`, reused
throughout this lab) already builds the NY-local instant with `zoneinfo.ZoneInfo("America/New
York")` and converts to UTC, so standard-time/daylight-time transitions are resolved correctly by
the standard library, not by any fixed UTC offset in this code. No change was needed here; this
amendment adds a test (a weekend spanning the 2026-03-08 US "spring forward" transition) proving it
directly rather than assuming it, per `docs/01-protocol.md`'s own "verified, not assumed"
discipline.

### Incomplete history (start/end of sample)

Unchanged: if a required candle's open predates the earliest available M15 bar (or the series ends
before a candle can complete), `complete_candle_with_close` returns `None` and the session is
`MISSING_DATA`, same convention as every other data gap, reported the same way as any other
weekday exclusion.

## Unresolved calendar limitations (stated, quantified in the corrected report)

- This correction fixes the two calendar ERRORS (weekend-in-denominator, calendar-day vs.
  trading-day candle stepping). It does **not** add a holiday calendar, so it cannot by itself
  distinguish "the market was genuinely closed for a documented holiday on this weekday" from "the
  M15 history has an ordinary data gap on this weekday." Both surface identically as `MISSING_DATA`
  on a scheduled weekday session; the corrected report quantifies and dates every one of them so
  this limitation is visible, not hidden inside an aggregate percentage.
- No shortened-session (early-close) adjustment is made; a shortened session with a genuinely
  incomplete 96-bar M15 bucket is excluded the same way as any other `MISSING_DATA` weekday.

## Scope (unchanged)

Everything in `docs/01-protocol.md` not explicitly amended above stays fixed: instruments
(EURUSD/USDCAD/AUDUSD), the H4 sweep/FVG/close-inside requirement, the fresh post-13:00 M15 Model-1
search, the 15:00 deadline, the invalidation race, the RR floor (2.0), sizing/fills/exits/costs,
and the pre-declared small-sample stop condition. The daily-bias rule still compares exactly two
completed candles at the session's own 09:00 instant; it is never carried forward across sessions
until invalidated (that would be a different experiment, not authorized here).
