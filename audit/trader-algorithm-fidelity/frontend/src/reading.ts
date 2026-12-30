import type { DecisionFields } from './model.ts';

export type ReasonField = 'crt_invalid_reasons' | 'key_level_invalid_reasons' | 'touch_invalid_reasons' | 'model1_missing_reasons';
type ChoiceField = 'crt_valid' | 'swept_side' | 'key_level_valid' | 'key_level_touch_valid' | 'begin_confirmation_search' | 'model1_exists' | 'direction';
type CandleField = 'sweep_confirmed_at' | 'key_level_available_at' | 'model1_anchor_at' | 'model1_confirmed_at';
export type ReadingStep = 'crt' | 'key_level' | 'model1';

export type Question = { step: ReadingStep } & (
  | { kind: 'choice'; field: ChoiceField }
  | { kind: 'reasons'; field: ReasonField }
  | { kind: 'candle'; field: CandleField }
  | { kind: 'reference'; field: 'feeder_reference' }
  | { kind: 'type'; field: 'key_level_type' }
  | { kind: 'price'; field: 'key_level_price' }
);
export type QuestionId = Question['field'] | 'summary';

const why = (step: ReadingStep, field: ReasonField): Question => ({ step, kind: 'reasons', field });

const MAIN: Question[] = [
  { step: 'crt', kind: 'choice', field: 'crt_valid' },
  { step: 'crt', kind: 'reference', field: 'feeder_reference' },
  { step: 'crt', kind: 'choice', field: 'swept_side' },
  { step: 'crt', kind: 'candle', field: 'sweep_confirmed_at' },
  { step: 'key_level', kind: 'choice', field: 'key_level_valid' },
  { step: 'key_level', kind: 'type', field: 'key_level_type' },
  { step: 'key_level', kind: 'price', field: 'key_level_price' },
  { step: 'key_level', kind: 'candle', field: 'key_level_available_at' },
  { step: 'key_level', kind: 'choice', field: 'key_level_touch_valid' },
  { step: 'model1', kind: 'choice', field: 'begin_confirmation_search' },
  { step: 'model1', kind: 'choice', field: 'model1_exists' },
  { step: 'model1', kind: 'choice', field: 'direction' },
  { step: 'model1', kind: 'candle', field: 'model1_anchor_at' },
  { step: 'model1', kind: 'candle', field: 'model1_confirmed_at' },
];

/** A "no" to one of these ends the reading: it asks why (when there is a list) and jumps to the summary. */
const ENDINGS: Partial<Record<Question['field'], { why?: ReasonField; discard: string }>> = {
  crt_valid: { why: 'crt_invalid_reasons', discard: 'invalid_crt' },
  key_level_valid: { why: 'key_level_invalid_reasons', discard: 'no_key_level' },
  key_level_touch_valid: { why: 'touch_invalid_reasons', discard: 'invalid_touch' },
  begin_confirmation_search: { discard: '' },
  model1_exists: { why: 'model1_missing_reasons', discard: 'no_model1' },
};

export const REASON_FIELDS = Object.values(ENDINGS).flatMap(ending => ending.why ?? []);
export const READING_FIELDS = [...MAIN.map(question => question.field), ...REASON_FIELDS];

/** The questions that apply given the answers so far. Unanswered ones never block: skipping is always allowed. */
export function readingPath(fields: DecisionFields): Question[] {
  const path: Question[] = [];
  for (const question of MAIN) {
    if (question.field === 'sweep_confirmed_at' && fields.swept_side === 'none') continue;
    path.push(question);
    const ending = ENDINGS[question.field];
    if (ending && fields[question.field] === 'no') {
      if (ending.why) path.push(why(question.step, ending.why));
      break;
    }
  }
  return path;
}

export function nextQuestion(fields: DecisionFields, current: QuestionId): QuestionId {
  const path = readingPath(fields);
  return path[path.findIndex(question => question.field === current) + 1]?.field ?? 'summary';
}

export function suggestedDiscard(fields: DecisionFields): string {
  const ended = readingPath(fields).find(question => fields[question.field] === 'no');
  return (ended && ENDINGS[ended.field]?.discard) ?? '';
}
