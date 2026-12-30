import { useEffect, useRef, useState, type PointerEvent } from 'react';
import type { Dict } from './i18n.ts';
import { feederLabel, formatClock, snapPrice, utcMs, viewStart, type Bar, type PriceLevel, type Timeframe } from './model.ts';

export type Session = { referenceOpen: number; open: number; close: number; high: number; low: number };
export type TradeOverlay = { from: number; entry?: number; stop?: number; target?: number };

type Props = {
  t: Dict;
  timeframe: Timeframe;
  bars: Bar[];
  count: number;
  pad: number;
  viewEnd: number | null;
  zone: 'ny' | 'utc';
  session: Session | null;
  trade: TradeOverlay | null;
  marks: PriceLevel[];
  picking: 'candle' | 'price' | null;
  onPick: (bar: Bar, price: number) => void;
  onPan: (older: number) => void;
  onZoom: (factor: number) => void;
};

const STEP_MS: Record<Timeframe, number> = { m15: 9e5, h4: 144e5, daily: 864e5 };
const GUTTER = 72, FOOT = 24, HEAD = 18, SNAP_PX = 9;

function gridStep(range: number): number {
  const raw = range / 6, magnitude = 10 ** Math.floor(Math.log10(raw));
  return magnitude * ([1, 2, 5, 10].find(multiple => multiple * magnitude >= raw) ?? 10);
}

