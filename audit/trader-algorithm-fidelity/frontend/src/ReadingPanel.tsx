import type { Action } from './DecisionBar.tsx';
import type { Dict } from './i18n.ts';
import { formatClock, isDecisionReady, type DecisionFields } from './model.ts';
import { readingPath, suggestedDiscard, type Question, type QuestionId, type ReadingStep } from './reading.ts';
import { Seg } from './Seg.tsx';

type Props = {
  t: Dict;
  disabled: boolean;
  zone: 'ny' | 'utc';
  fields: DecisionFields;
  question: QuestionId;
  armed: string | null;
  referenceOpen: string | null;
  onChange: (field: string, value: string) => void;
  onAnswer: (field: Question['field'], value: string) => void;
  onAdvance: () => void;
  onOpen: (question: QuestionId) => void;
  onArm: () => void;
  onAction: (action: Action) => void;
};

const LEVEL_TYPES = ['FVG', 'Order Block', 'Breaker'];
const STEPS: ReadingStep[] = ['crt', 'key_level', 'model1'];

export function ReadingPanel({ t, disabled, zone, fields, question, armed, referenceOpen, onChange, onAnswer, onAdvance, onOpen, onArm, onAction }: Props) {
  const d = t.decision;
  const yesNo = [['yes', d.yes], ['no', d.no], ['uncertain', d.uncertain]] as const;
  const choices: Record<string, readonly (readonly [string, string])[]> = {
    swept_side: [['high', d.high], ['low', d.low], ['both', d.both], ['none', d.sideNone]],
    direction: [['bullish', d.bullish], ['bearish', d.bearish], ['undetermined', d.undetermined]],
  };
  const stepTitles: Record<ReadingStep, string> = { crt: d.stepCrtTitle, key_level: d.stepKeyLevelTitle, model1: d.stepModel1Title };

  const path = readingPath(fields);
  const position = path.findIndex(entry => entry.field === question);
  const current = path[position];
  const previous = current ? path[position - 1] : path.at(-1);

  function answerText({ field, kind }: Question): string {
    const value = fields[field];
    if (!value) return '';
    if (kind === 'choice') return (choices[field] ?? yesNo).find(([option]) => option === value)?.[1] ?? value;
    if (kind === 'reasons') return value.split(',').map(code => (d.reasons[field] as Record<string, string>)[code]).join(', ');
    if (kind === 'candle') return `${formatClock(`${value}:00Z`, zone).slice(5)} ${zone.toUpperCase()}`;
    return value;
  }

  const textInput = (field: 'feeder_reference' | 'key_level_type' | 'key_level_price', placeholder: string) =>
    <input name={field} aria-label={d.questions[field][0]} placeholder={placeholder} value={fields[field]} {...(field === 'key_level_price' ? { type: 'number', step: 'any' } : {})}
      onChange={event => onChange(field, event.target.value)} onKeyDown={event => { if (event.key === 'Enter') onAdvance(); }} />;

  function answerControl(entry: Question) {
    const { field } = entry;
    const value = fields[field] ?? '';
    const label = d.questions[field][0];
    if (entry.kind === 'choice') return <Seg name={field} label={label} value={value} options={choices[field] ?? yesNo} onChange={next => onAnswer(field, next)} />;
    if (entry.kind === 'reasons') {
      const chosen = value ? value.split(',') : [];
      return <div className="options" role="group" aria-label={label} data-name={field}>
        {Object.entries(d.reasons[entry.field]).map(([code, text]) => <button key={code} type="button" data-value={code} aria-pressed={chosen.includes(code)}
          onClick={() => onChange(field, (chosen.includes(code) ? chosen.filter(item => item !== code) : [...chosen, code]).join(','))}>{text}</button>)}
      </div>;
    }
    if (entry.kind === 'reference') return <>
      <button type="button" id="fill-reference" disabled={!referenceOpen} onClick={() => onAnswer(field, referenceOpen!)}>{d.useFeederReference} {referenceOpen}</button>
      {textInput(entry.field, d.feederReferencePlaceholder)}
    </>;
    if (entry.kind === 'type') return <>
      <Seg name={field} label={label} value={value} options={LEVEL_TYPES.map(type => [type, type] as const)} onChange={next => onAnswer(field, next)} />
      {textInput(entry.field, d.otherType)}
    </>;
    return <>
      <button type="button" className="pick wide" data-pick={field} data-value={value} aria-pressed={armed === field} onClick={onArm}>
        ⌖ {entry.kind === 'candle' ? answerText(entry) || d.pick : d.pickPrice}</button>
      {entry.kind === 'price' && textInput(entry.field, t.annotation.price)}
      {entry.kind === 'candle' && value && <button type="button" className="pick" onClick={() => onChange(field, '')}>{d.clear}</button>}
    </>;
  }

  function summary() {
    const discard = suggestedDiscard(fields);
    const direction = fields.model1_exists === 'yes' && fields.direction;
    const action = fields.final_decision;
    const suggested: Action[] = discard ? ['discard', 'wait'] : direction === 'bullish' ? ['buy', 'wait'] : direction === 'bearish' ? ['sell', 'wait'] : ['wait', 'discard'];
    const answered = path.filter(entry => fields[entry.field]);
    const ready = isDecisionReady(fields);
    return <>
      <ul className="answers">{answered.map(entry => <li key={entry.field}>
        <button type="button" data-edit={entry.field} title={d.edit} onClick={() => onOpen(entry.field)}><span>{d.questions[entry.field][0]}</span> <b>{answerText(entry)}</b></button>
      </li>)}</ul>
      {!answered.length && <p className="count">{d.summaryEmpty}</p>}
      <div className="options" id="outcome">
        {suggested.map(value => <button key={value} type="button" data-outcome={value} aria-pressed={action === value} onClick={() => onAction(value)}>
          {d.short[value]}{value === 'discard' && discard ? `: ${d.discardReasons[discard as keyof typeof d.discardReasons]}` : ''}</button>)}
        {ready && <button type="submit" form="decision-form" className="primary">{d.save}</button>}
        {action && !ready && <span className="count">{action === 'discard' ? d.missingDiscard : action === 'wait' ? d.missingNotes : d.missingTrade}</span>}
      </div>
    </>;
  }

  return <fieldset className="reading" disabled={disabled}>
    <ol className="steps">
      {STEPS.map(step => {
        const first = path.find(entry => entry.step === step);
        const done = path.some(entry => entry.step === step && fields[entry.field]);
        return <li key={step}><button type="button" data-step={step} data-done={done} aria-current={current?.step === step ? 'step' : undefined} disabled={!first} onClick={() => first && onOpen(first.field)}>{stepTitles[step]}</button></li>;
      })}
      <li><button type="button" data-step="summary" aria-current={current ? undefined : 'step'} onClick={() => onOpen('summary')}>{d.stepSummary}</button></li>
    </ol>
    <section className="question" data-question={current?.field ?? 'summary'} aria-live="polite">
      <h3>{current ? d.questions[current.field][0] : d.summaryTitle}</h3>
      {current && <p className="count">{d.questions[current.field][1]}</p>}
      {/* A double click must not also answer the question that replaces this one. */}
      <div className="answer" onClickCapture={event => { if (current && current.kind !== 'reasons' && event.detail > 1) event.stopPropagation(); }}>
        {current ? answerControl(current) : summary()}
      </div>
    </section>
    <div className="step-nav">
      <button type="button" id="question-back" disabled={!previous} onClick={() => previous && onOpen(previous.field)}>← {d.back}</button>
      {current && <button type="button" id="question-next" className={fields[current.field] ? 'primary' : ''} onClick={onAdvance}>{fields[current.field] ? d.continue : d.skip} →</button>}
    </div>
  </fieldset>;
}
