import React, { useId, useRef, useState } from 'react';
import { amenityCategories } from '../api/amenityClient.js';

import { amenityDistance, amenityLabels, amenityName, getTabTarget } from '../map/amenityPresentation.js';

export default function AmenityTabs({ language, results, pending, hiddenCategories, selected, onSelect, onToggle, onRetry }) {
  const [active, setActive] = useState(amenityCategories[0]);
  const id = useId();
  const tabs = useRef({});
  const labels = amenityLabels[language] || amenityLabels.hy;

  function handleKey(event, category) {
    const target = getTabTarget(category, event.key);
    if (!target) return;
    event.preventDefault();
    setActive(target);
    tabs.current[target]?.focus();
  }

  return (
    <div className="amenities-tabs-section">
      <h3 id={`${id}-heading`}>{labels.title}</h3>
      <div className="amenities-tabs" role="tablist" aria-labelledby={`${id}-heading`}>
        {amenityCategories.map(category => (
          <button key={category} type="button" role="tab" id={`${id}-tab-${category}`}
            ref={element => { tabs.current[category] = element; }}
            aria-controls={`${id}-panel-${category}`} aria-selected={active === category}
            tabIndex={active === category ? 0 : -1}
            className={`amenity-tab ${active === category ? 'active' : ''}`}
            onClick={() => setActive(category)} onKeyDown={event => handleKey(event, category)}>
            {labels[category]}
          </button>
        ))}
      </div>
      {amenityCategories.map(category => {
        const result = results?.[category];
        const status = pending ? 'loading' : result?.status ?? 'error';
        const message = result?.reason === 'provider_timeout' ? labels.timeout : labels[status];
        return (
          <div key={category} role="tabpanel" id={`${id}-panel-${category}`}
            aria-labelledby={`${id}-tab-${category}`} hidden={active !== category} tabIndex={0}>
            <div role="status" aria-atomic="true">
              {status !== 'success' && <p>{message}</p>}
              {(status === 'empty' || status === 'success') && <p>{labels.source} · {result.source}</p>}
            </div>
            {status === 'error' && <button type="button" className="amenity-action" onClick={onRetry}>{labels.retry}</button>}
            {status === 'success' && (
              <>
                <p className="location-analysis-note">{labels.scope}</p>
                <label className="amenity-visibility-item">
                  <input type="checkbox" checked={!hiddenCategories.includes(category)} onChange={() => onToggle(category)} />
                  {labels.show}
                </label>
                <ul className="amenity-results">
                  {result.items.map(item => (
                    <li key={item.id}>
                      <button type="button" className="nearby-school-item nearby-school-button"
                        aria-pressed={selected?.category === category && selected?.item.id === item.id}
                        disabled={hiddenCategories.includes(category)} onClick={() => onSelect(category, item)}>
                        <span className="nearby-school-name">{amenityName(item, language)}</span>
                        <strong>{amenityDistance(item, language)}</strong>
                      </button>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </div>
        );
      })}
    </div>
  );
}