export function Chart({ t, timeframe, bars, count, pad, viewEnd, zone, session, trade, marks, picking, onPick, onPan, onZoom }: Props) {
  const c = t.chart;
  const wrap = useRef<HTMLDivElement | null>(null);
  const [size, setSize] = useState({ width: 900, height: 420 });
  const [hover, setHover] = useState<{ x: number; y: number } | null>(null);
  const drag = useRef<{ x: number; moved: boolean } | null>(null);
  const zoomRef = useRef(onZoom);
  zoomRef.current = onZoom;

  useEffect(() => {
    const element = wrap.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) => setSize({ width: entry.contentRect.width, height: entry.contentRect.height }));
    observer.observe(element);
    // React registers wheel listeners as passive, which would let the page scroll while zooming.
    const wheel = (event: WheelEvent) => { event.preventDefault(); zoomRef.current(event.deltaY < 0 ? 0.85 : 1.18); };
    element.addEventListener('wheel', wheel, { passive: false });
    return () => { observer.disconnect(); element.removeEventListener('wheel', wheel); };
  }, []);

  const plotWidth = Math.max(50, size.width - GUTTER), bottom = Math.max(60, size.height - FOOT);
  const start = viewStart(bars, count, pad, viewEnd);
  const visible = bars.slice(start, viewEnd === null ? undefined : start + count);
  const slot = plotWidth / count;
  const center = (index: number) => (index - start + 0.5) * slot;
  const step = STEP_MS[timeframe];

  /** Left edge of the slot holding an instant, extrapolated past the last candle. */
  const edge = (instant: number) => {
    const last = bars[bars.length - 1];
    const index = instant >= utcMs(last.time) + step
      ? bars.length + (instant - utcMs(last.time) - step) / step
      : Math.max(0, bars.findLastIndex(bar => utcMs(bar.time) <= instant));
    return Math.min(plotWidth, Math.max(0, (index - start) * slot));
  };

  const highs = visible.map(bar => bar.high), lows = visible.map(bar => bar.low);
  let high = visible.length ? Math.max(...highs) : 1, low = visible.length ? Math.min(...lows) : 0;
  const reach = (high - low) * 3; // a half-typed price must not flatten the candles
  const extra = [trade?.entry, trade?.stop, trade?.target, ...(session && timeframe !== 'daily' ? [session.high, session.low] : [])];
  for (const price of extra) {
    if (price && price < high + reach && price > low - reach) { high = Math.max(high, price); low = Math.min(low, price); }
  }
  const margin = (high - low || 0.001) * 0.07;
  high += margin; low -= margin;
  const y = (price: number) => HEAD + (high - price) / (high - low) * (bottom - HEAD);
  const priceAt = (pixel: number) => high - (pixel - HEAD) / (bottom - HEAD) * (high - low);
  const inside = (price: number) => price > low && price < high;

  const grid: number[] = [];
  const spacing = gridStep(high - low);
  for (let price = Math.ceil(low / spacing) * spacing; price < high; price += spacing) grid.push(price);

  const ticks: { x: number; label: string }[] = [];
  visible.forEach((bar, offset) => {
    const clock = formatClock(bar.time, zone);
    const previous = offset ? formatClock(visible[offset - 1].time, zone) : '';
    const eligible = timeframe === 'm15' ? clock.endsWith(':00') : timeframe === 'h4' ? clock.slice(0, 10) !== previous.slice(0, 10) : true;
    const x = center(start + offset);
    if (eligible && x > 24 && x < plotWidth - 24 && x - (ticks.at(-1)?.x ?? -99) > 58) ticks.push({ x, label: timeframe === 'm15' ? clock.slice(11) : clock.slice(5, 10) });
  });

  const hoverIndex = hover && hover.x < plotWidth ? Math.floor(hover.x / slot) : -1;
  const hoverBar = visible[hoverIndex];
  const tolerance = SNAP_PX * (high - low) / (bottom - HEAD);
  const hoverPrice = hover ? snapPrice(priceAt(hover.y), picking === 'price' ? hoverBar : undefined, tolerance) : null;

  function point(event: PointerEvent<SVGSVGElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    return { x: event.clientX - box.left, y: event.clientY - box.top };
  }

  function move(event: PointerEvent<SVGSVGElement>) {
    const at = point(event);
    setHover(at);
    if (!drag.current) return;
    const candles = Math.trunc((at.x - drag.current.x) / slot);
    if (Math.abs(at.x - drag.current.x) > 4) drag.current.moved = true;
    if (candles) { onPan(candles); drag.current.x += candles * slot; }
  }

  function release(event: PointerEvent<SVGSVGElement>) {
    const click = drag.current && !drag.current.moved;
    drag.current = null;
    if (!click || !picking || !visible.length) return;
    const at = point(event);
    const bar = visible[Math.min(visible.length - 1, Math.max(0, Math.floor(at.x / slot)))];
    onPick(bar, snapPrice(priceAt(at.y), bar, tolerance));
  }

  const level = (key: string, price: number, label: string, tone: string, from = 0) => inside(price) && <g key={key} className={`level ${tone}`}>
    <line x1={from} x2={plotWidth} y1={y(price)} y2={y(price)} />
    <text x={plotWidth - 6} y={y(price) - 5} textAnchor="end">{label}</text>
    <rect x={plotWidth + 2} y={y(price) - 9} width={GUTTER - 4} height={18} rx={3} />
    <text className="tag" x={plotWidth + 8} y={y(price) + 4}>{price.toFixed(5)}</text>
  </g>;

  const zoneBox = (from: number, a: number | undefined, b: number | undefined, tone: string) => a && b
    ? <rect className={`zone ${tone}`} x={from} width={Math.max(0, plotWidth - from)} y={y(Math.max(a, b))} height={Math.abs(y(a) - y(b))} /> : null;

  const showSession = session && timeframe !== 'daily' && bars.length > 0;
  const tradeFrom = trade && bars.length ? edge(trade.from) : 0;
  const last = bars.at(-1);

  return <div className="chart-surface" ref={wrap} data-picking={picking ?? undefined}>
    <svg id={`${timeframe}-chart`} role="img" aria-label={c.availableCandles(timeframe.toUpperCase())}
      onPointerDown={event => { drag.current = { x: point(event).x, moved: false }; event.currentTarget.setPointerCapture(event.pointerId); }}
      onPointerMove={move} onPointerUp={release} onPointerCancel={() => { drag.current = null; }} onPointerLeave={() => setHover(null)}>
      <defs><clipPath id="plot"><rect x="0" y="0" width={plotWidth} height={bottom} /></clipPath></defs>
      {grid.map(price => <g key={price} className="grid"><line x1="0" x2={plotWidth} y1={y(price)} y2={y(price)} /><text x={plotWidth + 8} y={y(price) + 4}>{price.toFixed(5)}</text></g>)}
      {ticks.map(tick => <g key={tick.x} className="grid"><line x1={tick.x} x2={tick.x} y1="0" y2={bottom} /><text x={tick.x} y={bottom + 16} textAnchor="middle">{tick.label}</text></g>)}

      <g clipPath="url(#plot)">
        {showSession && <>
          <rect className="session-window" x={edge(session.open)} width={Math.max(0, edge(session.close) - edge(session.open))} y="0" height={bottom} />
          <rect className="reference-box" x={edge(session.referenceOpen)} width={Math.max(0, edge(session.open) - edge(session.referenceOpen))} y={y(session.high)} height={y(session.low) - y(session.high)} />
          {edge(session.open) > 0 && <text className="reference-label" x={edge(session.referenceOpen) + 3} y={y(session.high) - 5}>{timeframe === 'm15' ? c.reference : ''}</text>}
          {edge(session.close) > edge(session.open) && timeframe === 'm15' && <text className="window-label" x={edge(session.open) + 4} y={bottom - 6}>{c.window}</text>}
        </>}
        {trade && zoneBox(tradeFrom, trade.entry, trade.target, 'win')}
        {trade && zoneBox(tradeFrom, trade.entry, trade.stop, 'loss')}
        {visible.map((bar, offset) => {
          const x = center(start + offset), body = Math.max(1, slot * 0.7);
          const label = timeframe === 'm15' && new Date(utcMs(bar.time)).getUTCMinutes() === 0 ? feederLabel(bar.time) : null;
          return <g key={bar.time} data-time={bar.time} data-integrity={bar.integrity} className={`candle ${bar.close >= bar.open ? 'up' : 'down'}`}>
            <line x1={x} x2={x} y1={y(bar.high)} y2={y(bar.low)} />
            <rect className="body" x={x - body / 2} width={body} y={Math.min(y(bar.open), y(bar.close))} height={Math.max(1, Math.abs(y(bar.open) - y(bar.close)))} />
            {(bar.integrity === 'gap' || bar.integrity === 'forming') && <rect className="flag" x={x - slot * 0.46} width={slot * 0.92} y={y(bar.high) - 4} height={y(bar.low) - y(bar.high) + 8} />}
            {label && <text className="feeder-label" x={x} y={12} textAnchor="middle">{label}</text>}
            <rect x={x - slot / 2} y="0" width={slot} height={bottom} fill="transparent" />
          </g>;
        })}
      </g>

      {last && level('last', last.close, '', 'last', plotWidth)}
      {showSession && level('reference-high', session.high, c.referenceHigh, 'reference', edge(session.open))}
      {showSession && level('reference-low', session.low, c.referenceLow, 'reference', edge(session.open))}
      {marks.map((mark, index) => level(`mark-${index}`, mark.price, mark.label, 'mark', mark.time && bars.length ? edge(utcMs(mark.time)) : 0))}
      {trade?.entry && level('entry', trade.entry, c.entry, 'entry', tradeFrom)}
      {trade?.stop && level('stop', trade.stop, c.stop, 'stop', tradeFrom)}
      {trade?.target && level('target', trade.target, c.target, 'target', tradeFrom)}

      {hover && hoverPrice !== null && hover.x < plotWidth && hover.y < bottom && <g className="crosshair">
        <line x1="0" x2={plotWidth} y1={y(hoverPrice)} y2={y(hoverPrice)} />
        <line x1={(hoverIndex + 0.5) * slot} x2={(hoverIndex + 0.5) * slot} y1="0" y2={bottom} />
        <rect x={plotWidth + 2} y={y(hoverPrice) - 9} width={GUTTER - 4} height={18} rx={3} /><text x={plotWidth + 8} y={y(hoverPrice) + 4}>{hoverPrice.toFixed(5)}</text>
      </g>}
    </svg>
    {hover && hoverBar && <div className="tooltip" style={{ left: hover.x < plotWidth / 2 ? hover.x + 16 : undefined, right: hover.x < plotWidth / 2 ? undefined : size.width - hover.x + 16, top: Math.max(4, Math.min(hover.y + 14, bottom - 52)) }}>
      <b>{formatClock(hoverBar.time, 'ny')} NY · {formatClock(hoverBar.time, 'utc').slice(11)} UTC{hoverBar.integrity === 'forming' ? c.formingSuffix : hoverBar.integrity === 'gap' ? c.gapSuffix : ''}</b>
      <span>O {hoverBar.open.toFixed(5)} H {hoverBar.high.toFixed(5)} L {hoverBar.low.toFixed(5)} C {hoverBar.close.toFixed(5)}</span>
    </div>}
    {bars.length === 0 && <div id={`${timeframe}-empty`} className="empty-chart">{c.empty}</div>}
  </div>;
}
