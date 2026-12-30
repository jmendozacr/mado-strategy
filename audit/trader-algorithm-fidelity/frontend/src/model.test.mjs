import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { annotationPayload, barsThrough, changeAnnotationType, decisionPayload, emptyDecision, feederLabel, formatClock, isDecisionReady, mergeOlderBars, panTo, refreshForming, riskReward, snapPrice, utcToDatetimeLocal, viewStart } from './model.ts';
import { nextQuestion, readingPath, suggestedDiscard } from './reading.ts';

describe('causal replay view', () => {
  const bars = [
    { time: '2025-01-07T14:00:00+00:00', available_at: '2025-01-07T14:15:00+00:00', open: 1, high: 2, low: 0.5, close: 1.5 },
    { time: '2025-01-07T14:15:00+00:00', available_at: '2025-01-07T14:30:00+00:00', open: 1.5, high: 2, low: 1, close: 1.8 },
  ];

  it('never presents an M15 before its close', () => {
    assert.deepEqual(barsThrough(bars, '2025-01-07T14:15:00+00:00'), [bars[0]]);
  });

  it('retains a partial H4 supplied by the bounded API', () => {
    const h4 = { ...bars[0], available_at: null };
    assert.deepEqual(barsThrough([h4], '2025-01-07T14:15:00+00:00'), [h4]);
  });

  it('requires a reason and trade prices before saving', () => {
    assert.equal(isDecisionReady({ final_decision: 'wait' }), false);
    assert.equal(isDecisionReady({ final_decision: 'buy', notes: 'Valid', entry_price: '1.2', stop_loss: '1.1' }), false);
    assert.equal(isDecisionReady({ final_decision: 'wait', notes: 'No confirmation yet' }), true);
    assert.equal(isDecisionReady({ final_decision: 'data_issue', notes: 'Some note' }), false);
    assert.equal(isDecisionReady({ final_decision: 'data_issue', data_issue_reason: 'M15 gap at 14:15 UTC' }), true);
  });

  it('rejects a forming M15 anchor and normalizes the saved payload', () => {
    assert.throws(() => decisionPayload({ final_decision: 'wait', notes: 'Wait', model1_anchor_at: '2025-01-07T14:15' }, '2025-01-07T14:15:00+00:00'), /replay cursor/);
    const payload = decisionPayload({ final_decision: 'buy', notes: 'Confirmed', entry_price: '1.2', stop_loss: '1.1', take_profit: '1.4' }, '2025-01-07T14:15:00+00:00');
    assert.equal(payload.entry_price, 1.2);
    assert.equal(payload.reason, 'Confirmed');
  });

  it('records data issues as a distinct non-judgment and interprets entered wall time as UTC', () => {
    const payload = decisionPayload({
      final_decision: 'data_issue',
      data_issue_reason: 'Missing M15 candle at 14:15 UTC',
      sweep_confirmed_at: '2025-01-07T14:00',
    }, '2025-01-07T14:15:00+00:00');
    assert.equal(payload.decision, 'data_issue');
    assert.equal(payload.data_issue_reason, 'Missing M15 candle at 14:15 UTC');
    assert.equal(payload.reason, 'Missing M15 candle at 14:15 UTC');
    assert.equal(payload.sweep_confirmed_at, '2025-01-07T14:00:00.000Z');
  });

  it('merges an older historical context page without duplicating bars', () => {
    const current = [{ time: '2025-01-08T00:00:00+00:00', available_at: '2025-01-08T04:00:00+00:00', open: 1, high: 1, low: 1, close: 1 }];
    const older = [
      { time: '2025-01-07T20:00:00+00:00', available_at: '2025-01-08T00:00:00+00:00', open: 1, high: 1, low: 1, close: 1 },
      { time: '2025-01-08T00:00:00+00:00', available_at: '2025-01-08T04:00:00+00:00', open: 9, high: 9, low: 9, close: 9 },
    ];
    const merged = mergeOlderBars(current, older);
    assert.equal(merged.length, 2);
    assert.equal(merged[0].time, '2025-01-07T20:00:00+00:00');
    assert.equal(merged[1].open, 1);
  });

  it('labels only the four documented feeder opens, in New York time', () => {
    assert.equal(feederLabel('2025-01-07T14:00:00+00:00'), '9AM');
    assert.equal(feederLabel('2025-01-07T18:00:00+00:00'), null);
  });

  it('formats a UTC instant in New York wall time when requested', () => {
    assert.equal(formatClock('2025-01-07T14:00:00+00:00', 'ny'), '2025-01-07 09:00');
    assert.equal(formatClock('2025-01-07T14:00:00+00:00', 'utc'), '2025-01-07 14:00');
  });

  it('requires a selected candle for candle-sourced annotation types', () => {
    assert.throws(() => annotationPayload({ annotation_type: 'max', timeframe: 'm15', price: '1.2' }), /Select a candle/);
    assert.throws(() => annotationPayload({ annotation_type: 'key_level', timeframe: 'h4', price: '1.2', source_time: '2025-01-07T09:00:00+00:00' }), /documented Key Level/);
    const payload = annotationPayload({ annotation_type: 'horizontal_level', timeframe: 'h4', price: '1.2345' });
    assert.equal(payload.price, 1.2345);
    assert.equal(payload.source_time, undefined);
  });

  it('forces the m15 timeframe and clears a stale source candle when switching to an M15 anchor', () => {
    const fromH4 = { annotation_type: 'key_level', timeframe: 'h4', source_time: '2025-01-07T14:00:00+00:00', price: '1.2' };
    const switched = changeAnnotationType(fromH4, 'm15_anchor');
    assert.equal(switched.timeframe, 'm15');
    assert.equal(switched.source_time, undefined);
    assert.equal(switched.price, '1.2');

    const backToKeyLevel = changeAnnotationType(switched, 'key_level');
    assert.equal(backToKeyLevel.timeframe, 'm15');
    assert.equal(backToKeyLevel.source_time, undefined);
  });

  const series = count => Array.from({ length: count }, (_, i) => {
    const time = new Date(Date.UTC(2025, 0, 7) + i * 900000).toISOString();
    return { time, available_at: time, open: 1, high: 1, low: 1, close: 1 };
  });

  it('keeps the last candle at the view end, leaving the requested free slots', () => {
    assert.equal(viewStart(series(100), 40, 10, null), 70);
    assert.equal(viewStart(series(5), 40, 10, null), 0);
    assert.equal(viewStart(series(100), 40, 10, Date.parse(series(100)[79].time)), 50);
  });

  it('pans by candles between the oldest full view and the live edge', () => {
    const bars = series(100);
    assert.equal(panTo(bars, 40, 10, null, 5), Date.parse(bars[94].time));
    assert.equal(panTo(bars, 40, 10, null, 500), Date.parse(bars[29].time));
    assert.equal(panTo(bars, 40, 10, Date.parse(bars[94].time), -500), null);
  });

  it('rolls the forming daily candle forward from closed M15 only, leaving closed days alone', () => {
    const day = { time: '2025-01-06T22:00:00+00:00', available_at: null, open: 5, high: 6, low: 4, close: 5, complete: false, integrity: 'forming' };
    const closed = { ...day, time: '2025-01-05T22:00:00+00:00', available_at: '2025-01-06T22:00:00+00:00', complete: true, integrity: 'complete' };
    const m15 = [
      { time: '2025-01-06T21:45:00+00:00', available_at: '', open: 1, high: 99, low: 1, close: 1 },
      { time: '2025-01-06T22:00:00+00:00', available_at: '', open: 5, high: 8, low: 5, close: 7 },
      { time: '2025-01-06T22:15:00+00:00', available_at: '', open: 7, high: 7, low: 3, close: 3.5 },
    ];
    const [first, last] = refreshForming([closed, day], m15);
    assert.deepEqual(first, closed);
    assert.deepEqual([last.open, last.high, last.low, last.close], [5, 8, 3, 3.5]);
    assert.deepEqual(refreshForming([closed], m15), [closed]);
  });

  it('snaps a picked price to a nearby candle extreme, otherwise keeps five decimals', () => {
    const bar = { time: '', available_at: '', open: 1.1, high: 1.105, low: 1.095, close: 1.102 };
    assert.equal(snapPrice(1.10497, bar, 0.0001), 1.105);
    assert.equal(snapPrice(1.1078912, bar, 0.0001), 1.10789);
  });

  it('computes reward per unit of risk only for a coherent trade', () => {
    assert.equal(riskReward({ final_decision: 'buy', entry_price: '1.2', stop_loss: '1.1', take_profit: '1.4' })?.toFixed(2), '2.00');
    assert.equal(riskReward({ final_decision: 'sell', entry_price: '1.2', stop_loss: '1.1', take_profit: '1.4' }), null);
    assert.equal(riskReward({ final_decision: 'buy', entry_price: '1.2' }), null);
  });

  it('keeps the saved record shape when optional reading fields are left blank', () => {
    const payload = decisionPayload({ ...emptyDecision, final_decision: 'wait', notes: 'Nothing yet' }, '2025-01-07T14:15:00+00:00');
    for (const field of ['crt_valid', 'feeder_reference', 'swept_side', 'sweep_confirmed_at', 'key_level_valid', 'key_level_type',
      'key_level_available_at', 'key_level_touch_valid', 'begin_confirmation_search', 'model1_exists', 'model1_anchor_at', 'direction',
      'model1_confirmed_at', 'discard_reason', 'data_issue_reason']) assert.equal(payload[field], '', field);
    for (const field of ['key_level_price', 'entry_price', 'stop_loss', 'take_profit']) assert.equal(payload[field], null, field);
  });

  it('formats a picked candle as UTC wall-clock digits for a datetime-local field', () => {
    assert.equal(utcToDatetimeLocal('2015-01-07T14:15:00+00:00'), '2015-01-07T14:15');
    // A candle's real timestamp always carries full minute precision already,
    // but the formatter must still zero-pad single-digit months/days/hours.
    assert.equal(utcToDatetimeLocal('2015-01-07T04:05:00+00:00'), '2015-01-07T04:05');
  });
});

