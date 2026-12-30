import { test, expect, type APIRequestContext, type Page } from '@playwright/test';

const api = 'http://127.0.0.1:8766';
type Case = { id: string; pair: string; model: string; date_ny: string; status: string };

async function open(page: Page) {
  await page.route('**/api/**', route => {
    const url = new URL(route.request().url());
    url.port = '8766';
    return route.continue({ url: url.toString() });
  });
  await page.goto('/');
  await expect(page.locator('[data-case]')).toHaveCount(30);
}

const listCases = async (request: APIRequestContext): Promise<Case[]> => (await request.get(`${api}/api/cases`)).json();
const replayOf = async (request: APIRequestContext, id: string) => (await request.get(`${api}/api/cases/${id}/replay`)).json();
const cursorOf = (page: Page) => page.locator('#cursor').getAttribute('data-cursor');
const times = (page: Page, chart: string) => page.locator(`#${chart}-chart g[data-time]`).evaluateAll(nodes => nodes.map(node => node.getAttribute('data-time')!));

async function unstarted(request: APIRequestContext, pair: string): Promise<Case> {
  const found = (await listCases(request)).find(item => item.pair === pair && item.status === 'not_started');
  expect(found).toBeTruthy();
  return found!;
}

async function start(page: Page, id: string) {
  await page.locator(`[data-case="${id}"]`).click();
  await page.locator('#start').click();
  await expect(page.locator('#next')).toBeEnabled({ timeout: 15_000 }); // may queue behind CSV scans of the previous case
}

async function next(page: Page) {
  const cursor = await cursorOf(page);
  await page.locator('#next').click();
  await expect.poll(() => cursorOf(page)).not.toBe(cursor);
  await expect(page.locator('[data-case]').first()).toBeEnabled();
}

const asks = (page: Page, question: string) => expect(page.locator('.question')).toHaveAttribute('data-question', question);

async function clickChart(page: Page, chart: string, xRatio: number, yRatio: number) {
  const box = (await page.locator(`#${chart}-chart`).boundingBox())!;
  await page.mouse.click(box.x + box.width * xRatio, box.y + box.height * yRatio);
}

test('a real case stays causal and its human decision survives reload', async ({ page, request }) => {
  test.setTimeout(60_000); // the deep daily history drives several real historical_context() scans
  await open(page);
  const cases = await listCases(request);
  expect(cases).toHaveLength(30);
  expect(Object.keys(cases[0]).sort()).toEqual(['date_ny', 'id', 'metric_eligible', 'model', 'pair', 'status']);

  const selected = cases.find(item => item.pair === 'EURUSD' && item.model === '9am' && item.date_ny === '2015-01-07')!;
  await start(page, selected.id);
  const before = await replayOf(request, selected.id);
  expect(before.m15.every((bar: { available_at: string }) => Date.parse(bar.available_at) <= Date.parse(before.cursor_utc))).toBe(true);

  await next(page);
  const after = await replayOf(request, selected.id);
  expect(after.m15).toHaveLength(before.m15.length + 1);
  expect(after.m15.every((bar: { available_at: string }) => Date.parse(bar.available_at) <= Date.parse(after.cursor_utc))).toBe(true);
  expect(after.h4.some((bar: { complete: boolean; available_at: string | null }) => !bar.complete && bar.available_at === null)).toBe(true);
  expect((await times(page, 'm15')).every(time => Date.parse(time) < Date.parse(after.cursor_utc))).toBe(true);

  await page.locator('[data-action="wait"]').click();
  await expect(page.locator('#save')).toBeDisabled(); // a reason is mandatory
  await page.locator('input[name="notes"]').fill('Browser verification only; not a trader judgment.');
  await page.locator('#save').click();
  await expect(page.locator('#tab-history b')).toHaveText('1');
  const saved = await replayOf(request, selected.id);
  expect(saved.decisions[0]).toMatchObject({ case_id: selected.id, decision: 'wait', cursor_utc: after.cursor_utc });

  // H4/Daily page back through real history without ever moving the replay cursor.
  const cursor = await cursorOf(page);
  for (const [tf, days] of [['h4', 10], ['daily', 60]] as const) {
    await page.locator(`#tf-${tf}`).click();
    const target = Date.parse(before.cursor_utc) - days * 86_400_000;
    await expect(async () => {
      await page.locator('[data-action="pan-earlier"]').click();
      const oldest = Math.min(...(await times(page, tf)).map(time => Date.parse(time)));
      expect(oldest).toBeLessThan(target);
    }).toPass({ timeout: 15_000 });
  }
  expect(await cursorOf(page)).toBe(cursor);
  await page.locator('[data-action="latest"]').click();

  await expect(page.locator('#finish')).toBeDisabled();
  for (let step = 0; step < 15; step += 1) await next(page);
  await expect(page.locator('#next')).toBeDisabled();
  await page.locator('[data-action="wait"]').click();
  await page.locator('input[name="notes"]').fill('No trade by the end of the review window.');
  await page.locator('#save').click();
  await expect(page.locator('#finish')).toBeEnabled();
  await page.locator('#finish').click();
  await expect.poll(async () => (await replayOf(request, selected.id)).case.status).toBe('finished');
  await page.reload();
  await page.locator(`[data-case="${selected.id}"]`).click();
  await expect(page.locator('#tab-history b')).toHaveText('2');
  await expect(page.locator(`[data-case="${selected.id}"]`)).toHaveAttribute('data-status', 'finished');
});

