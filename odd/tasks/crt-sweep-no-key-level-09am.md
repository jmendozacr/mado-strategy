# crt-sweep-no-key-level-09am

Branch: `research/loss-pattern-discovery` (worktree:
`mado-strategy-research-loss-pattern-discovery`). New isolated lab:
`research/crt-sweep-no-key-level-09am/`. Test runner: `cd detector && uv run python -m pytest
../research/crt-sweep-no-key-level-09am/tests`; import-layering: `cd detector && uv run
lint-imports`.

## Specs

- **S1 (user request, verbatim)**: "Run an isolated research experiment on the existing
  `research/loss-pattern-discovery` line. Josué wants to test the following rule on EURUSD,
  USDCAD and AUDUSD: use the last observable daily CRT for direction, wait for the 09:00 New York
  H4 candle to sweep the relevant edge of the 05:00 H4 candle, then look for the existing Model-1
  confirmation on M15 during that same 09:00–13:00 window. Remove the requirement for a nearby
  higher-timeframe key level." Full brief (establish-exactly-what-changes, setup definition,
  comparison design, pre-registration/reporting requirements) carried verbatim into
  `research/crt-sweep-no-key-level-09am/docs/01-protocol.md` S1-S9.
- **S2 (user amendment, verbatim)**: "Amend the protocol before computing outcomes. Josué wants to
  know whether a valid 2D or 3D CRT can supply direction for the 09:00 setup on sessions where 1D
  has no active CRT... Run two paired versions of the no-key-level strategy on the same
  instrument-sessions. Version A uses 1D bias only. Version B preserves every directional 1D
  decision and consults 2D and 3D only when 1D is neutral..." Full amendment carried verbatim into
  `docs/01-protocol.md` S10-S14.

## Scope decision

No existing committed artifact (`raza_h4fvg`, D3/C2 baseline) holds the sequence constant while
varying only the key-level requirement — both require a completed H4 close and a 13:00-15:00
(not 09:00-13:00) M15 window. Per the user's own pre-authorized fallback, this task runs the
no-key-level strategy standalone (no Arm-A/Arm-B key-level pairing) and states plainly that the
incremental effect of the key level is not identified by this experiment. The 2D/3D bias amendment
(S10-S14) IS run as a true paired comparison, since Version A/B share the identical execution
pipeline. See `docs/01-protocol.md`'s intro section for the full reconciliation against prior
labs.

## Tasks

- [ ] T1 (S1-S9) — pre-register protocol. Route: inline. **DONE** — `docs/01-protocol.md`
  committed before any outcome code runs.
- [ ] T2 (S1-S9) — synthetic unit tests (worked examples: Enter/Wait/Discard/Expired/
  RR-floor-rejected/1300-boundary-confirmation/missing-data/no-sweep), fixed before real data.
  Route: inline.
- [ ] T3 (S1-S9) — implement `nkl/` pipeline (reusing `raza_h4fvg`/`detector`/`causal_intrabar`
  functions unmodified per the protocol's "Reused, unmodified" list) until T2's synthetic tests
  pass. Route: inline.
- [ ] T4 (S1-S9) — run on real EURUSD/USDCAD/AUDUSD data, full available history. Route: inline.
- [ ] T5 (S10-S14) — implement 2D/3D construction + Version A/B, with S14's identity-preservation
  check. Route: inline.
- [ ] T6 (S10-S14) — run Version A/B on the same three instruments; paired bootstrap. Route:
  inline.
- [ ] T7 — write `docs/02-results.md`: funnel by instrument/year, standalone metrics (S8),
  key-level non-identification statement, 2D/3D paired comparison (S13-S14), and the two closing
  questions the user asked (standalone performance; what this establishes about the key-level
  rule's own contribution).

## Log

- **L1** (verbatim, user's original request): see S1 above (full text reproduced in
  `docs/01-protocol.md`'s "Research question" section).
- **L2** (verbatim, user's amendment, same session, before any outcome was computed): see S2
  above (full text reproduced in `docs/01-protocol.md`'s "Amendment" section).
- **L3**: Mapped the current checkout's `detector/` (byte-identical to `research/loss-pattern-
  discovery`'s own `detector/` — verified via `git diff --stat` between the two branch tips,
  empty output) and the three candidate prior-art artifacts (`raza_h4fvg`, D3/C2 baseline,
  `causal/htf_trigger.py`) via two parallel read-only exploration agents, then read the actual
  code (`daily_bias.py`, `h4_setup.py`, `m15_entry.py`, `candles.py`, `trading_calendar.py`,
  `candidate_and_fill.py`, `causal/htf_trigger.py`, `primitives/crt_range.py`,
  `causal_anchor_v2.py`) directly before writing the protocol — confirmed neither existing
  comparator holds the sequence constant (both require a completed H4 close and use a 13:00-15:00
  or 09:00-10:30 window, not the requested intrabar/09:00-13:00 sequence). Protocol committed as
  T1 before any real-data code was written.