describe('guided reading', () => {
  const asked = fields => readingPath({ ...emptyDecision, ...fields }).map(question => question.field);

  it('asks every main question when nothing is answered, so each one can be skipped', () => {
    assert.deepEqual(asked({}), ['crt_valid', 'feeder_reference', 'swept_side', 'sweep_confirmed_at', 'key_level_valid', 'key_level_type',
      'key_level_price', 'key_level_available_at', 'key_level_touch_valid', 'begin_confirmation_search', 'model1_exists', 'direction',
      'model1_anchor_at', 'model1_confirmed_at']);
  });

  it('asks why after a "no" and then goes straight to the summary', () => {
    assert.deepEqual(asked({ crt_valid: 'no' }), ['crt_valid', 'crt_invalid_reasons']);
    assert.equal(asked({ key_level_valid: 'no' }).at(-1), 'key_level_invalid_reasons');
    assert.equal(asked({ key_level_touch_valid: 'no' }).at(-1), 'touch_invalid_reasons');
    assert.equal(asked({ model1_exists: 'no' }).at(-1), 'model1_missing_reasons');
    assert.equal(asked({ begin_confirmation_search: 'no' }).at(-1), 'begin_confirmation_search');
    assert.equal(nextQuestion({ ...emptyDecision, crt_valid: 'no' }, 'crt_invalid_reasons'), 'summary');
    assert.equal(nextQuestion({ ...emptyDecision, crt_valid: 'uncertain' }, 'crt_valid'), 'feeder_reference');
  });

  it('does not ask when the sweep happened if no side was swept', () => {
    assert.equal(nextQuestion({ ...emptyDecision, swept_side: 'none' }, 'swept_side'), 'key_level_valid');
  });

  it('suggests the discard reason of the "no" that ended the reading', () => {
    assert.equal(suggestedDiscard({ ...emptyDecision, crt_valid: 'no', model1_exists: 'no' }), 'invalid_crt');
    assert.equal(suggestedDiscard({ ...emptyDecision, key_level_touch_valid: 'no' }), 'invalid_touch');
    assert.equal(suggestedDiscard({ ...emptyDecision, crt_valid: 'yes' }), '');
  });

  it('saves reasons as lists and drops answers left behind on an abandoned branch', () => {
    const payload = decisionPayload({ ...emptyDecision, crt_valid: 'no', crt_invalid_reasons: 'no_key_level,timing', key_level_price: '1.2',
      model1_exists: 'yes', final_decision: 'discard', discard_reason: 'invalid_crt' }, '2025-01-07T14:15:00+00:00');
    assert.deepEqual(payload.crt_invalid_reasons, ['no_key_level', 'timing']);
    assert.deepEqual(payload.touch_invalid_reasons, []);
    assert.equal(payload.key_level_price, null);
    assert.equal(payload.model1_exists, '');
  });
});
