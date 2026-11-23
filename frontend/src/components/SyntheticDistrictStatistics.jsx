import ResearchHelp from './ResearchHelp.jsx';
import React,{useEffect,useRef,useState} from 'react';
import {createStatisticsController} from '../research/statisticsController.js';
import {districts,languages,locales,translations} from '../research/translations.js';

const chartMetrics = {
  statsIndex: row => row.index,
  statsMedianRent: row => row.monthlyRent.median,
  statsStdRent: row => row.monthlyRent.sample_stddev,
};

const reasons={no_records:'statsNoRecords',insufficient_records_for_index:'statsInsufficientDistrict',insufficient_city_records_for_index:'statsInsufficientCity'};
const errors={network:'statsNetwork',serviceUnavailable:'statsService',invalidResponse:'statsInvalid',unavailable:'statsUnavailable'};

export function StatisticsContent({report,language='hy',selectedDistrict='Արաբկիր',onSelect=()=>{},metric='statsIndex',onMetric=()=>{}}) {
  const t=translations[language];const locale=locales[language];
  const format=value=>value===null ? t.statsMissingMetric : new Intl.NumberFormat(locale,{maximumFractionDigits:2}).format(value);
  const name=id=>districts.find(([value])=>value===id)?.[languages.indexOf(language)] || t.statsMissingMetric;
  const current=report.districts.find(row=>row.id===selectedDistrict) || report.districts[0];
  const indexChart = metric === 'statsIndex';
  const unit = indexChart ? '' : ` ${t.currency}`;
  const chartRows = report.districts.map(row => ({ id: row.id, value: chartMetrics[metric](row) }))
    .sort((a,b) => (b.value ?? -1) - (a.value ?? -1));
  const maximum = Math.max(1, indexChart ? report.cityBase : 0, ...chartRows.map(row => row.value ?? 0));
  return <>
    {report.outcome==='empty' && <p className="sr-callout" role="status">{t.statsEmpty}</p>}
    <div className="sr-stat-population"><span>{t.statsIncluded}: <strong>{format(report.includedCount)}</strong></span><span>{t.statsExcluded}: <strong>{format(report.excludedCount)}</strong></span></div>
    <div className="sr-stat-layout">
    {chartRows.length>0 && <figure className="sr-stat-chart" aria-labelledby="sr-stat-chart-title">
      <figcaption id="sr-stat-chart-title">{t.statsComparison}</figcaption>
      <div className="sr-metric-options" role="group" aria-labelledby="sr-stat-chart-title">
        {Object.keys(chartMetrics).map(key => <button key={key} type="button" aria-pressed={key === metric} onClick={() => onMetric(key)}>{t[key]}</button>)}
      </div>
      {indexChart && <p className="sr-stat-legend">{t.statsBaseline}</p>}
      <ul>{chartRows.map(({id,value})=><li key={id}><button type="button" className="sr-stat-row" aria-pressed={current?.id===id} onClick={()=>onSelect(id)}>
        <span className="sr-stat-row-label"><span>{name(id)}</span><strong>{format(value)}{value !== null && unit}</strong></span>
        {value !== null && <span className="sr-stat-track" aria-hidden="true">
          <span className="sr-stat-fill" style={{width:`${value/maximum*100}%`}} />
          {indexChart && <span className="sr-stat-baseline" style={{left:`${report.cityBase/maximum*100}%`}} />}
        </span>}
      </button></li>)}</ul>
    </figure>}
    {current && <section className="sr-stat-detail" aria-label={name(current.id)}>
      <div className="sr-field sr-stat-select"><label htmlFor="sr-stat-district">{t.statsSelect}</label><select id="sr-stat-district" value={current.id} onChange={event=>onSelect(event.target.value)}>
        {report.districts.map(row=><option key={row.id} value={row.id}>{name(row.id)}</option>)}
      </select></div>
      <h3 className="sr-stat-current">{name(current.id)}</h3>
      <p className="sr-visually-hidden" role="status" aria-live="polite" aria-atomic="true">{t.selectionAnnouncement}: {name(current.id)} · {t.statsCount}: {format(current.count)}</p>
      <dl className="sr-stat-metrics">{[
        ['statsCount',current.count,''],['statsMeanRent',current.monthlyRent.mean,t.currency],['statsMedianRent',current.monthlyRent.median,t.currency],
        ['statsStdRent',current.monthlyRent.sample_stddev,t.currency],['statsMeanSqm',current.rentPerSqm.mean,t.statsSqmUnit],
        ['statsMedianSqm',current.rentPerSqm.median,t.statsSqmUnit],['statsStdSqm',current.rentPerSqm.sample_stddev,t.statsSqmUnit],['statsIndex',current.index,''],
      ].map(([label,value,unit])=><div key={label}><dt>{t[label]}</dt><dd>{format(value)}{value!==null && unit && <span> {unit}</span>}</dd></div>)}</dl>
      <div className="sr-stat-reasons" aria-live="polite">{current.reasons.map(reason=><p key={reason}>{t[reasons[reason]]}</p>)}
        {current.count>0 && current.index===null && current.reasons.length===0 && <p>{t.statsMissingMetric}</p>}
      </div>
    </section>}
    </div>
    <ResearchHelp language={language} topic="statisticsHelp">
      <p>{t.statsChartDescription}</p><p>{t.statsIndexExplanation}</p><p>{t.statsDdof}</p>
      <p>{t.statsCityMedian}: <strong>{format(report.city.rentPerSqm.median)}{report.city.rentPerSqm.median!==null && ` ${t.statsSqmUnit}`}</strong></p>
      <p>{t.statsSnapshot}: <time dateTime={report.evaluatedAt}>{new Intl.DateTimeFormat(locale,{dateStyle:'medium',timeStyle:'short',timeZone:'UTC'}).format(new Date(report.evaluatedAt))} UTC</time></p>
    </ResearchHelp>
  </>;
}

export default function SyntheticDistrictStatistics({client,language='hy'}) {
  const [state,setState]=useState({status:'idle',report:null,error:null});
  const [metric,setMetric]=useState('statsIndex');
  const [selected,setSelected]=useState('Արաբկիր');
  const controller=useRef(null);
  const t=translations[language];
  useEffect(()=>{
    const next=createStatisticsController(client,setState);
    // Retain the controller only for explicit retry; no dependency on ML form state.
    controller.current=next;
    if(client.configured)next.load();else next.cancel();
    return ()=>next.dispose();
  },[client]);
  return <section className="sr-card sr-statistics" aria-labelledby="sr-stat-title" aria-busy={state.status==='loading'}>
    <h2 id="sr-stat-title" tabIndex={-1}>{t.statsTitle}</h2><p className="sr-muted">{t.statsSubtitle}</p>
    <p className="sr-warning sr-stat-warning sr-section-warning">{t.statsWarning}</p>
    {!client.configured && <p className="sr-error">{t.statsUnavailable}</p>}
    <div>
      {state.status==='loading' && <p className="sr-loading" role="status">{t.statsLoading}</p>}
      {state.error && <p className="sr-error" role="alert">{t[errors[state.error] || 'statsError']}</p>}
      {client.configured && state.report && <StatisticsContent report={state.report} language={language} selectedDistrict={selected} onSelect={setSelected} metric={metric} onMetric={setMetric} />}
    </div>
    {client.configured && state.status!=='loading' && <button className="sr-stat-retry" type="button" onClick={()=>controller.current?.load()}>{t.statsRetry}</button>}
  </section>;
}
