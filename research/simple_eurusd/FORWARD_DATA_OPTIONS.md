# EUR/USD Forward Data Options

**Purpose**: Evidence gate and data-source reference for validating frozen Wave 1/2 rules
after the 2026-11-12 MT5 data cutoff. Read-only research — no code changed, no data downloaded.

**Date compiled**: 2026-12-02 (revised 2026-12-02 ×3)
**Spec governed by**: `WAVE2_SPEC.md` SHA-256 `eb233558fdde5bdb972cea8fa2aef206209950115aa0bc9f8c381db36a71f5b5`

---

## 1. What "independent validation" actually requires

`WAVE2_SPEC.md` §"Exploratory Label and Promotion Criteria" lists three gates before any
Wave 1/2 rule can be promoted from exploratory to provisional:

1. **Fresh forward evidence** — at least 6 months of live paper-trading records *after*
   2026-11-12 with verified execution timestamps.
2. **Event-calendar filter verification** — re-run the same backtest with ±12 h tier-1
   event exclusions and confirm the edge is not driven by gap-around-news fills.
3. **Tick/bid-ask validation for W1** — W1's minimum gross target is 7.5 pips; tick-level
   or bid/ask spread data is required to validate spread assumptions for M15 intraday
   execution.

**Gate 1 requires a prospective paper-trade log that cannot be satisfied by any historical
data download.** It requires logging entry signals in real time — after the signal bar's
data is finalized from a live feed, and before the first subsequently observed quote is
selected as the simulated entry — then recording fills and exits as they occur, with
wall-clock timestamps at each step. If capture begins on 2026-12-02 (the date of this
document), the first logged signal is at the earliest on 2026-12-02 and the minimum
six-month completion window ends no earlier than **2027-06-02**. The exact gate date
advances to the first actual logged signal's date plus six calendar months.

**Gate 2 can be evaluated over the existing historical data** by re-running the backtest
with an event-calendar filter applied to the 2003–2026 corpus. This does not make the
sample independent (the history was already inspected during rule design), but it does
answer whether the edge persists when tier-1 events are excluded from the in-sample
record. Gate 2 therefore requires both: (a) the in-sample calendar-filter rerun to check
for news-driven contamination, and (b) the same filter applied to the ongoing paper-trade
log to maintain consistency.

**Gate 3 (W1 spread)** can be addressed with a targeted, one-time historical data
acquisition described in Section 5.

**Prospective validation vs. another backtest**: running the Wave 1/2 rules over the
existing 2003–2026 corpus or any sub-period of it is a backtest over already-inspected
history. Any new run over that corpus is in-sample relative to the exploratory design
process and cannot count toward Gate 1. Extending the MT5 CSVs with fresh post-2026-11-12
bars and running the rules produces new trade observations on previously unseen price
action, but only signals logged prospectively — with Phase 1 written and durably
acknowledged before the entry quote is selected — count toward the forward evidence gate. A script that back-fills trade results from a full
accumulated CSV after the fact does not satisfy Gate 1.

---

## 2. The two validation tracks — do not conflate

This repository contains two separate experiment families with different data sources,
cutoffs, and pipeline layers. Any data acquisition or forward-collection plan must be
scoped to exactly one track.

