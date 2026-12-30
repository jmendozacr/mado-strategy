import type { Dict } from './i18n.ts';
import { changeAnnotationType, formatClock, type Annotation, type AnnotationDraft, type AnnotationType } from './model.ts';
import { Seg } from './Seg.tsx';

type Props = {
  t: Dict;
  disabled: boolean;
  zone: 'ny' | 'utc';
  draft: AnnotationDraft;
  armed: 'candle' | 'price' | null;
  annotations: Annotation[];
  error: string | null;
  manualPrice: string;
  onManualPrice: (price: string) => void;
  onChange: (draft: AnnotationDraft) => void;
  onArm: (what: 'candle' | 'price') => void;
  onSave: () => void;
};

export function annotationTypeLabels(t: Dict): Record<AnnotationType, string> {
  const a = t.annotation;
  return { key_level: a.typeKeyLevel, max: a.typeMax, min: a.typeMin, m15_anchor: a.typeM15Anchor, horizontal_level: a.typeHorizontal };
}

export function AnnotationPanel({ t, disabled, zone, draft, armed, annotations, error, manualPrice, onManualPrice, onChange, onArm, onSave }: Props) {
  const a = t.annotation;
  const labels = annotationTypeLabels(t);
  const type = draft.annotation_type;

  return <div className="marks">
    <fieldset disabled={disabled} title={a.hint}>
      <Seg name="annotation_type" label={t.decision.tabMarks} hint={a.hint} value={type} options={Object.entries(labels)}
        onChange={value => value && onChange(changeAnnotationType(draft, value as AnnotationType))} />
      {type !== 'horizontal_level' && <div className="field"><span className="field-label">{a.sourceCandle}</span>
        <button type="button" id="arm-annotation-source" className="pick wide" aria-pressed={armed === 'candle'} data-value={draft.source_time} onClick={() => onArm('candle')}>
          {draft.source_time ? `${draft.timeframe.toUpperCase()} · ${formatClock(draft.source_time, zone).slice(5)}` : `⌖ ${t.decision.pick}`}
        </button></div>}
      {type !== 'm15_anchor' && <label className="field"><span className="field-label" title={a.priceHint}>{a.price}</span>
        <span className="pick-row"><input id="annotation-price" type="number" step="any" value={draft.price ?? ''} onChange={event => onChange({ ...draft, price: event.target.value })} />
          <button type="button" className="pick" aria-label={t.decision.pickPrice} title={t.decision.pickPrice} aria-pressed={armed === 'price'} onClick={() => onArm('price')}>⌖</button></span></label>}
      {type === 'key_level' && <label className="field"><span className="field-label" title={a.levelTypeHint}>{a.levelType}</span>
        <input id="annotation-level-type" list="mark-level-types" placeholder={a.levelTypePlaceholder} value={draft.documented_level_type ?? ''} onChange={event => onChange({ ...draft, documented_level_type: event.target.value })} />
        <datalist id="mark-level-types"><option value="FVG" /><option value="Order Block" /><option value="Breaker" /></datalist></label>}
      <label className="field grow"><span className="field-label">{a.notes}</span>
        <input id="annotation-notes" value={draft.notes ?? ''} onChange={event => onChange({ ...draft, notes: event.target.value })} /></label>
      <button type="button" id="save-annotation" className="primary" onClick={onSave}>{a.save}</button>
    </fieldset>
    {error && <p className="notice error" role="alert">{error}</p>}
    <label className="manual" title={t.manualLevel.hint}>{t.manualLevel.label}
      <input id="manual-price" type="number" step="any" placeholder={t.manualLevel.placeholder} value={manualPrice} onChange={event => onManualPrice(event.target.value)} />
      {manualPrice && <button type="button" className="pick" id="clear-price" aria-label={t.manualLevel.clear} onClick={() => onManualPrice('')}>×</button>}
    </label>
    <ol className="records" id="annotation-list">{annotations.map(entry => <li key={entry.id}>
      <b>{labels[entry.annotation_type]}{entry.documented_level_type ? ` · ${entry.documented_level_type}` : ''}</b>
      <span>{entry.timeframe.toUpperCase()} · {formatClock(entry.source_time ?? entry.cursor_utc, zone)} · {entry.price ?? '—'}</span>
      {entry.notes && <span>{entry.notes}</span>}
    </li>)}</ol>
    {annotations.length === 0 && <p className="count">{a.historyEmpty}</p>}
  </div>;
}