test('a slow context response for a previous case never contaminates the one switched to', async ({ page, request }) => {
  await open(page);
  const eurusd = await unstarted(request, 'EURUSD'), usdcad = await unstarted(request, 'USDCAD');

  // Its time must land inside USDCAD's own visible window, or the chart would
  // hide it whether or not it contaminated state.
  let poisonTime = '';
  let intercepted = false;
  let release = () => {};
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route(`**/api/cases/${eurusd.id}/context*`, async route => {
    intercepted = true;
    await gate;
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({
      timeframe: 'h4', next_before: null, exhausted: true,
      candles: [{ time: poisonTime, available_at: poisonTime, open: 1, high: 1, low: 1, close: 1, complete: true, integrity: 'complete', gap_slots: [] }],
    }) });
  });

  await start(page, eurusd.id);
  await expect.poll(() => intercepted).toBe(true);
  await start(page, usdcad.id);
  await next(page);
  const cursor = await cursorOf(page);
  poisonTime = new Date(Date.parse(cursor!) - 2 * 60 * 60 * 1000).toISOString().replace('Z', '+00:00');

  const late = page.waitForResponse(response => response.url().includes(`/cases/${eurusd.id}/context`));
  release();
  await late;
  await page.waitForTimeout(300); // let the resolved promise's .then/setState chain flush
  expect(await cursorOf(page)).toBe(cursor);
  await page.locator('#tf-h4').click();
  expect(await times(page, 'h4')).not.toContain(poisonTime);

  // The stale response must not have left paging stuck for the current case.
  await expect.poll(async () => (await times(page, 'h4')).length, { timeout: 10_000 }).toBeGreaterThan(20);
});

test('switching cases clears unsaved input but keeps saved marks', async ({ page, request }) => {
  await open(page);
  const eurusd = await unstarted(request, 'EURUSD'), usdcad = await unstarted(request, 'USDCAD');
  await start(page, eurusd.id);

  await page.locator('#tab-marks').click();
  await page.locator('[data-value="horizontal_level"]').click();
  await page.locator('#annotation-price').fill('1.23456');
  await page.locator('#save-annotation').click();
  await expect(page.locator('#tab-marks b')).toHaveText('1');

  await page.locator('[data-value="key_level"]').click();
  await page.locator('#arm-annotation-source').click();
  await clickChart(page, 'm15', 0.3, 0.5);
  await expect(page.locator('#arm-annotation-source')).toHaveAttribute('data-value', /\d{4}-/);
  await page.locator('#annotation-price').fill('1.3579');
  await page.locator('#annotation-level-type').fill('Order Block (unsaved draft)');
  await page.locator('#manual-price').fill('1.4242');
  await page.locator('[data-action="wait"]').click();
  await page.locator('input[name="notes"]').fill('unsaved');

  await start(page, usdcad.id);
  for (const field of ['#annotation-price', '#manual-price', '#annotation-level-type', 'input[name="notes"]']) await expect(page.locator(field)).toHaveValue('');
  await expect(page.locator('#arm-annotation-source')).not.toHaveAttribute('data-value', /./);
  await expect(page.locator('[data-action="wait"]')).toHaveAttribute('aria-pressed', 'false');
  await expect(page.locator('#tab-marks b')).toHaveText('0');

  const { annotations } = await replayOf(request, eurusd.id);
  expect(annotations).toHaveLength(1);
  expect(annotations[0]).toMatchObject({ price: 1.23456, timeframe: 'm15' });
});

