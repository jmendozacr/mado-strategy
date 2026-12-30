import type { FormEvent } from 'react';
import type { Dict } from './i18n.ts';
import { isDecisionReady, riskReward, type DecisionFields, type TradeField } from './model.ts';

export type Action = 'buy' | 'sell' | 'wait' | 'discard' | 'data_issue';

type Props = {
  t: Dict;
  active: boolean;
  busy: boolean;
  nonEvaluable: boolean;
  fields: DecisionFields;
  guide: string;
  armed: string | null;
  picking: string;
  onCancelPick: () => void;
  onChange: (field: string, value: string) => void;
  onAction: (action: Action) => void;
  onArm: (field: TradeField) => void;
  onSave: () => void;
};

export function DecisionBar({ t, active, busy, nonEvaluable, fields, guide, armed, picking, onCancelPick, onChange, onAction, onArm, onSave }: Props) {
  const d = t.decision;
  const action = fields.final_decision;
  const trading = action === 'buy' || action === 'sell';
  const ratio = riskReward(fields);
  const complete = Boolean(fields.entry_price && fields.stop_loss && fields.take_profit);
  // The server only accepts a data-problem record for a non-evaluable case.
  const actions: Action[] = nonEvaluable ? ['data_issue'] : ['buy', 'sell', 'wait', 'discard'];
  const prices: [TradeField, string, string][] = [
    ['entry_price', t.chart.entry, d.entryPriceHint], ['stop_loss', t.chart.stop, d.stopLossHint], ['take_profit', t.chart.target, d.takeProfitHint],
  ];
  const reasonField = action === 'data_issue' ? 'data_issue_reason' : 'notes';

  function submit(event: FormEvent) {
    event.preventDefault();
    onSave();
  }

  return <form className="decide" id="decision-form" onSubmit={submit}>
    <fieldset disabled={!active || busy}>
      <div className="actions">
        {actions.map(value => <button key={value} type="button" data-action={value} aria-pressed={action === value} onClick={() => onAction(value)}>
          {d.short[value]} <kbd>{d.keys[value]}</kbd>
        </button>)}
      </div>
      <input name={reasonField} className="reason" aria-label={d.notes} title={d.notesHint} autoComplete="off"
        placeholder={action === 'data_issue' ? d.dataIssueReasonPlaceholder : d.notes}
        value={fields[reasonField]} onChange={event => onChange(reasonField, event.target.value)} />
      <button id="save" type="submit" className="primary" disabled={!isDecisionReady(fields)}>{d.save}</button>
    </fieldset>
    <div className="decide-row">
      <fieldset disabled={!active || busy}>
        {trading && prices.map(([field, label, hint]) => <label key={field} className="price" title={hint}>{label}
          <span className="pick-row">
            <input name={field} type="number" step="any" value={fields[field]} onChange={event => onChange(field, event.target.value)} />
            <button type="button" className="pick" aria-label={`${label}: ${d.pickPrice}`} title={d.pickPrice} aria-pressed={armed === field} onClick={() => onArm(field)}>⌖</button>
          </span>
        </label>)}
        {trading && ratio !== null && <output className="ratio">{ratio.toFixed(1)}R</output>}
        {action === 'discard' && <select name="discard_reason" aria-label={d.discardReason} value={fields.discard_reason} onChange={event => onChange('discard_reason', event.target.value)}>
          <option value="">{d.discardReasonPlaceholder}</option>
          {Object.entries(d.discardReasons).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>}
      </fieldset>
      {picking
        ? <p className="picking" role="status">⌖ {t.chart.picking(picking)} <button type="button" onClick={onCancelPick}>{t.chart.cancel}</button></p>
        : <p className="guide" id="guide" role="status">{trading && complete && ratio === null ? d.guideDirection : guide}</p>}
    </div>
  </form>;
}
