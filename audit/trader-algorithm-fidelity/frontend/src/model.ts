import { READING_FIELDS, REASON_FIELDS, readingPath } from './reading.ts';

export type CaseSummary = {
  id: string;
  pair: string;
  date_ny: string;
  model: string;
  status: 'not_started' | 'in_progress' | 'finished';
  integrity?: 'evaluable' | 'non_evaluable';
  metric_eligible: boolean | null;
  can_finish?: boolean;
};

export type Bar = {
  time: string;
  available_at: string | null;
  open: number;
  high: number;
  low: number;
  close: number;
  complete?: boolean;
  integrity?: 'complete' | 'forming' | 'gap';
  gap_slots?: string[];
};

export type PriceLevel = { price: number; label: string; time?: string };

export type HistoricalContext = {
  timeframe: 'h4' | 'daily';
  candles: Bar[];
  next_before: string | null;
  exhausted: boolean;
};

export type AnnotationType = 'max' | 'min' | 'horizontal_level' | 'key_level' | 'm15_anchor';

export type Annotation = {
  id: string;
  case_id: string;
  annotation_type: AnnotationType;
  timeframe: 'm15' | 'h4' | 'daily';
  time_convention: string;
  source_time: string | null;
  source_available_at: string | null;
  price: number | null;
  documented_level_type: string | null;
  notes: string | null;
  cursor_utc: string;
  cursor_ny: string;
  recorded_at: string;
};

const FEEDER_LABELS: Record<number, string> = { 21: '9PM', 1: '1AM', 5: '5AM', 9: '9AM' };

export function feederLabel(utcIso: string): string | null {
  const hour = Number(new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', hour: 'numeric', hour12: false }).format(new Date(utcMs(utcIso))));
  return FEEDER_LABELS[hour % 24] ?? null;
}

export function formatClock(utcIso: string, zone: 'ny' | 'utc'): string {
  if (zone === 'utc') return utcIso.slice(0, 16).replace('T', ' ');
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', hour12: false,
  }).formatToParts(new Date(utcMs(utcIso)));
  const get = (type: string) => parts.find(part => part.type === type)?.value ?? '';
  return `${get('year')}-${get('month')}-${get('day')} ${get('hour')}:${get('minute')}`;
}

export type SavedDecision = {
  id: string;
  case_id: string;
  decision: string;
  cursor_utc: string;
  [field: string]: unknown;
};

export type Replay = {
  case: CaseSummary;
  cursor_utc: string;
  cursor_ny: string;
  m15: Bar[];
  h4: Bar[];
  reference_levels: PriceLevel[];
  key_levels: PriceLevel[];
  last_available_m15: string | null;
  decisions: SavedDecision[];
  annotations: Annotation[];
};

export type DecisionFields = Record<string, string | undefined>;

