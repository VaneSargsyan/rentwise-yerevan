import ResearchHelp from './ResearchHelp.jsx';
import React,{useEffect,useRef,useState} from 'react';
import {createRiskController} from '../research/riskController.js';
import {signalCatalog,riskOutcomes} from '../research/riskVocabulary.js';
import {translations,districts,languages,locales} from '../research/translations.js';

const outcomeKeys={no_detected_indicators:'riNone',review_recommended:'riReview',insufficient_evidence:'riInsufficient',invalid_input:'riInvalid'};
const categoryKeys={data_quality:'riDataQuality',statistical_price_anomaly:'riPriceCategory',evidence_gap:'riEvidenceGap'};
const effectKeys={invalid:'riInvalidEffect',review:'riReviewEffect',missing:'riMissingEffect'};
const errorKeys={network:'riNetwork',serviceUnavailable:'riService',invalidResponse:'riInvalidResponse',unavailable:'riUnavailable'};
const fieldKeys={area_sqm:'area_sqm',monthly_rent_amd:'riMonthlyRent',original_currency:'riCurrency',original_price:'riOriginalPrice',fx_rate:'riRate',fx_unit:'riRateUnit',fx_date:'riRateDate',fx_source:'riRateSource',floor:'floor',total_floors:'total_floors',observed_at:'riObserved'};
const evidenceKeys={field:'riField',fields:'riFields',numeric_value:'riValue',minimum:'riMinimum',maximum:'riMaximum',score:'riScore',reference_sample_size:'riPeers',comparison_scope:'riScope',reason_codes:'riEvidence',floor:'floor',total_floors:'total_floors',age_days:'riAge',maximum_days:'riMaximumDays',observation_occurrences:'riOccurrences',listing_occurrences:'riListingOccurrences',supported:'riSupported',original_price:'riOriginalPrice',currency:'riCurrency',tolerance_amd:'riTolerance'};
const reasonKeys={within_robust_threshold:'riWithin',above_robust_threshold:'riAbove',below_robust_threshold:'riBelow',insufficient_district_peers:'riInsufficientPeers',zero_mad_unclassifiable:'riZeroMad'};
function unitFor(signal,key,t){
 if(['minimum','maximum','numeric_value'].includes(key)){
  if(signal.code.includes('rent_per_sqm'))return t.statsSqmUnit;
  if(signal.evidence.field==='area_sqm'||signal.code.endsWith('area_sqm'))return 'm²';
  if(signal.code.includes('monthly_rent_amd'))return t.currency;
 }
 return '';
}
export function SignalEvidence({signal,language='hy'}){
 const t=translations[language],format=v=>new Intl.NumberFormat(locales[language],{maximumFractionDigits:6}).format(v);
 const entries=Object.entries(signal.evidence);
 function value(key,v){
  if(key==='field')return t[fieldKeys[v]];
  if(key==='fields')return v.map(field=>t[fieldKeys[field]]).join(', ');
  if(key==='reason_codes')return v.map(code=>t[reasonKeys[code]||signalCatalog[code]?.title]||t.riEvidenceUnavailable).join(' ');
  if(key==='comparison_scope')return t.riScope;
  if(typeof v==='number')return `${format(v)}${unitFor(signal,key,t)?` ${unitFor(signal,key,t)}`:''}`;
  if(Array.isArray(v))return v.join(', '); // Only validated currency codes reach here.
  return v==='AMD'?t.currency:v;
 }
 return entries.length ? <dl className="sr-details sr-risk-evidence">{entries.map(([key,v])=><div key={key}><dt>{t[evidenceKeys[key]]}</dt><dd>{value(key,v)}</dd></div>)}</dl> : <p className="sr-muted">{t.riEvidenceUnavailable}</p>;
}
export function RiskContent({report,language='hy',selectedExample=null,onSelect=()=>{}}){
 const t=translations[language],format=v=>v===null?t.riEvidenceUnavailable:new Intl.NumberFormat(locales[language],{maximumFractionDigits:6}).format(v);
 const current=report.examples.find(row=>row.example===selectedExample)||report.examples.find(row=>row.outcome==='review_recommended')||report.examples[0];
 return <>
  <dl className="sr-risk-summary">{riskOutcomes.map(outcome=><div key={outcome}><dt>{t[outcomeKeys[outcome]]}</dt><dd>{format(report.counts[outcome])}</dd></div>)}</dl>
  {!current ? <p className="sr-callout" role="status">{t.riEmpty}</p> : <>
   <div className="sr-field sr-risk-select"><label htmlFor="sr-risk-example">{t.riSelect}</label><select id="sr-risk-example" value={current.example} onChange={event=>onSelect(Number(event.target.value))}>
    {report.examples.map(row=><option key={row.example} value={row.example}>{t.riExample} {format(row.example)} · {t[outcomeKeys[row.outcome]]}</option>)}
   </select></div>
   <p className="sr-visually-hidden" role="status" aria-live="polite" aria-atomic="true">{t.selectionAnnouncement}: {t.riExample} {format(current.example)} · {t[outcomeKeys[current.outcome]]}</p>
   <div className={`sr-risk-heading sr-risk-outcome-${current.outcome}`}><h3>{t.riExample} {format(current.example)}</h3><p>{t[outcomeKeys[current.outcome]]}</p></div>
   <dl className="sr-details"><div><dt>{t.district}</dt><dd>{districts.find(([id])=>id===current.district)?.[languages.indexOf(language)]||t.riEvidenceUnavailable}</dd></div>
    <div><dt>{t.riOriginalAmount}</dt><dd>{current.originalAmount?`${format(current.originalAmount.amount)} ${current.originalAmount.currency==='AMD'?t.currency:current.originalAmount.currency}`:t.riNoAmount}</dd></div>
   </dl>
   <div className="sr-risk-signals">{current.signals.length===0?<p className="sr-callout">{t.riNoSignals}</p>:current.signals.map(signal=>{
    const vocabulary=signalCatalog[signal.code];
    return <article key={signal.code} className={`sr-risk-signal sr-risk-effect-${signal.effect}`}>
     <div className="sr-risk-category">{t[categoryKeys[signal.category]]} · {t[effectKeys[signal.effect]]}</div>
     <h4>{t[vocabulary.title]}</h4><p>{t[vocabulary.explanation]}</p><details className="sr-audit"><summary>{t.riEvidence}</summary><SignalEvidence signal={signal} language={language}/></details>
    </article>;
   })}</div>
   {current.comparison&&<details className="sr-audit sr-risk-comparison"><summary>{t.riScope}</summary><p className="sr-hint">{t.riScope}</p>
    <dl className="sr-stat-metrics">{[
     ['riPriceSqm',current.comparison.monthly_rent_per_sqm_amd,t.statsSqmUnit],['riPeers',current.comparison.reference_sample_size,''],
     ['riPeerMedian',current.comparison.reference_median_amd_per_sqm,t.statsSqmUnit],['riMad',current.comparison.reference_mad_amd_per_sqm,t.statsSqmUnit],
     ['riScale',current.comparison.robust_scale_amd_per_sqm,t.statsSqmUnit],['riScore',current.comparison.score,''],
     ['riLower',current.comparison.lower_threshold_amd_per_sqm,t.statsSqmUnit],['riUpper',current.comparison.upper_threshold_amd_per_sqm,t.statsSqmUnit],
    ].map(([label,v,unit])=><div key={label}><dt>{t[label]}</dt><dd>{format(v)}{v!==null&&unit&&<span> {unit}</span>}</dd></div>)}</dl>
    {current.comparison.reason_codes.map(code=><p className="sr-hint" key={code}>{t[reasonKeys[code]||signalCatalog[code]?.title]||t.riEvidenceUnavailable}</p>)}
   </details>}
  </>}
  <details className="sr-audit sr-risk-method"><summary>{t.riMethod}</summary><p>{t.riMethodText}</p><dl className="sr-details">
   <div><dt>{t.riMinimumPeers}</dt><dd>{format(report.rules.minimum_peers)}</dd></div><div><dt>{t.riThreshold}</dt><dd>{format(report.rules.score_threshold)}</dd></div>
  </dl></details>
 </>;
}
export default function SyntheticRiskIndicators({client,language='hy'}){
 const [state,setState]=useState({status:'idle',report:null,error:null});
 const [selected,setSelected]=useState(null);const controller=useRef(null);const t=translations[language];
 useEffect(()=>{const next=createRiskController(client,setState);controller.current=next;if(client.configured)next.load();else next.cancel();return()=>next.dispose();},[client]);
 return <section className="sr-card sr-risk" aria-labelledby="sr-risk-title" aria-busy={state.status==='loading'}>
  <h2 id="sr-risk-title" tabIndex={-1}>{t.riTitle}</h2><p className="sr-muted">{t.riIntro}</p><p className="sr-callout sr-section-warning">{t.riWarning}</p>
  <ResearchHelp language={language} topic="riskHelp"><p>{t.riDisclaimer}</p></ResearchHelp>
  {!client.configured&&<p className="sr-muted">{t.riUnavailable}</p>}
  <div>{state.status==='loading'&&<p className="sr-loading" role="status">{t.riLoading}</p>}{state.error&&<p className="sr-error" role="alert">{t[errorKeys[state.error]||'riError']}</p>}
   {client.configured&&state.report&&<RiskContent report={state.report} language={language} selectedExample={selected} onSelect={setSelected}/>}</div>
  {client.configured&&state.status!=='loading'&&<button className="sr-stat-retry" type="button" onClick={()=>controller.current?.load()}>{t.riRetry}</button>}
 </section>;
}
