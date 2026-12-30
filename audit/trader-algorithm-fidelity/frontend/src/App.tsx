import { useEffect, useRef, useState } from 'react';
import { AnnotationPanel, annotationTypeLabels } from './AnnotationPanel.tsx';
import { CaseList, formatDay, type Filters } from './CaseList.tsx';
import { Chart, type Session, type TradeOverlay } from './Chart.tsx';
import { DecisionBar, type Action } from './DecisionBar.tsx';
import { dictionaries, type Lang } from './i18n.ts';
import {
  annotationPayload, barsThrough, decisionPayload, emptyDecision, formatClock, mergeOlderBars, panTo, refreshForming, utcMs, utcToDatetimeLocal, viewStart,
  type AnnotationDraft, type Bar, type CaseSummary, type DecisionFields, type DecisionTimeField, type HistoricalContext, type PriceLevel, type Replay,
  type Timeframe, type TradeField,
} from './model.ts';
import { nextQuestion, readingPath, REASON_FIELDS, suggestedDiscard, type QuestionId } from './reading.ts';
import { ReadingPanel } from './ReadingPanel.tsx';

type Theme = 'dark' | 'light';
type PriceField = TradeField | 'key_level_price';
type Armed = { kind: 'mark'; what: 'candle' | 'price' } | { kind: 'time'; field: DecisionTimeField } | { kind: 'price'; field: PriceField };
type ContextTimeframe = 'h4' | 'daily';

const H4_MS = 4 * 60 * 60 * 1000;
const TIMEFRAMES: [Timeframe, string][] = [['m15', 'M15'], ['h4', 'H4'], ['daily', '1D']];
const TRADE_FIELDS: TradeField[] = ['entry_price', 'stop_loss', 'take_profit'];
// Every context request scans the whole CSV whatever its size, so the default views are sized to need a single page.
const DEFAULT_COUNTS: Record<Timeframe, number> = { m15: 48, h4: 42, daily: 28 };
const PAGE_DAYS = { h4: 21, daily: 60 };
const initialAnnotationDraft: AnnotationDraft = { annotation_type: 'key_level', timeframe: 'h4' };
const THEME_STORAGE_KEY = 'crt-fidelity-theme';

function readInitialTheme(): Theme {
  try {
    return window.localStorage.getItem(THEME_STORAGE_KEY) === 'light' ? 'light' : 'dark';
  } catch {
    return 'dark'; // Private browsing / blocked storage.
  }
}

async function request<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch(path, {
    method,
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({})) as { error?: string };
    throw new Error(payload.error || `__status__${response.status}`);
  }
  return await response.json() as T;
}

