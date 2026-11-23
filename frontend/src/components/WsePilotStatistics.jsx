import React, { useEffect, useRef, useState } from 'react';
import { loadWseStatistics } from '../api/wseStatisticsClient.js';
import { districts, languages, locales, translations } from '../research/translations.js';

const labels = {
  hy: ['Բեռնել փորձնական ամփոփումը', 'Իրական պահանջվող վարձավճարների սահմանափակ ընտրանք · 23 նոյեմբերի 2026։ Սա WSE.AM-ի հրապարակած ինդեքսը չէ։',
    'Բեռնվում է ամփոփումը…', 'Մինչև հաստատված իրավասության ստուգումը ամփոփումը հասանելի չէ։', 'Չհաջողվեց բեռնել ամփոփումը։ Փորձիր նորից։',
    'Միայն դրամով գներ։ Մեդիանն ու ինդեքսը ցուցադրվում են առնվազն երեք, ստանդարտ շեղումը՝ առնվազն երկու դիտարկման դեպքում։'],
  en: ['Load pilot statistics', 'Bounded sample of real asking rents · November 23, 2026. Separate from WSE.AM’s published rental index.',
    'Loading pilot statistics…', 'Pilot statistics are unavailable until eligibility is verified.', 'Could not load the summary. Try again.',
    'AMD quotes only. Medians and the index require at least three observations. Sample standard deviation requires at least two.'],
  ru: ['Загрузить статистику пилота', 'Ограниченная выборка реальных цен предложения · 23 ноября 2026 г. Публикуемый индекс WSE.AM представлен отдельно.',
    'Загружается статистика пилота…', 'Статистика пилота недоступна до подтверждения допуска.', 'Не удалось загрузить сводку. Попробуйте снова.',
    'Только цены в AMD. Для медианы и индекса нужны минимум три наблюдения, для выборочного стандартного отклонения — два.'],
};

export default function WsePilotStatistics({ language }) {
  const [state, setState] = useState({ status: 'idle' });
  const active = useRef(null);
  useEffect(() => () => active.current?.abort(), []);
  const [load, description, loading, unavailable, error, method] = labels[language];
  const t = translations[language];
  const format = new Intl.NumberFormat(locales[language], { maximumFractionDigits: 2 });
  const value = number => number === null ? '—' : format.format(number);

  async function refresh() {
    active.current?.abort();
    const request = new AbortController();
    active.current = request;
    setState({ status: 'loading' });
    try {
      const report = await loadWseStatistics(request.signal);
      if (!request.signal.aborted) setState(report);
    } catch {
      if (!request.signal.aborted) setState({ status: 'error' });
    }
  }

  return <>
    <p>{description}</p>
    <button type="button" className="wse-stat-action" onClick={refresh} disabled={state.status === 'loading'}>{load}</button>
    {state.status === 'loading' && <p role="status">{loading}</p>}
    {state.status === 'unavailable' && <p role="status">{unavailable}</p>}
    {state.status === 'error' && <p role="alert">{error}</p>}
    {state.status === 'available' && <>
      <p role="status">WSE.AM · {t.statsIncluded} {format.format(state.total)}</p>
      <div className="wse-stat-scroll" tabIndex={0} role="region" aria-label={load}>
        <table>
          <thead><tr>{[t.district, t.statsCount, t.statsMedianRent, t.statsMedianSqm, t.statsStdRent, t.statsStdSqm, t.statsIndex]
            .map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
          <tbody>{state.rows.filter(row => row.count > 0).map(row => <tr key={row.district}>
            <th scope="row">{districts.find(([id]) => id === row.district)[languages.indexOf(language)]}</th>
            {[row.count, row.monthly.median, row.perSqm.median, row.monthly.sample_stddev, row.perSqm.sample_stddev, row.index]
              .map((number, index) => <td key={index}>{value(number)}</td>)}
          </tr>)}</tbody>
        </table>
      </div>
      <details><summary>{t.statsComparison}</summary><p>{method}</p></details>
    </>}
  </>;
}