| Track | Rules | Pipeline | Data source | Data cutoff |
|---|---|---|---|---|
| **Wave 1/2 lab** (this document) | H1–H5, W1–W4 (pure price-action OHLC) | `research/simple_eurusd/wave2.py`, `audit_hypotheses.py` | MT5 CSVs on `D:\Josué\Desktop\data\` | 2026-11-12 23:45 (inferred UTC, M15) |
| **CRT detector (Dukascopy V1)** | Full CRT/ICT signal detection pipeline | `research/dukascopy_eurusd_gbpusd/` | Dukascopy JForex M1 Bid CSV | 2026-08-19 23:59 EET |

The CRT detector experiment used a Dukascopy account and JForex exports; its prior
input files are deleted (confirmed: `D:\Josué\Documents\dukascopy-original-2026-09-21\`
no longer exists). The Wave 1/2 lab used the separate MT5-format CSVs on the Desktop and
has no dependency on the Dukascopy files.

---

## 3. Existing local data inventory

### 3.1 MT5 OHLC CSVs — primary pipeline data

**Location**: `D:\Josué\Desktop\data\`

**How established**: direct filesystem inspection (`ls`) confirmed the files are present;
`head -5` confirmed the column format; `tail -3` confirmed the last bar timestamps; `wc -l`
produced the exact line counts, including the header line.

| File | First bar | Last bar | Data rows (excl. header) |
|---|---|---|---|
| `EURUSD_D1_200305050000_202611120000.csv` | 2003-05-05 | 2026-11-12 | **7,361** |
| `EURUSD_H4_200305050000_202611122000.csv` | 2003-05-05 00:00 | 2026-11-12 20:00 | **37,969** |
| `EURUSD_M15_200305042100_202611122345.csv` | 2003-05-04 21:00 | 2026-11-12 23:45 | **587,607** |

**Format** (confirmed from header + first rows of each file):

```
<DATE>	<TIME>	<OPEN>	<HIGH>	<LOW>	<CLOSE>
2026.11.12	23:30:00	1.10528	1.10532	1.10504	1.10508
```

Tab-separated. Six columns: date, time, open, high, low, close. No bid/ask split. No
volume. No tick granularity. **Price type unknown**: the file format contains no metadata
indicating whether these values are bid, ask, mid, or some other construction. The MT5
platform can export multiple price types; the specific type used for these files is not
recorded in them. Timezone: inferred UTC from session-boundary patterns in `WAVE2_SPEC.md`
§"Timezone Reference" — not confirmed by source metadata. SHA-256 hashes frozen in
`WAVE2_SPEC.md` §"Implementation Notes".

**Gap to fill**: 2026-11-13 00:00 (inferred UTC) through present and ongoing.

### 3.2 JForex4 binary cache — not usable by existing pipeline

**Location**: `D:\Josué\Documents\JForex4\.cache\EURUSD\`

**How established**: `find` with `-name "*.bi5"` and `ls` of year/month/day subdirectories.

| Data type | File pattern | Coverage | File count |
|---|---|---|---|
| M1 bid candles | `YYYY/MM/DD/BID_candles_min_1.bi5` | 2022-07 to 2026-08-21 | ~375 |
| H1 bid candles | `YYYY/MM/BID_candles_hour_1.bi5` | 2021-02 to 2026-08 | (monthly) |
| H1 ask candles | `YYYY/MM/ASK_candles_hour_1.bi5` | 2025-07 to 2026-08 | (monthly) |
| Tick data | `YYYY/MM/DD/##h_ticks.bi5` | 2026-08-13 only (22 files) | 22 |

**Format**: Dukascopy bi5 — LZMA-compressed binary. Per Dukascopy developer community
documentation (not independently verified here), tick bi5 records contain: `uint32`
(ms offset from hour start), `int32` (ask, relative units), `int32` (bid, relative units),
`float32` (ask volume), `float32` (bid volume). The tick files therefore contain both bid
and ask per tick in principle, but the binary format cannot be parsed by the existing CSV
adapter and the format claim is not verified by an actual decode during this session.

**Important**: the bi5 cache is not an independent confirmation of anything. It is
populated by JForex chart browsing and is a derivative of Dukascopy's own server data
cached locally during the session that produced the original M1 CSV export. The H1 ask
candles (2025-07 to 2026-08) show that ask-side data was cached for the instrument and
period, but only at H1 granularity and only through August 2026.

The existing adapter at `research/dukascopy_eurusd_gbpusd/adapter.py` handles only the
JForex CSV export format (`Time (EET),Open,High,Low,Close,Volume`). It cannot read bi5.

### 3.3 JForex4 platform — installed; account status unverified

**Location**: `D:\Josué\Documents\JForex4\JForex4.exe`

**How established**: direct filesystem inspection confirms the executable is present. The
prior export documented in `openspec/explore/dukascopy-jforex-download-receipt-2026-09-21.md`
used a **demo** account:

- Instrument: EURUSD, 1-minute interval, Bid offer side, EET timezone
- Window: 2022-08-08 to 2026-08-19
- File: 88,625,458 bytes, 1,509,415 rows, SHA-256
  `F43EC0BE4CD09F5BE0D0B957C9EC87E8E9544C22760A6ACF9C2BB677BD2832E6`
- Download was verified byte-for-byte reproducible on a second run the same day
- **Those files are now deleted** (confirmed: directory not present)

**Account status**: the download receipt states the account was a demo account as of
2026-09-21. Whether it remains active and whether the Historical Data Manager interface
in JForex4 version 4.8.18 still functions as documented cannot be confirmed without
launching the application. The demo account may require re-registration or re-authentication.

