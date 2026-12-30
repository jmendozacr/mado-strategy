# Human pilot protocol (Stage 1)

For Josué, running the 30-case fidelity pilot. This protocol explains how to use the application; it does not define or reinterpret any CRT/ICT trading rule. Apply the charters (`docs/charter-1.md`..`charter-11.md`) as the sole source of truth for what counts as a valid CRT, Key Level, or Model #1 — this app only lets you look, mark, and record.

## 1. Start the application (Windows)

Two terminals, both from the repo root:

```text
cd audit/trader-algorithm-fidelity
python server.py --port 8765
```

```text
cd audit/trader-algorithm-fidelity/frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. If you see `Request failed: 502`, the Python server isn't running — restart it. Keep both terminals open for the whole session.

## 2. Start a session

Pick a case from the list on the left (filter it by status, pair, or model). A hollow dot is not started, amber is in progress, green is finished. Click **Start case**. The app shows only market information available up to that instant: never later candles, never which category the case belongs to, never D3/C2's own decision.

Advance with **Next M15 candle** or the `→` key. `↑`/`↓` change case and `1`/`2`/`3` switch between M15, H4, and Daily.

## 3. Use the chart

- One chart is shown at a time; **M15 / H4 / 1D** switches it and keeps you at the same instant. Zoom is independent per timeframe.
- The blue box is the reference feeder candle and the shaded area is the review window. They are the case's documented time boundaries, not a detected CRT.
- **H4** is NY-feeder-anchored (opens at 9PM/1AM/5AM/9AM, respecting EST/EDT). **Daily** opens at 17:00 New York: an engineering convention for this tool, not a charter rule, and not the same as any broker's native Daily file.
- Drag or use the arrow buttons to review, scroll or use +/− to zoom. Panning far enough back loads older H4/Daily pages automatically (one to two seconds each).
- A candle with a dashed amber outline is still **forming**; one with a solid amber outline is a **data gap**: a real missing M15 candle before the cursor, not a weekend closure. Neither is fabricated data.
- **NY / UTC** (bottom left) changes the clock on the axes and fields. The tooltip always shows both.

## 4. Identify CRT, Key Levels, and Model #1 manually, per the charters

The app never shows you an automatically detected Key Level or CRT.

- **My reading** holds your CRT, Key Level, and Model #1 answers. It asks one question at a time and moves on as soon as you answer.
  - **Skip** leaves a question blank; nothing in the reading is mandatory. **Back** and the numbered steps let you return.
  - Answering **No** to a valid CRT, Key Level, touch, or Model #1 asks why (one or more reasons) and goes straight to the summary, where Discard already carries the matching reason. Not looking for confirmation yet also goes to the summary. **Unsure** keeps going.
  - For candles and the Key Level price, click the chart directly.
  - In the summary, click any answer to change it. Only answers on the path you followed are saved, together with your decision.
- **Marks** leaves a permanent mark on the chart: choose the type, pick the candle, complete the price (Max/Min take the candle's extreme automatically) and, for a Key Level, the documented type (FVG, Order Block, Breaker, etc.). **Save annotation** appends it immediately; it cannot be edited or deleted afterward.
- **Temporary line** in the Marks tab is a quick visual check that is never saved.

## 5. Recording your decision

The decision bar sits right below the chart. The letter on each button is its shortcut.

- **Wait**: pin an observation before the window closes. Every save is a separate, immutable record with the cursor at that instant.
- **Buy / Sell**: click entry, stop, and target on the chart, in that order. Clicks close to a candle's open, high, low, or close snap to it, and the values stay editable. The app rejects geometry that doesn't place the entry between stop and target in the stated direction.
- **Discard**: pick a reason (invalid CRT, no sweep, no Key Level, invalid touch, no Model #1, timing, missing data, other).
- **Data problem**: the only choice when the case is marked with incomplete data. This is not a judgment that no opportunity existed; see the rules below.

## 6. Finishing a session

**Finish case** becomes enabled only once you've reached the documented review window's end (1AM: 1:00-5:00 NY; 9AM: 9:00 AM-1:00 PM NY) and saved a decision at that exact cursor — or, for a non-evaluable case, once a data-problem record exists. Finishing is final; the case moves to `finished` and can no longer advance.

## 7. Resuming after closing the browser

Nothing is lost. Reopen the app, pick the same case from the list — its status, cursor, decisions, and annotations are all read back from the server's journal. If it was `in_progress`, continue from where you left off; if `finished`, you can still review everything, just not add to it.

## 8. Never consult the future or D3/C2

The backend enforces this structurally (no response ever contains a candle, Key Level, or decision beyond the current cursor, and the case's selection category and D3/C2's own trade data are never sent to the frontend at all). On your side: don't open `data/*_D1_*.csv`, `data/*_H4_*.csv`, or anything under `audit/2026-11-17-causal-lookahead-audit/` while reviewing a case — those are the detector's own source and trade files, not part of this tool, and opening them would let you see what you're specifically meant not to know yet.

## Protocol rules

- **Never use a trade's later outcome to decide whether the opportunity was valid at the time.** Judge only with what the charters require and what was available at that cursor.
- **Never revise an earlier decision to match a result you later learn.** Decisions are append-only by design; a correction is a new record referencing the old one, not an edit.
- **When a charter rule is ambiguous, record the ambiguity and the interpretation you used in your notes.** Do not invent a definitive rule to resolve it yourself — flag it for later discussion.
- **A `data_issue` record is not "no opportunity."** It means the data was insufficient to judge, full stop; it is excluded from fidelity metrics, not counted as a negative signal.
- **These 30 sessions are an enriched fidelity pilot, not a representative sample.** They were selected to surface implementation bugs (deliberately mixing cases with a known D3/C2 trade, cases with a proven no-sweep, and boundary/DST/gap cases), not to estimate how often real opportunities occur or how profitable they are. Don't draw rate or profitability conclusions from them.
