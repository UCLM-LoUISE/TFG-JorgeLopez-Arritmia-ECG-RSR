import { OPERATIONAL_VIEWS, operationalViewForKey } from '../lib/operationalViews.js';

function LayoutMark({ view }) {
  return <svg width="22" height="18" viewBox="0 0 22 18" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true" focusable="false">
    <rect x="1" y="1" width="20" height="16" rx="2" />
    {view === 'monitor' ? <path d="M15 1v16" /> : view === 'focus' ? <path d="M6 1v16M6 12h15" /> : <path d="M6 1v16M16 1v16M6 12h10M3 5h1M3 9h1" />}
  </svg>;
}

export function OperationalViewNav({ view, onViewChange }) {
  return <div className="app-header-source operational-view-nav" role="group" aria-label="Vista de trabajo">
      {OPERATIONAL_VIEWS.map(item => <button key={item.id} type="button" data-view-id={item.id}
        aria-pressed={item.id === view} className={item.id === view ? 'active' : undefined} title={item.description}
        onClick={() => onViewChange(item.id)} onKeyDown={event => {
          const next = operationalViewForKey(item.id, event.key);
          if (!next || event.altKey || event.ctrlKey || event.metaKey) return;
          event.preventDefault();
          event.currentTarget.parentElement.querySelector(`[data-view-id="${next}"]`)?.focus();
          onViewChange(next);
        }}><LayoutMark view={item.id} /><span>{item.label}</span></button>)}
  </div>;
}