---

## 4. Data-source options for post-2026-11-12 fresh OHLC (Gate 1)

### 4.1 Same MT5 broker export (recommended for OHLC continuation)

**What it provides**: D1, H4, M15 files in the identical column format and inferred UTC
timezone as the existing Desktop CSVs. No pipeline changes are required to ingest them.
SHA-256 of new files can be tracked in a separate provenance document.

**How the existing files were produced**: MT5 → History Center → export. The live scanner
(`scanner/`) uses `EURUSDm` (a symbol suffix associated with Exness micro-lot accounts),
which is the strongest available indirect signal that the Desktop CSVs came from an Exness
MT5 account. This is an inference from one artifact outside the data files themselves; the
actual broker and account are unconfirmed by any metadata in the CSV files.

**Coverage**: depends on the broker. If the source is Exness, their MT5 server history
typically extends back to at least 2003 and is updated continuously.

**Limitations**:
- Price type unconfirmed: the file contains OHLC values with no metadata indicating bid,
  ask, or mid. Any continuation export must use the same MT5 export settings as the
  original to maintain series consistency.
- Timezone metadata absent: same inferred UTC limitation as existing files.
- Broker identity unconfirmed: requires owner to identify and access the original account.

**Data export itself requires no code changes.** A prospective signal-logging process (see
Section 6) requires new code regardless of the data source.

**Provider link**: the MT5 History Center export interface is part of the MetaTrader 5
desktop application. MetaQuotes documentation is at
`https://www.metatrader5.com/en/terminal/help/startworking/history` — note that
MetaQuotes pages can be reorganized; verify at time of access.

### 4.2 Dukascopy JForex re-export

**What it provides**: M1 bid OHLCV in EET timezone from any date range through the
current date (subject to account access — see §3.3). The existing adapter in
`research/dukascopy_eurusd_gbpusd/adapter.py` already handles this CSV format; aggregation
to M15/H4/D1 is implemented in `aggregate_ohlcv()`.

**Coverage**: Dukascopy's EURUSD M1 history goes back to at least 2003. The demo account
produced byte-reproducible exports on 2026-09-21 as documented. Current availability
cannot be confirmed without launching the application.

**Limitations for Wave 1/2 continuation**:
- **Data-source identity split**: the Wave 1/2 lab used an MT5 CSV with unknown price
  type and inferred UTC anchoring. A Dukascopy export is explicitly bid OHLCV in EET.
  These are different price series. Bar boundaries differ (EET session anchoring vs.
  inferred UTC anchoring), session-label inferences change, and the results cannot be
  directly appended to the existing CSV files. This path requires a new data-source
  identity and cannot be treated as a continuation of the existing lab data.
- Aggregation from M1 to M15/H4/D1 through the adapter is implemented but adds pipeline
  complexity not currently wired into the Wave 1/2 lab scripts.
- Covers bid side only; no ask prices in the M1 CSV export.
- Account requires login and may require re-authentication.

**How to export** (documented in `openspec/explore/dukascopy-jforex-download-receipt-2026-09-21.md`):
JForex4 → Historical Data Manager → select instrument, interval `1 Min`, offer side `Bid`,
timezone `EET` → set date range → export CSV.

**Official provider links**:
- JForex timezone documentation: `https://www.dukascopy.com/client/javadoc3/com/dukascopy/api/JFTimeZone.html`
- JForex4 desktop preferences (confirms EET default): `https://www.dukascopy.com/wiki/en/manuals/jforex4-desktop/preferences/`
- Dukascopy demo account: `https://www.dukascopy.com/swiss/english/forex/jforex/`

**Note on provider web access**: the Dukascopy historical data download page at
`https://www.dukascopy.com/swiss/english/marketwatch/historical/` redirected to the main
homepage during this research session. The download functionality described here is based
solely on the documented prior export; any access, account, or interface changes can only
be confirmed by launching JForex4 directly.

### 4.3 HistData.com (alternative, different timezone)

**What it provides**: EURUSD M1 OHLCV in fixed EST (UTC−5, no DST adjustment). Last
updated date shown on the site was 2026-11-16 at the time of this session's page fetch.
Data goes back to 2000.

**Direct link**: `https://www.histdata.com/download-free-forex-historical-data/?/metatrader/1-minute-bar-quotes/EURUSD`