test('marks take their candle, timeframe and extreme price from the chart', async ({ page, request }) => {
  await open(page);
  const selected = await unstarted(request, 'AUDUSD');
  await start(page, selected.id);
  await page.locator('#tab-marks').click();

  await page.locator('#tf-h4').click();
  await page.locator('[data-value="max"]').click();
  await page.locator('#arm-annotation-source').click();
  await clickChart(page, 'h4', 0.6, 0.5);
  await page.locator('#save-annotation').click();
  await expect(page.locator('#tab-marks b')).toHaveText('1');

  // An M15 anchor can only come from M15, so arming it switches the chart there.
  await page.locator('[data-value="m15_anchor"]').click();
  await page.locator('#arm-annotation-source').click();
  await expect(page.locator('#m15-chart')).toBeVisible();
  await clickChart(page, 'm15', 0.3, 0.5);
  await page.locator('#save-annotation').click();
  await expect(page.locator('#tab-marks b')).toHaveText('2');

  const replay = await replayOf(request, selected.id);
  const [max, anchor] = replay.annotations;
  expect(max).toMatchObject({ annotation_type: 'max', timeframe: 'h4' });
  const context = await (await request.get(`${api}/api/cases/${selected.id}/context?timeframe=h4&page_days=21`)).json();
  expect(context.candles.find((bar: { time: string }) => bar.time === max.source_time).high).toBe(max.price);
  expect(anchor).toMatchObject({ annotation_type: 'm15_anchor', timeframe: 'm15' });
  expect(replay.m15.some((bar: { time: string }) => bar.time === anchor.source_time)).toBe(true);
});

test('a trade is recorded with three chart clicks and the reading fields', async ({ page, request }) => {
  await open(page);
  const selected = await unstarted(request, 'EURUSD');
  await start(page, selected.id);
  await next(page);
  await next(page);

  await page.locator('[data-name="crt_valid"] [data-value="yes"]').click();
  await page.locator('#fill-reference').click();
  await asks(page, 'swept_side');
  await page.locator('[data-value="low"]').click();
  await asks(page, 'sweep_confirmed_at');
  await clickChart(page, 'm15', 0.2, 0.5); // chart questions are armed on arrival
  await page.locator('[data-value="yes"]').click();
  await page.locator('[data-value="FVG"]').click();
  await asks(page, 'key_level_price');
  await clickChart(page, 'm15', 0.3, 0.5);
  await asks(page, 'key_level_available_at');
  await page.locator('#question-next').click(); // skipped
  await page.locator('[data-value="yes"]').click();
  await page.locator('[data-value="yes"]').click();
  await page.locator('[data-value="yes"]').click();
  await page.locator('#tf-h4').click();
  await page.locator('[data-value="bullish"]').click();
  await asks(page, 'model1_anchor_at');
  await expect(page.locator('#m15-chart')).toBeVisible();
  await clickChart(page, 'm15', 0.4, 0.5);
  await asks(page, 'model1_confirmed_at');
  await page.locator('#question-back').click();
  const anchor = await page.locator('[data-pick="model1_anchor_at"]').getAttribute('data-value');
  expect(anchor).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/);
  await page.locator('[data-step="summary"]').click();

  await page.locator('[data-outcome="buy"]').click();
  await clickChart(page, 'm15', 0.8, 0.5);
  await clickChart(page, 'm15', 0.8, 0.8);
  await clickChart(page, 'm15', 0.8, 0.2);
  await expect(page.locator('.ratio')).toHaveText(/^\d+\.\dR$/);
  await expect(page.locator('#m15-chart .level.target')).toBeVisible();
  await page.locator('input[name="notes"]').fill('Prices picked on the chart.');
  await page.keyboard.press('Enter');
  await expect(page.locator('#tab-history b')).toHaveText('1');

  const [decision] = (await replayOf(request, selected.id)).decisions;
  expect(decision).toMatchObject({ decision: 'buy', crt_valid: 'yes', swept_side: 'low', key_level_type: 'FVG', key_level_available_at: '', direction: 'bullish', notes: 'Prices picked on the chart.' });
  expect(decision.stop_loss).toBeLessThan(decision.entry_price);
  expect(decision.entry_price).toBeLessThan(decision.take_profit);
  // Compare instants: the backend round-trips "+00:00", not JS's "Z".
  expect(Date.parse(decision.model1_anchor_at)).toBe(Date.parse(`${anchor}:00Z`));
});