export function utcMs(value: string): number {
  return Date.parse(/[Zz]$|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`);
}

export function barsThrough<T extends { time: string; available_at: string | null }>(bars: T[], cursor: string): T[] {
  const limit = utcMs(cursor);
  return bars.filter(bar => utcMs(bar.available_at ?? bar.time) <= limit);
}

export function isDecisionReady(decision: DecisionFields): boolean {
  if (!decision.final_decision) return false;
  if (decision.final_decision === 'discard') return Boolean(decision.discard_reason);
  if (decision.final_decision === 'data_issue') return Boolean(decision.data_issue_reason?.trim());
  if (!decision.notes?.trim()) return false;
  if (decision.final_decision === 'buy' || decision.final_decision === 'sell') {
    return ['entry_price', 'stop_loss', 'take_profit'].every(field => Number(decision[field]) > 0);
  }
  return true;
}

export function changeAnnotationType(draft: AnnotationDraft, nextType: AnnotationType): AnnotationDraft {
  return {
    ...draft,
    annotation_type: nextType,
    timeframe: nextType === 'm15_anchor' ? 'm15' : draft.timeframe,
    source_time: undefined,
  };
}

export type Timeframe = AnnotationDraft['timeframe'];

function lastIndex(bars: Bar[], viewEnd: number | null): number {
  return viewEnd === null ? bars.length - 1 : bars.findLastIndex(bar => utcMs(bar.time) <= viewEnd);
}

/** Index of the first candle drawn when `count` slots are visible and `pad` of them stay free on the right. */
export function viewStart(bars: Bar[], count: number, pad: number, viewEnd: number | null): number {
  return Math.max(0, lastIndex(bars, viewEnd) + 1 + pad - count);
}

/** New view end after moving `older` candles back (negative = forward); null means "follow the replay cursor". */
export function panTo(bars: Bar[], count: number, pad: number, viewEnd: number | null, older: number): number | null {
  const newest = bars.length - 1;
  const oldest = Math.min(newest, count - pad - 1);
  const next = Math.min(newest, Math.max(oldest, lastIndex(bars, viewEnd) - older));
  return next >= newest ? null : utcMs(bars[next].time);
}

/** Context pages are fetched once, so their still-open candle goes stale as the
 * replay advances; rebuild it from the M15 candles already closed. */
export function refreshForming(candles: Bar[], m15: Bar[]): Bar[] {
  const last = candles.at(-1);
  if (!last || last.integrity !== 'forming') return candles;
  const inside = m15.filter(bar => utcMs(bar.time) >= utcMs(last.time));
  if (!inside.length) return candles;
  return [...candles.slice(0, -1), {
    ...last,
    high: Math.max(...inside.map(bar => bar.high)),
    low: Math.min(...inside.map(bar => bar.low)),
    close: inside[inside.length - 1].close,
  }];
}

export function snapPrice(price: number, bar: Bar | undefined, tolerance: number): number {
  const nearest = bar && [bar.high, bar.low, bar.open, bar.close].reduce((best, value) =>
    Math.abs(value - price) < Math.abs(best - price) ? value : best);
  return nearest !== undefined && Math.abs(nearest - price) <= tolerance ? nearest : Number(price.toFixed(5));
}

export type TradeField = 'entry_price' | 'stop_loss' | 'take_profit';

export function riskReward(fields: DecisionFields): number | null {
  const entry = Number(fields.entry_price), stop = Number(fields.stop_loss), target = Number(fields.take_profit);
  if (!entry || !stop || !target) return null;
  const coherent = fields.final_decision === 'buy' ? stop < entry && entry < target
    : fields.final_decision === 'sell' && target < entry && entry < stop;
  return coherent ? Math.abs(target - entry) / Math.abs(entry - stop) : null;
}

/** Every key is always sent, blank or not, so records keep one shape. */
export const emptyDecision: DecisionFields = Object.fromEntries([
  'crt_valid', 'feeder_reference', 'swept_side', 'sweep_confirmed_at', 'key_level_valid', 'key_level_type', 'key_level_price',
  'key_level_available_at', 'key_level_touch_valid', 'begin_confirmation_search', 'model1_exists', 'model1_anchor_at', 'direction',
  'model1_confirmed_at', ...REASON_FIELDS, 'final_decision', 'entry_price', 'stop_loss', 'take_profit', 'discard_reason', 'data_issue_reason', 'notes',
].map(key => [key, '']));

export type DecisionTimeField = 'sweep_confirmed_at' | 'key_level_available_at' | 'model1_anchor_at' | 'model1_confirmed_at';

/** The UTC wall-clock numbers of a candle's real timestamp, formatted for a
 * `datetime-local` input -- matching this app's existing convention that a
 * typed "UTC" field means the literal clock digits, not the browser's own
 * timezone. Picking a candle should produce exactly what the user would have
 * had to type by hand. */
export function utcToDatetimeLocal(iso: string): string {
  const date = new Date(utcMs(iso));
  const pad = (value: number) => String(value).padStart(2, '0');
  return `${date.getUTCFullYear()}-${pad(date.getUTCMonth() + 1)}-${pad(date.getUTCDate())}T${pad(date.getUTCHours())}:${pad(date.getUTCMinutes())}`;
}

export function mergeOlderBars(current: Bar[], older: Bar[]): Bar[] {
  const seen = new Set(current.map(bar => bar.time));
  const merged = [...older.filter(bar => !seen.has(bar.time)), ...current];
  return merged.sort((a, b) => utcMs(a.time) - utcMs(b.time));
}

export type AnnotationDraft = {
  annotation_type: AnnotationType;
  timeframe: 'm15' | 'h4' | 'daily';
  source_time?: string;
  price?: string;
  documented_level_type?: string;
  notes?: string;
};

export function annotationPayload(draft: AnnotationDraft): Record<string, string | number | undefined> {
  const payload: Record<string, string | number | undefined> = {
    annotation_type: draft.annotation_type, timeframe: draft.timeframe,
    source_time: draft.source_time, documented_level_type: draft.documented_level_type, notes: draft.notes,
  };
  if (draft.annotation_type !== 'm15_anchor') {
    const price = Number(draft.price);
    if (!draft.price || !Number.isFinite(price) || price <= 0) throw new Error('A positive price is required for this annotation.');
    payload.price = price;
  }
  if (draft.annotation_type === 'key_level' && !draft.documented_level_type?.trim()) {
    throw new Error('Describe the documented Key Level type (charter terminology).');
  }
  if (['max', 'min', 'key_level', 'm15_anchor'].includes(draft.annotation_type) && !draft.source_time) {
    throw new Error('Select a candle on the chart first.');
  }
  return payload;
}

export function decisionPayload(decision: DecisionFields, cursor: string): Record<string, string | string[] | number | null | undefined> {
  if (!isDecisionReady(decision)) throw new Error('Add a decision and its reason; trades also need entry, stop, and target prices.');
  const asked = new Set<string>(readingPath(decision).map(question => question.field));
  const payload: Record<string, string | string[] | number | null | undefined> = {
    ...decision,
    ...Object.fromEntries(READING_FIELDS.filter(field => !asked.has(field)).map(field => [field, ''])),
    decision: decision.final_decision,
    reason: decision.final_decision === 'discard' ? decision.discard_reason
      : decision.final_decision === 'data_issue' ? decision.data_issue_reason!.trim()
        : decision.notes!.trim(),
  };
  for (const field of REASON_FIELDS) payload[field] = payload[field] ? String(payload[field]).split(',') : [];
  for (const field of ['sweep_confirmed_at', 'key_level_available_at', 'model1_anchor_at', 'model1_confirmed_at']) {
    const value = payload[field];
    if (!value || typeof value !== 'string') continue;
    const instant = utcMs(value);
    const availableAt = field === 'model1_anchor_at' ? instant + 15 * 60 * 1000 : instant;
    if (!Number.isFinite(instant) || availableAt > utcMs(cursor)) throw new Error(`${field.replaceAll('_', ' ')} must be available by the replay cursor.`);
    payload[field] = new Date(instant).toISOString();
  }
  for (const field of ['entry_price', 'stop_loss', 'take_profit', 'key_level_price']) {
    const value = payload[field];
    if (value == null || value === '') {
      payload[field] = null;
      continue;
    }
    const price = Number(value);
    if (!Number.isFinite(price) || price <= 0) throw new Error(`${field.replaceAll('_', ' ')} must be a positive price.`);
    payload[field] = price;
  }
  return payload;
}