**Limitations**:
- EST fixed timezone is not the same as the inferred UTC of the existing MT5 CSVs. Any
  session-based rule (kill zones, H4 bar anchors) requires a timezone conversion step
  before the data can feed the existing scripts.
- **Price type**: the GitHub mirror at `https://github.com/philipperemy/FX-1-Minute-Data`,
  which re-publishes HistData in normalized form, labels columns as `BidOpen`, `BidHigh`,
  `BidLow`, `BidClose` — indicating bid-side pricing. This cannot be confirmed without
  downloading a file from HistData directly; this session did not download any files.
- HistData's data provenance is not independently published; it cannot be treated as a
  cross-independent confirmation of the MT5 series.
- Monthly files; automating daily updates requires scripting. Data from 2026-11-17 onward
  was not yet available as of the research date.

**Pricing**: free for manual monthly downloads. Automated access is offered at a fee
listed on the site (stated as approximately $7 USD/month on the page content fetched).
Pricing may change; verify at `https://www.histdata.com` before relying on any cost figure.

---

## 5. Bid/ask spread data for W1 cost validation (Gate 3)

W1 (`WAVE2_SPEC.md` §"W1") requires a minimum gross target of 7.5 pips (OR width 5 pips
× 1.5 multiplier). The spec explicitly states: "Tick-level or bid/ask spread data is
required to validate spread assumptions for M15 intraday execution."

The cost sensitivity table from `WAVE2_REPORT.md`:

| Cost (pips roundtrip) | W1 test-period mean net pips/trade |
|---|---|
| 0.0 | +1.5452 |
| 1.3 | +0.2452 |
| 2.0 | −0.4548 |
| 3.0 | −1.4548 |

W1's conclusion depends entirely on whether the realistic roundtrip cost falls below or
above 1.3 pips. Any available spread data can narrow this uncertainty but cannot determine
the spread faced under the original MT5 source, which is unknown.

### 5.1 JForex tick CSV export — preferred but unverified capability

**What it would provide**: raw tick quotes with both bid and ask prices per quote change,
at millisecond precision. Computing `spread_pips = (ask − bid) × 10 000` from tick data
directly measures the quoted spread at any moment.

**Capability status**: **unverified**. The download receipt at
`openspec/explore/dukascopy-jforex-download-receipt-2026-09-21.md` documents only M1 Bid
OHLCV exports — it explicitly notes "No Ask files were requested." A tick CSV export with
both sides has never been performed from this installation. The JForex Historical Data
Manager is known to offer tick-granularity exports (this is documented in Dukascopy's
platform, and 22 hourly tick bi5 files are present in the local cache for 2026-08-13),
but whether the export produces a CSV with separate bid and ask columns, what the exact
column layout is, and whether the demo account provides tick export at all, are unconfirmed.

**Expected export path** (unverified): JForex4 → Historical Data Manager → EURUSD →
interval `Tick` → offer side `Both` → set date range → export CSV. Confirm the actual
column layout from the first exported file before writing any parser.

**Coverage**: Dukascopy maintains EURUSD tick history from at least 2003 to the current
date, inferred from the bi5 cache structure covering 2021–2026.

**Code delta**: the existing adapter handles M1 bid OHLCV CSV. A tick export with two
price columns would have a different layout and requires a new parser. Approximate scope
is ~50 lines once the actual export format is confirmed.

**Cross-provider limitation**: this would measure the spread on the Dukascopy feed, not
on the MT5 source broker. The MT5 source broker is unknown; the direction and magnitude
of any spread difference between Dukascopy and the actual execution environment cannot be
determined. The measurement narrows the question (it rules out some cost scenarios as
empirically implausible for any ECN-adjacent EUR/USD feed) but cannot directly validate
the cost assumptions for the original data source. No claim is made about typical
Dukascopy spread values or their relationship to the unknown MT5 broker spread.

**Demo vs live feed**: the account is a demo account. Whether Dukascopy demo tick data
matches the live feed in spread distribution is not confirmed by any evidence in this
session.

**Recommended sample**: 3–6 months restricted to the 13:00–17:00 UTC window (W1's
London-NY overlap zone), after confirming the tick export is functional.

### 5.2 HistData.com tick data

**What it provides**: described on their site as "tick data quotes" for EURUSD, available
in generic ASCII and NinjaTrader formats. Last updated date 2026-11-16.