export function App() {
  const [lang, setLang] = useState<Lang>('es');
  const t = dictionaries[lang];
  const [theme, setThemeState] = useState<Theme>(() => readInitialTheme());
  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [filters, setFilters] = useState<Filters>({ status: '', pair: '', model: '' });
  const [caseId, setCaseId] = useState('');
  const [replay, setReplay] = useState<Replay | null>(null);
  const [timeframe, setTimeframe] = useState<Timeframe>('m15');
  // null follows the replay cursor. The instant is shared, so switching timeframe keeps you at the same moment.
  const [viewEnd, setViewEnd] = useState<number | null>(null);
  const [counts, setCounts] = useState(DEFAULT_COUNTS);
  const [tab, setTab] = useState<'reading' | 'marks' | 'history'>('reading');
  const [fields, setFields] = useState<DecisionFields>(emptyDecision);
  const [question, setQuestion] = useState<QuestionId>('crt_valid');
  const [manualPrice, setManualPrice] = useState('');
  const [notice, setNotice] = useState<{ message: string; error: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [zone, setZone] = useState<'ny' | 'utc'>('ny');
  const [context, setContext] = useState<Record<ContextTimeframe, Bar[]>>({ h4: [], daily: [] });
  const [contextPages, setContextPages] = useState(0);
  const [exhausted, setExhausted] = useState({ h4: false, daily: false });
  const [armed, setArmed] = useState<Armed | null>(null);
  const [annotationDraft, setAnnotationDraft] = useState<AnnotationDraft>(initialAnnotationDraft);
  const [annotationError, setAnnotationError] = useState<string | null>(null);
  const busyRef = useRef(false);
  const playTimer = useRef<number | null>(null);
  const selectionToken = useRef(0);
  const oldestFetched = useRef<Record<ContextTimeframe, string | null>>({ h4: null, daily: null });
  const fetchingContext = useRef({ h4: false, daily: false });

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  function setTheme(next: Theme) {
    setThemeState(next);
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, next);
    } catch {
      // Private browsing / blocked storage: the choice just won't survive a reload.
    }
  }

  function describeError(error: unknown): string {
    const message = error instanceof Error ? error.message : String(error);
    const match = /^__status__(\d+)$/.exec(message);
    return match ? t.errors.requestFailed(Number(match[1])) : message;
  }

  function stopPlayback() {
    if (playTimer.current !== null) window.clearInterval(playTimer.current);
    playTimer.current = null;
    setPlaying(false);
  }

  async function selectCase(id: string, available = cases) {
    stopPlayback();
    const token = ++selectionToken.current;
    setCaseId(id);
    setReplay(null);
    setViewEnd(null);
    setNotice(null);
    setContext({ h4: [], daily: [] });
    setExhausted({ h4: false, daily: false });
    setArmed(null);
    setFields(emptyDecision);
    setQuestion('crt_valid');
    setAnnotationError(null);
    setAnnotationDraft(initialAnnotationDraft);
    setManualPrice('');
    oldestFetched.current = { h4: null, daily: null };
    fetchingContext.current = { h4: false, daily: false };
    if (!id || available.find(item => item.id === id)?.status === 'not_started') return;
    try {
      const snapshot = await request<Replay>(`/api/cases/${encodeURIComponent(id)}/replay`);
      if (selectionToken.current === token) setReplay(snapshot);
    } catch (error) {
      if (selectionToken.current === token) setNotice({ message: describeError(error), error: true });
    }
  }

  useEffect(() => {
    void request<CaseSummary[]>('/api/cases').then(items => {
      setCases(items);
      const first = items.find(item => item.status === 'in_progress') ?? items.find(item => item.status === 'not_started') ?? items[0];
      if (first) void selectCase(first.id, items);
    }).catch(error => setNotice({ message: describeError(error), error: true }));
    return () => {
      if (playTimer.current !== null) window.clearInterval(playTimer.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function exclusive(work: () => Promise<void>, onError: (message: string) => void) {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    try {
      await work();
    } catch (error) {
      stopPlayback();
      onError(describeError(error));
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  }

  const casePath = `/api/cases/${encodeURIComponent(caseId)}`;
  const failNotice = (message: string) => setNotice({ message, error: true });

  function action(name: 'start' | 'next' | 'finish') {
    if (!caseId) return;
    void exclusive(async () => {
      setNotice(null);
      if (name === 'finish') {
        const result = await request<{ status: CaseSummary['status'] }>(`${casePath}/finish`, 'POST');
        stopPlayback();
        setReplay(current => current && { ...current, case: { ...current.case, status: result.status } });
        setNotice({ message: t.errors.caseFinished, error: false });
      } else {
        setReplay(await request<Replay>(`${casePath}/${name}`, 'POST'));
        setViewEnd(null);
      }
      setCases(await request<CaseSummary[]>('/api/cases'));
    }, failNotice);
  }

  function saveDecision() {
    if (!replay) return;
    stopPlayback();
    void exclusive(async () => {
      await request(`${casePath}/decisions`, 'POST', decisionPayload(fields, replay.cursor_utc));
      setReplay(await request<Replay>(`${casePath}/replay`));
      setFields(emptyDecision);
      setQuestion('crt_valid');
      setArmed(null);
      setNotice({ message: t.errors.decisionSaved, error: false });
    }, failNotice);
  }

  function saveAnnotation() {
    if (!replay) return;
    setAnnotationError(null);
    const draft = annotationDraft.annotation_type === 'horizontal_level' ? { ...annotationDraft, timeframe } : annotationDraft;
    void exclusive(async () => {
      await request(`${casePath}/annotations`, 'POST', annotationPayload(draft));
      setReplay(await request<Replay>(`${casePath}/replay`));
      setAnnotationDraft({ annotation_type: draft.annotation_type, timeframe: draft.timeframe });
      setArmed(null);
    }, setAnnotationError);
  }

  async function fetchOlderContext(tf: ContextTimeframe) {
    if (!replay || fetchingContext.current[tf] || exhausted[tf]) return;
    const token = selectionToken.current;
    fetchingContext.current[tf] = true;
    try {
      const before = oldestFetched.current[tf] ?? replay.cursor_utc;
      const page = await request<HistoricalContext>(`${casePath}/context?timeframe=${tf}&before=${encodeURIComponent(before)}&page_days=${PAGE_DAYS[tf]}`);
      if (selectionToken.current !== token) return; // the user switched case while this was in flight; discard
      oldestFetched.current[tf] = page.next_before;
      fetchingContext.current[tf] = false;
      setContext(previous => ({ ...previous, [tf]: mergeOlderBars(previous[tf], page.candles) }));
      if (page.exhausted) setExhausted(previous => ({ ...previous, [tf]: true }));
      setContextPages(previous => previous + 1);
    } catch {
      // Leave state as-is; panning further will retry.
      if (selectionToken.current === token) fetchingContext.current[tf] = false;
    }
  }

  const visibleCases = cases.filter(item => (!filters.status || item.status === filters.status)
    && (!filters.pair || item.pair === filters.pair) && (!filters.model || item.model === filters.model));
  const item = replay?.case ?? cases.find(entry => entry.id === caseId);
  const status = item?.status;
  const active = Boolean(replay) && status === 'in_progress';
  const nonEvaluable = replay?.case.integrity === 'non_evaluable';
  const cursor = replay ? utcMs(replay.cursor_utc) : 0;

  const m15 = replay ? barsThrough(replay.m15, replay.cursor_utc) : [];
  const series: Record<Timeframe, Bar[]> = {
    m15,
    h4: replay ? mergeOlderBars(barsThrough(replay.h4, replay.cursor_utc), context.h4) : [],
    daily: replay ? refreshForming(barsThrough(context.daily, replay.cursor_utc), m15) : [],
  };
  const bars = series[timeframe];

  const [highLevel, lowLevel] = replay?.reference_levels ?? [];
  const open = highLevel?.time ? utcMs(highLevel.time) : null;
  // reference_levels carries the reference feeder's close; its open is the H4 candle that closes there.
  const referenceCandle = replay?.h4.find(bar => bar.available_at === highLevel?.time);
  const session: Session | null = open !== null && referenceCandle
    ? { referenceOpen: utcMs(referenceCandle.time), open, close: open + H4_MS, high: highLevel.price, low: lowLevel.price } : null;
  const atEnd = session !== null && cursor >= session.close;
  const windowDone = session ? Math.round((cursor - session.open) / 9e5) : 0;
  const pad = timeframe === 'm15' && session ? 16 - windowDone + 3 : 3;
  const count = Math.max(counts[timeframe], pad + 8);

  useEffect(() => {
    if (atEnd) stopPlayback();
  }, [atEnd]);

  useEffect(() => {
    if (!replay) return;
    for (const tf of ['h4', 'daily'] as const) {
      const spare = viewStart(series[tf], counts[tf], 3, viewEnd);
      if (spare < counts[tf] / 2) void fetchOlderContext(tf);
    }
    // `series` is rebuilt every render; the page counter is what tells this effect that more history arrived.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [viewEnd, counts.h4, counts.daily, replay?.cursor_utc, caseId, contextPages]);

  function setField(field: string, value: string) {
    setFields(previous => ({ ...previous, [field]: value }));
  }

  /** Questions answered on the chart are armed on arrival, so the next chart click already answers them. */
  function openQuestion(id: QuestionId, answers = fields) {
    const next = readingPath(answers).find(entry => entry.field === id);
    setQuestion(id);
    if (id === 'model1_anchor_at') setTimeframe('m15');
    setArmed(!next || answers[next.field] ? null
      : next.kind === 'candle' ? { kind: 'time', field: next.field } : next.kind === 'price' ? { kind: 'price', field: next.field } : null);
  }

  /** Records an answer and moves on; clearing one stays on the question. */
  function answer(field: string, value: string) {
    const answers = { ...fields, [field]: value };
    // A discard reason taken from the reading follows it; one the trader picked by hand stays.
    if (fields.final_decision === 'discard' && fields.discard_reason === suggestedDiscard(fields)) answers.discard_reason = suggestedDiscard(answers);
    setFields(answers);
    if (value) openQuestion(nextQuestion(answers, question), answers);
  }

  function arm(next: Armed) {
    const same = JSON.stringify(armed) === JSON.stringify(next);
    const m15Only = (next.kind === 'time' && next.field === 'model1_anchor_at')
      || (next.kind === 'mark' && next.what === 'candle' && annotationDraft.annotation_type === 'm15_anchor');
    if (m15Only && !same) setTimeframe('m15');
    setArmed(same ? null : next);
  }

  function chooseAction(next: Action) {
    const trading = next === 'buy' || next === 'sell';
    setFields(previous => ({
      ...previous, final_decision: next,
      ...(trading ? {} : { entry_price: '', stop_loss: '', take_profit: '' }),
      discard_reason: next === 'discard' ? suggestedDiscard(previous) || previous.discard_reason : '',
    }));
    const missing = TRADE_FIELDS.find(field => !fields[field]);
    setArmed(trading && missing ? { kind: 'price', field: missing } : null);
  }

  function pick(bar: Bar, price: number) {
    if (!armed) return;
    if (armed.kind === 'time') {
      if (armed.field === 'model1_anchor_at' && timeframe !== 'm15') return;
      answer(armed.field, utcToDatetimeLocal(bar.time));
    } else if (armed.kind === 'price' && armed.field === 'key_level_price') {
      answer(armed.field, String(price));
    } else if (armed.kind === 'price') {
      setField(armed.field, String(price));
      const following = TRADE_FIELDS.find(field => field !== armed.field && !fields[field]);
      setArmed(following ? { kind: 'price', field: following } : null);
    } else if (armed.what === 'price') {
      setAnnotationDraft(previous => ({ ...previous, price: String(price) }));
      setArmed(null);
    } else {
      const type = annotationDraft.annotation_type;
      if (type === 'm15_anchor' && timeframe !== 'm15') return;
      const extreme = type === 'max' ? bar.high : type === 'min' ? bar.low : null;
      setAnnotationDraft(previous => ({ ...previous, timeframe, source_time: bar.time, price: extreme === null ? previous.price : String(extreme) }));
      setArmed(type === 'key_level' && !annotationDraft.price ? { kind: 'mark', what: 'price' } : null);
    }
  }

  function zoom(factor: number) {
    const limit = timeframe === 'm15' ? 160 : 240;
    setCounts(previous => ({ ...previous, [timeframe]: Math.round(Math.min(limit, Math.max(14, count * factor))) }));
  }

  const pan = (older: number) => setViewEnd(previous => bars.length ? panTo(bars, count, pad, previous, older) : previous);
  const stepCase = (offset: number) => {
    const next = visibleCases[visibleCases.findIndex(entry => entry.id === caseId) + offset];
    if (next && !busyRef.current) void selectCase(next.id);
  };

  function onKey(event: KeyboardEvent) {
    if (event.key === 'Escape') { setArmed(null); (document.activeElement as HTMLElement | null)?.blur(); return; }
    if ((event.target as HTMLElement).closest('input, select, textarea') || event.ctrlKey || event.metaKey || event.altKey || event.repeat) return;
    const actions = Object.entries(t.decision.keys) as [Action, string][];
    const chosen = actions.find(([name, key]) => key.toLowerCase() === event.key.toLowerCase() && (name === 'data_issue') === nonEvaluable)?.[0];
    if (event.key === 'ArrowRight' && active && !atEnd) action('next');
    else if (event.key === 'ArrowDown') stepCase(1);
    else if (event.key === 'ArrowUp') stepCase(-1);
    else if (['1', '2', '3'].includes(event.key)) setTimeframe(TIMEFRAMES[Number(event.key) - 1][0]);
    else if (chosen && active) chooseAction(chosen);
    else return;
    event.preventDefault();
  }

  const keyHandler = useRef(onKey);
  keyHandler.current = onKey;
  useEffect(() => {
    const listener = (event: KeyboardEvent) => keyHandler.current(event);
    window.addEventListener('keydown', listener);
    return () => window.removeEventListener('keydown', listener);
  }, []);

  const nextRef = useRef(() => {});
  nextRef.current = () => { if (active && !atEnd) action('next'); };

  const g = t.decision;
  const typeLabels = annotationTypeLabels(t);
  const marks: PriceLevel[] = (replay?.annotations ?? []).filter(entry => entry.price != null).map(entry => ({
    price: entry.price!, label: entry.documented_level_type || typeLabels[entry.annotation_type], time: entry.source_time ?? undefined,
  }));
  if (Number(manualPrice) > 0) marks.push({ price: Number(manualPrice), label: t.manualLevel.label });
  if (Number(fields.key_level_price) > 0) marks.push({ price: Number(fields.key_level_price), label: fields.key_level_type || g.stepKeyLevelTitle });
  if (tab === 'marks' && Number(annotationDraft.price) > 0) marks.push({ price: Number(annotationDraft.price), label: typeLabels[annotationDraft.annotation_type], time: annotationDraft.source_time });

  const isTrade = (value: unknown) => value === 'buy' || value === 'sell';
  const savedTrade = replay?.decisions.findLast(entry => isTrade(entry.decision));
  const tradeSource = isTrade(fields.final_decision) ? fields : savedTrade;
  const trade: TradeOverlay | null = tradeSource ? {
    from: tradeSource === savedTrade ? utcMs(savedTrade!.cursor_utc) : cursor,
    entry: Number(tradeSource.entry_price) || undefined, stop: Number(tradeSource.stop_loss) || undefined, target: Number(tradeSource.take_profit) || undefined,
  } : null;

  const guide = status === 'finished' ? g.guideFinished : !replay ? g.guideStart : replay.case.can_finish ? g.guideReady
    : nonEvaluable ? g.guideData : atEnd ? g.guideEnd : g.guideReplay;
  const armedField = armed?.kind === 'time' || armed?.kind === 'price' ? armed.field : null;
  const fieldLabels: Record<DecisionTimeField | PriceField, string> = {
    sweep_confirmed_at: g.pickLabels.sweep, key_level_available_at: g.pickLabels.keyLevel, model1_anchor_at: g.pickLabels.anchor, model1_confirmed_at: g.pickLabels.confirmation,
    entry_price: t.chart.entry, stop_loss: t.chart.stop, take_profit: t.chart.target, key_level_price: g.pickLabels.price,
  };
  const armedLabel = armedField ? fieldLabels[armedField] : armed?.kind === 'mark' ? (armed.what === 'candle' ? t.annotation.sourceCandle : t.annotation.price) : '';
  const toggle = <V extends string>(label: string, prefix: string, value: V, options: [V, string][], onChange: (value: V) => void) =>
    <div className="seg" role="group" aria-label={label}>{options.map(([option, text]) =>
      <button key={option} type="button" id={`${prefix}-${option}`} aria-pressed={value === option} onClick={() => onChange(option)}>{text}</button>)}</div>;
  const canFinish = Boolean(replay?.case.can_finish);

  return <div className="app-shell">
    <aside>
      <h1>{t.app.brand}</h1>
      <CaseList t={t} lang={lang} cases={cases} visible={visibleCases} selectedId={caseId} busy={busy} filters={filters} onFilter={setFilters} onSelect={id => void selectCase(id)} />
      <footer>
        {toggle('Theme', 'theme', theme, [['dark', t.app.themeDark], ['light', t.app.themeLight]], setTheme)}
        {toggle('Language', 'lang', lang, [['es', 'ES'], ['en', 'EN']], setLang)}
        {toggle('Time zone', 'zone', zone, [['ny', 'NY'], ['utc', 'UTC']], setZone)}
        <p className="count">{t.app.shortcuts}</p>
      </footer>
    </aside>
    <main>
      <header>
        <h2 id="case-title">{item ? `${formatDay(item.date_ny, lang)} · ${item.pair} · ${item.model.toUpperCase()}` : t.session.empty}</h2>
        {replay && <span className="chip strong" id="cursor" data-cursor={replay.cursor_utc}>{formatClock(replay.cursor_utc, zone).slice(11)} {zone.toUpperCase()}</span>}
        {session && <span className="chip">{t.controls.progress(windowDone, 16)}</span>}
        {replay && <span className={`chip ${nonEvaluable ? 'no' : 'ok'}`} id="integrity" title={nonEvaluable ? t.session.noticeNonEvaluable : undefined}>{nonEvaluable ? `✗ ${t.session.nonEvaluable}` : `✓ ${t.session.evaluable}`}</span>}
        <div className="nav">
          {toggle(t.chart.timeframes, 'tf', timeframe, TIMEFRAMES, setTimeframe)}
          <button id="play" type="button" title={playing ? t.controls.pauseHint : t.controls.playHint} disabled={!playing && (busy || !active || atEnd)}
            onClick={() => { if (playing) { stopPlayback(); return; } playTimer.current = window.setInterval(() => nextRef.current(), 1100); setPlaying(true); }}>{playing ? `❚❚ ${t.controls.pause}` : `▶ ${t.controls.play}`}</button>
          {!canFinish && <button id="next" type="button" className="primary" title={t.controls.nextHint} disabled={busy || !active || atEnd} onClick={() => action('next')}>{t.controls.next}</button>}
          <button id="finish" type="button" className={canFinish ? 'primary' : ''} title={t.controls.finishHint} disabled={busy || !active || !canFinish} onClick={() => action('finish')}>{t.controls.finish}</button>
        </div>
      </header>
      {notice && <div id="notice" className={`notice ${notice.error ? 'error' : 'success'}`} role="status">{notice.message}<button type="button" aria-label={t.manualLevel.clear} onClick={() => setNotice(null)}>×</button></div>}
      <div className="chart-area">
        {replay && <Chart t={t} timeframe={timeframe} bars={bars} count={count} pad={pad} viewEnd={viewEnd} zone={zone} session={session} trade={trade} marks={marks}
          picking={!armed ? null : armed.kind === 'price' || (armed.kind === 'mark' && armed.what === 'price') ? 'price' : 'candle'} onPick={pick} onPan={pan} onZoom={zoom} />}
        {replay && <div className="chart-tools">
          <button type="button" data-action="pan-earlier" aria-label={t.chart.panEarlier(timeframe.toUpperCase())} title={t.chart.panEarlier(timeframe.toUpperCase())} onClick={() => pan(Math.ceil(count * 0.3))}>←</button>
          <button type="button" data-action="zoom-in" aria-label={t.chart.zoomIn(timeframe.toUpperCase())} title={t.chart.zoomIn(timeframe.toUpperCase())} onClick={() => zoom(0.75)}>+</button>
          <button type="button" data-action="zoom-out" aria-label={t.chart.zoomOut(timeframe.toUpperCase())} title={t.chart.zoomOut(timeframe.toUpperCase())} onClick={() => zoom(1.34)}>−</button>
          <button type="button" data-action="pan-later" aria-label={t.chart.panLater(timeframe.toUpperCase())} title={t.chart.panLater(timeframe.toUpperCase())} disabled={viewEnd === null} onClick={() => pan(-Math.ceil(count * 0.3))}>→</button>
          {viewEnd !== null && <button type="button" data-action="latest" onClick={() => setViewEnd(null)}>{t.chart.latest}</button>}
        </div>}
        {status === 'not_started' && <div className="start-card">
          <p>{t.controls.startHint}</p>
          <button id="start" type="button" className="primary" disabled={busy} onClick={() => action('start')}>{t.controls.start}</button>
          <span className="count">{t.app.futureLocked}</span>
        </div>}
      </div>
      <DecisionBar t={t} active={active} busy={busy} nonEvaluable={nonEvaluable} fields={fields} guide={guide} armed={armedField} picking={armedLabel} onCancelPick={() => setArmed(null)}
        onChange={setField} onAction={chooseAction} onArm={field => arm({ kind: 'price', field })} onSave={saveDecision} />
      <section className="detail">
        <div className="tabs" role="tablist">
          {([['reading', g.tabReading, null], ['marks', g.tabMarks, replay?.annotations.length ?? 0], ['history', g.tabHistory, replay?.decisions.length ?? 0]] as const).map(([key, label, total]) =>
            <button key={key} type="button" role="tab" id={`tab-${key}`} aria-selected={tab === key} onClick={() => { setTab(key); setArmed(null); }}>{label}{total !== null && <b>{total}</b>}</button>)}
        </div>
        <div className="tab-body" role="tabpanel">
          {tab === 'reading' && <ReadingPanel t={t} disabled={!active || busy} zone={zone} fields={fields} question={question} armed={armedField}
            referenceOpen={session && formatClock(new Date(session.referenceOpen).toISOString(), 'ny')} onChange={setField} onAnswer={answer}
            onAdvance={() => openQuestion(nextQuestion(fields, question))} onOpen={openQuestion} onAction={chooseAction}
            onArm={() => { if (question === 'key_level_price') arm({ kind: 'price', field: question }); else arm({ kind: 'time', field: question as DecisionTimeField }); }} />}
          {tab === 'marks' && <AnnotationPanel t={t} disabled={!active || busy} zone={zone} draft={annotationDraft} armed={armed?.kind === 'mark' ? armed.what : null}
            annotations={replay?.annotations ?? []} error={annotationError} manualPrice={manualPrice} onManualPrice={setManualPrice}
            onChange={draft => { setAnnotationDraft(draft); if (draft.annotation_type !== annotationDraft.annotation_type) setArmed(null); }}
            onArm={what => arm({ kind: 'mark', what })} onSave={saveAnnotation} />}
          {tab === 'history' && <><ol className="records" id="decision-list">{replay?.decisions.map(entry => <li key={entry.id}>
            <b>{g.short[entry.decision as Action] ?? entry.decision}</b><span>{formatClock(entry.cursor_utc, zone)} {zone.toUpperCase()}</span>
            {isTrade(entry.decision) && <span>{t.chart.entry} {String(entry.entry_price)} · {t.chart.stop} {String(entry.stop_loss)} · {t.chart.target} {String(entry.take_profit)}</span>}
            {entry.decision === 'discard' && <span>{g.discardReasons[entry.reason as keyof typeof g.discardReasons] ?? String(entry.reason)}</span>}
            {REASON_FIELDS.filter(field => Array.isArray(entry[field])).map(field => (entry[field] as string[]).map(code =>
              <span key={field + code}>{(g.reasons[field] as Record<string, string>)[code] ?? code}</span>))}
            <span>{String(entry.notes || (entry.decision === 'discard' ? '' : entry.reason) || '')}</span>
          </li>)}</ol>{!replay?.decisions.length && <p className="count">{g.historyEmpty}</p>}</>}
        </div>
      </section>
    </main>
  </div>;
}
