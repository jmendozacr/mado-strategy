import { useEffect, useRef } from 'react';
import type { Dict, Lang } from './i18n.ts';
import type { CaseSummary } from './model.ts';

export type Filters = { status: string; pair: string; model: string };

type Props = {
  t: Dict;
  lang: Lang;
  cases: CaseSummary[];
  visible: CaseSummary[];
  selectedId: string;
  busy: boolean;
  filters: Filters;
  onFilter: (filters: Filters) => void;
  onSelect: (id: string) => void;
};

export function formatDay(date: string, lang: Lang): string {
  return new Date(`${date}T12:00:00Z`).toLocaleDateString(lang, { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' });
}

export function CaseList({ t, lang, cases, visible, selectedId, busy, filters, onFilter, onSelect }: Props) {
  const selected = useRef<HTMLButtonElement | null>(null);
  useEffect(() => { selected.current?.scrollIntoView({ block: 'nearest' }); }, [selectedId]);

  const count = (status: CaseSummary['status']) => cases.filter(item => item.status === status).length;
  const statusLabel = { not_started: t.session.statusNotStarted, in_progress: t.session.statusInProgress, finished: t.session.statusFinished };
  const unique = (values: string[]) => [...new Set(values)].map(value => [value, value.toUpperCase()] as const);
  const selects = [
    ['status', t.app.filterStatus, Object.entries(statusLabel)],
    ['pair', t.app.filterPair, unique(cases.map(item => item.pair))],
    ['model', t.app.filterModel, unique(cases.map(item => item.model))],
  ] as const;

  return <>
    <div className="filters">
      {selects.map(([key, label, options]) => <label key={key}>{label}
        <select id={`filter-${key}`} value={filters[key]} onChange={event => onFilter({ ...filters, [key]: event.target.value })}>
          <option value="">{t.app.all}</option>
          {options.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
        </select>
      </label>)}
      <div className="progress" aria-hidden="true">
        <i style={{ flex: count('finished') }} data-status="finished" /><i style={{ flex: count('in_progress') }} data-status="in_progress" /><i style={{ flex: count('not_started') }} />
      </div>
      <div className="count">{t.app.progress(count('finished'), count('in_progress'), cases.length)}</div>
    </div>
    <ul id="case-list">
      {visible.map(item => <li key={item.id}>
        <button type="button" data-case={item.id} data-status={item.status} aria-current={item.id === selectedId} disabled={busy}
          ref={item.id === selectedId ? selected : undefined} onClick={() => onSelect(item.id)}>
          <span className="dot" title={statusLabel[item.status]} />
          <span>{formatDay(item.date_ny, lang)}</span>
          <span className="case-tag">{item.pair} · {item.model.toUpperCase()}</span>
        </button>
      </li>)}
      {cases.length > 0 && visible.length === 0 && <li className="empty">{t.app.noMatches}</li>}
    </ul>
  </>;
}