**Direct link**: `https://www.histdata.com/download-free-forex-historical-data/?/generic-ascii/tick-data-quotes/EURUSD`

**Limitation**: based on the philipperemy GitHub mirror and page-content analysis during
this session, HistData tick files appear to contain bid prices only. The NinjaTrader
format offers separate "Bid Quotes" and "Ask Quotes" files, but these appear to be
1-second aggregated bars rather than true per-tick bid/ask pairs. Neither the exact format
nor the bid+ask availability can be confirmed without downloading a sample file. This
session did not download any files. Do not rely on HistData tick data for W1 spread
validation until a sample is inspected and both columns are confirmed present.

### 5.3 TrueFX

TrueFX (`truefx.com`) was a provider of free institutional bid/ask tick data for major FX
pairs. During this research session the domain returned a JavaScript-heavy page with no
readable content. Its current operational status, data availability, format, and terms are
unconfirmed. No claim is made about TrueFX's current capabilities.

---

## 6. Forward paper-trade collection plan (Gate 1)

This plan satisfies Gate 1 by producing a prospective paper-trade log. It makes no live
orders and requires no broker account activity beyond data export. **Gate 1 collection cannot start until a live or near-real-time feed that makes closed-bar
data available at the boundary is confirmed accessible.** If no such feed is confirmed,
collection has not started and there is no current gate date.

### 6.1 Gate date

The six-month window begins on the date the first valid signal is logged — not on the
data cutoff date. If the first confirmed signal is logged on 2026-12-02 (earliest possible
if live-feed setup is complete today), the minimum gate closes on **2027-06-02**. Without
a confirmed live feed and a first logged signal, 2027-06-02 is a conditional lower bound
only; there is no current gate date.

### 6.2 Why periodic OHLC exports cannot support prospective logging

For any rule using a next-bar-open entry convention, the signal fires on bar N's close
and the backtested entry is bar N+1's OHLC open. In an OHLC series the signal-bar close
and the next-bar open share a single boundary timestamp — there is no gap between them.
Quotes for the new bar begin arriving immediately at that boundary.

A periodic OHLC export — whether performed daily or weekly — is performed well after the
boundary. The file therefore contains bar N's close data alongside bar N+1 and subsequent
bars' data. Any script reading that file and writing a "Phase 1 pre-entry record" cannot
establish causal ordering between signal computation and the entry-bar data: both are
already present together.

This applies to all Wave 1/2 rules without exception:

- **H1, H4, H5, W1** — M15 source. W1's signal boundary is 13:45 UTC; any export
  performed after 13:45 already contains the 14:00 open alongside the 13:45 close.
- **H2, W2, W3, W4** — H4 source. The boundary is later in the day but the constraint
  is identical.

Periodic OHLC exports extend historical coverage and are suitable for in-sample reruns,
but they cannot serve as the data feed for prospective paper-trade logging.

### 6.3 Forward execution variant — required design

Prospective Gate 1 logging requires a live or near-real-time quote/bar feed that makes
closed-bar data available at the boundary. The design is a **forward execution variant**:
it predeclares how it differs from the backtested execution convention and maintains that
declared difference consistently across every logged signal.

**Required components**:

1. **Live/near-real-time closed-bar data source** — a feed that makes bar N's finalized
   OHLC data available at or immediately after the boundary timestamp. This may be a
   polling loop that detects the new bar on each tick (e.g., `MetaTrader5.copy_rates_from_pos()`
   polled on a timer), a WebSocket push, or a platform callback such as JForex's
   `IBar.onBarClose()`. Whether the MT5 Python API provides a native bar-close callback or
   requires polling is not confirmed from official documentation — verify before
   implementation.

2. **Signal evaluation on bar finalization** — after bar N data is received and confirmed
   complete, run the rule logic. For W1, this is the 13:45 UTC M15 boundary. For
   W2/W3/W4, the last H4 boundary of the trading day.

3. **Phase 1 record written and durably acknowledged before selecting the entry quote** —
   after signal evaluation, write the Phase 1 record and flush/fsync (or commit to an
   append-only store) before reading or acting on any subsequent quote. The entry quote is
   then defined as the first quote received after that acknowledgement completes, even if
   other quotes arrived during computation or logging.

4. **Phase 2 record at first post-acknowledgement quote and at exit** — the first quote
   received after Phase 1 is durably acknowledged is used as the simulated entry price.
   This is a declared departure from the backtest convention (which used OHLC next-bar-open).
   The departure is recorded in the log and applies to all forward signals.