test('an invalid CRT asks why, skips the rest, and keeps the discard reason in step with the reading', async ({ page, request }) => {
  await open(page);
  const selected = await unstarted(request, 'AUDUSD');
  await start(page, selected.id);

  await page.locator('#question-next').click(); // skipping needs no answer
  await asks(page, 'feeder_reference');
  await page.locator('#question-back').click();
  await page.locator('[data-value="no"]').dblclick(); // the second click must not answer the next question
  await asks(page, 'crt_invalid_reasons');
  await page.locator('[data-value="no_key_level"]').click();
  await page.locator('[data-value="timing"]').click();
  await page.locator('#question-next').click();
  await asks(page, 'summary');
  await expect(page.locator('[data-step="key_level"]')).toBeDisabled();
  await page.locator('[data-outcome="discard"]').click();
  await expect(page.locator('select[name="discard_reason"]')).toHaveValue('invalid_crt');

  // Changing the answer reopens the other steps and moves the discard reason with it.
  await page.locator('[data-edit="crt_valid"]').click();
  await page.locator('[data-value="yes"]').click();
  await page.locator('[data-step="key_level"]').click();
  await page.locator('[data-value="no"]').click();
  await expect(page.locator('select[name="discard_reason"]')).toHaveValue('no_key_level');
  await page.locator('[data-value="no_level"]').click();
  await page.locator('#question-next').click();
  await page.locator('#outcome button[type="submit"]').click();
  await expect(page.locator('#tab-history b')).toHaveText('1');
  await asks(page, 'crt_valid');

  const [decision] = (await replayOf(request, selected.id)).decisions;
  expect(decision).toMatchObject({ decision: 'discard', reason: 'no_key_level', crt_valid: 'yes', crt_invalid_reasons: [], key_level_invalid_reasons: ['no_level'] });
});

test('timeframes zoom independently, share the panned instant, and the keyboard drives the replay', async ({ page, request }) => {
  await open(page);
  const selected = await unstarted(request, 'USDCAD');
  await start(page, selected.id);
  await next(page);
  const m15 = await times(page, 'm15');

  await page.keyboard.press('2');
  await expect.poll(async () => (await times(page, 'h4')).length, { timeout: 10_000 }).toBeGreaterThan(30);
  const h4 = (await times(page, 'h4')).length;
  await page.locator('[data-action="zoom-in"]').click();
  expect((await times(page, 'h4')).length).toBeLessThan(h4);
  await page.keyboard.press('1');
  expect(await times(page, 'm15')).toEqual(m15);

  const cursor = await cursorOf(page);
  await page.locator('[data-action="pan-earlier"]').click();
  const panned = await times(page, 'm15');
  expect(Date.parse(panned[0])).toBeLessThan(Date.parse(m15[0]));
  await page.keyboard.press('2');
  await expect(page.locator('[data-action="latest"]')).toBeVisible(); // still at the panned instant
  expect(await cursorOf(page)).toBe(cursor); // panning never moves the replay

  await page.keyboard.press('ArrowRight');
  await expect.poll(() => cursorOf(page)).not.toBe(cursor);
  await expect(page.locator('[data-action="latest"]')).toHaveCount(0); // a new candle returns to the live edge

  const typed = await cursorOf(page);
  await page.locator('input[name="notes"]').focus();
  await page.keyboard.press('ArrowRight');
  await page.keyboard.type('v 1');
  await page.waitForTimeout(300);
  expect(await cursorOf(page)).toBe(typed); // shortcuts stay off while typing
  await expect(page.locator('[data-action="sell"]')).toHaveAttribute('aria-pressed', 'false');
});

test('the filters narrow the list without changing the open case', async ({ page }) => {
  await open(page);
  const title = await page.locator('#case-title').textContent();
  await page.locator('#filter-pair').selectOption('AUDUSD');
  await page.locator('#filter-model').selectOption('9am');
  const tags = await page.locator('.case-tag').allTextContents();
  expect(tags.length).toBeGreaterThan(0);
  expect(new Set(tags)).toEqual(new Set(['AUDUSD · 9AM']));
  await expect(page.locator('#case-title')).toHaveText(title!);
});

test('a case with missing data only offers the data-problem record', async ({ page, request }) => {
  await open(page);
  // No pilot case starts with a gap, so the server's flag is simulated; its own rules are covered in tests/.
  const selected = await unstarted(request, 'AUDUSD');
  await page.route(`**/api/cases/${selected.id}/start`, async route => {
    const url = new URL(route.request().url());
    url.port = '8766';
    const response = await route.fetch({ url: url.toString() });
    const body = await response.json();
    await route.fulfill({ response, json: { ...body, case: { ...body.case, integrity: 'non_evaluable' } } });
  });
  await start(page, selected.id);
  await expect(page.locator('#integrity')).toHaveClass(/no/);
  await expect(page.locator('.actions button')).toHaveCount(1);
  await page.locator('[data-action="data_issue"]').click();
  await expect(page.locator('#save')).toBeDisabled();
  await page.locator('input[name="data_issue_reason"]').fill('Missing M15 candles.');
  await expect(page.locator('#save')).toBeEnabled();
});

test('nothing overflows sideways on a phone', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await open(page);
  for (const tab of ['reading', 'marks']) {
    await page.locator(`#tab-${tab}`).click();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  }
});

test('an unavailable API reports its 502 error clearly', async ({ page }) => {
  await page.route('**/api/cases', route => route.fulfill({ status: 502, contentType: 'text/plain', body: 'Bad Gateway' }));
  await page.goto('/');
  await expect(page.locator('#notice')).toContainText('502');
});