**Phase 1 signal record** (written and durably acknowledged before the entry quote is selected):

| Field | Type | Description |
|---|---|---|
| `rule` | string | Rule ID: `H1`, `H2`, `H4`, `H5`, `W1`, `W2`, `W3`, `W4` |
| `signal_bar_time` | ISO-8601 UTC | Timestamp of the bar whose close generated the signal |
| `entry_time_expected` | ISO-8601 UTC | Expected next-bar open timestamp (OHLC convention reference) |
| `stop_price` | float | Stop-loss level as computed by the rule |
| `target_price` | float | Take-profit level as computed by the rule |
| `direction` | int | +1 (long) or −1 (short) |
| `signal_logged_at` | ISO-8601 UTC wall clock | Local system clock at the moment Phase 1 is written |
| `signal_acknowledged_at` | ISO-8601 UTC wall clock | Local system clock when durable write (fsync/commit) completes; entry quote must arrive after this |
| `bar_data_received_at` | ISO-8601 UTC wall clock | Local system clock when bar N data was received and confirmed complete |

**Phase 2 fill and exit record** (appended after Phase 1 is acknowledged):

| Field | Type | Description |
|---|---|---|
| `entry_price` | float | First quote received after `signal_acknowledged_at` (bid/ask midpoint or bid) |
| `entry_quote_at` | ISO-8601 UTC | Feed timestamp of the quote used as simulated entry |
| `entry_quote_arrival_at` | ISO-8601 UTC wall clock | Local system clock when that quote arrived; must be ≥ `signal_acknowledged_at` |
| `entry_convention` | string | Always `live_first_quote_post_ack` — predeclared departure from OHLC next-bar-open |
| `exit_time` | ISO-8601 UTC | Timestamp of the bar that triggered exit |
| `exit_price` | float | Price at exit (stop, target, or time-exit) |
| `exit_reason` | string | `stop`, `target`, `time_exit` |
| `gross_pips` | float | (exit_price − entry_price) × direction × 10 000 |

The Phase 1 and Phase 2 records are linked by `rule` + `signal_bar_time`.

### 6.4 Independence limitations

**A local system clock and log file do not constitute independent timing proof.**
`signal_logged_at` records the local system clock, which is unwitnessed and cannot be
audited without access to that machine at that moment.

**Git commit timestamps are not an independent anchor.** A local commit sets the timestamp
from the committing machine's clock, which may be incorrect or manually set. `git commit
--date=<past>` allows explicit backdating. A push to a remote hosting service adds a
server-side `pushed_at` timestamp the author cannot retroactively alter, but this only
bounds the signal to "some time before the push" — not "before the entry bar opened"
unless the push itself completed before the entry bar's expected open time.

**What would constitute credible timing evidence**:
- A push to a remote repository completed and acknowledged (server-side `pushed_at`)
  before `entry_quote_arrival_at`, visible in the hosting service's event log
- An RFC 3161 trusted timestamp applied to the Phase 1 record at `signal_acknowledged_at`
- A second-party witness with their own independent clock who observed the Phase 1 record
  acknowledged before the entry quote arrived
- A preregistration service (AsPredicted.org, OSF) that records a hash of the signal
  record with a server-side timestamp before the entry quote is selected

A local append-only log is falsifiable — a reviewer can verify that `signal_acknowledged_at`
precedes `entry_quote_arrival_at`, that Phase 2 was not written before Phase 1, and that
the `entry_convention` field consistently records the declared departure — but it is
materially weaker than a registered or externally witnessed timestamp.

### 6.5 Implementation prerequisite

Gate 1 collection cannot begin until one of the following is confirmed available:

1. MT5 Python API (`MetaTrader5` package) with an active broker connection; bar finalization
   is likely derived by polling (not a native callback — verify)
2. JForex real-time strategy callback, e.g., `IBar.onBarClose()` (requires a funded or
   demo live-data subscription)
3. Any other near-real-time EUR/USD quote source that makes closed M15 and H4 bar data
   available at the boundary timestamp

The existing `wave2.py` rule logic can be reused. The new event-loop wrapper (approximately
100–150 lines) detects bar finalization, evaluates the rule, durably writes and acknowledges
Phase 1, then records the first post-acknowledgement quote as the simulated entry. This
code cannot be written without knowing the feed API; the scope estimate is conditional on
provider choice.

---

## 7. Limitations and open uncertainties

1. **Timezone unverified**: the MT5 CSVs carry no timezone metadata. The UTC inference
   in `WAVE2_SPEC.md` is consistent but not proven from the data files alone. All
   session-based rule results depend on this inference. A fresh MT5 export from the same
   broker with explicit timezone documentation would resolve this permanently.

2. **MT5 source broker unconfirmed**: the scanner recipe references `EURUSDm` (associated
   with Exness micro-lot accounts), but this is an inference from one artifact outside
   the data files. The continuation export must come from the same broker using the same
   export settings to maintain series consistency.

3. **Price type unknown**: the existing CSV files contain no metadata indicating bid, ask,
   or mid pricing. The same uncertainty applies to any continuation export unless the
   broker confirms the export type in writing.

4. **JForex tick export unverified**: a tick CSV export with both bid and ask columns has
   never been performed from this installation. The expected format is based on indirect
   evidence (bi5 cache structure, Dukascopy developer community documentation). Verify the
   actual export format before writing a parser.

5. **Cross-provider spread**: any Dukascopy tick measurement reflects Dukascopy's feed,
   not the original MT5 broker's feed. The relationship between the two is unknown. The
   measurement can narrow down plausible cost scenarios but cannot directly validate the
   cost assumptions for the original data source.

6. **Demo account**: the JForex account is a demo. Demo feed data may differ from the
   live feed in spread distribution, quote timing, or availability. No evidence from this
   session confirms or denies the degree of difference.

7. **Gate 1 is a process gate**: no historical data download satisfies it. The minimum
   completion date advances with every day collection is delayed.

8. **Gate 2 in-sample caveat**: running the event-calendar filter over the existing
   2003–2026 corpus answers whether the edge persists without news events, but cannot
   make that corpus independent. The in-sample result informs, it does not confirm.

9. **W3 Sunday reference bars**: 277 of 647 W3 trades (from the 2003–2026 backtest) used
   a Sunday `i-2` D1 bar. The spec acknowledges this. The paper-trade log will continue
   to include such trades; they should be flagged in any forward analysis.

10. **HistData tick format unconfirmed**: not downloaded during this session. Do not rely
    on HistData tick data for W1 spread validation until a sample file is inspected and
    confirmed to include both bid and ask columns.

---

## 8. Summary

| Goal | Recommended path | Data export code delta | Additional code required |
|---|---|---|---|
| Post-2026-11-12 OHLC continuation (in-sample reruns only) | Same MT5 broker re-export (D1/H4/M15) | None (manual export) | None — periodic export is NOT sufficient for prospective logging |
| Prospective paper-trade logging (Gate 1 process) | Live/near-real-time feed making closed-bar data available at the boundary (MT5 polling or JForex callback) | N/A — requires live feed, not file export | ~100–150-line event-loop wrapper (provider-dependent) |
| W1 bid/ask spread (Gate 3) | JForex4 tick CSV export — verify capability first | None (manual export) | ~50-line parser once export format confirmed |
| Event-calendar filter (Gate 2 in-sample) | Re-run `wave2.py`/`audit_hypotheses.py` with event mask | None | ~30–50-line event filter + rerun |
| CRT detector continuation (separate track) | New JForex M1 Bid export from 2026-08-19 | None (manual export) | Existing adapter; new manifest file |

---

## 9. Required owner inputs

These are the inputs that cannot be inferred from available evidence and must be provided
before collection can begin:

1. **Which broker/provider produced the existing Desktop CSVs, and is that source still
   accessible** — without this, the continuation export source is unconfirmed. Identify
   the broker name and confirm the original MT5 platform can still be opened and used to
   export data with the same settings (symbol, timeframes, price type).

2. **Confirm JForex4 account is accessible and tick CSV export is available** — launch
   JForex4, verify login succeeds, open Historical Data Manager, and confirm the tick
   interval and both-sides offer option appear. Record the JForex version shown in the
   About dialog.

3. **Confirm whether a live or near-real-time EUR/USD quote or bar feed is accessible** —
   the MT5 Python API (`MetaTrader5` package) with an active broker connection, JForex
   real-time strategy callback, or any equivalent source that makes closed M15 and H4 bar
   data available at the boundary timestamp. Without a confirmed live feed, Gate 1
   collection cannot start and there is no current gate date.
