import ResearchHelp from './ResearchHelp.jsx';
import React,{useEffect,useRef,useState} from 'react';
import {createEstimateController} from '../research/estimateController.js';
import {translations,locales} from '../research/translations.js';
import {useValidationFocus} from '../research/formAccessibility.js';

export function IntervalResult({result,language='hy'}){
 const t=translations[language],number=v=>new Intl.NumberFormat(locales[language],{maximumFractionDigits:2}).format(v);
 const coverage = new Intl.NumberFormat(locales[language], {style:'percent'}).format(result.nominal_coverage);
 return <div className="sr-interval-result">
  <p className="sr-interval-range">
   <span><span className="sr-visually-hidden">{t.iuLower}: </span>{number(result.interval_lower_amd)}</span>
   <span aria-hidden="true"> – </span>
   <span><span className="sr-visually-hidden">{t.iuUpper}: </span>{number(result.interval_upper_amd)}</span> <small>{t.currency}</small>
  </p>
  <p className="sr-muted">{t.iuNominal} · {coverage}</p>
  <dl className="sr-details"><div><dt>{t.iuPoint}</dt><dd>{number(result.estimated_monthly_rent_amd)} {t.currency}</dd></div></dl>
  <details className="sr-provenance"><summary>{t.provenance}</summary>
   <p>{t.iuCalibration}: {number(result.calibration_count)}</p>
   <p>{t.iuMissing}: {result.missing_features.length?result.missing_features.map(k=>t[k]).join(', '):t.noneMissing}</p>
   <p>{result.model_version} · {t[result.selected_model]}</p><p>{result.training_provenance.dataset_sha256}</p><p>{result.report_sha256}</p>
  </details>
 </div>;
}
export default function SyntheticIntervalEstimate({client,form,language='hy',compact=false}){
 const t=translations[language],controller=useRef(null);const [state,setState]=useState({status:'idle',result:null,error:null});
 useValidationFocus(state.error,'sr-');
 useEffect(()=>{const next=createEstimateController({estimate:(input,options)=>client.estimateInterval(input,options)},setState);controller.current=next;next.cancel();return()=>next.dispose();},[client]);
 return <div className="sr-interval" aria-busy={state.status==='loading'}><h3>{t.iuTitle}</h3><p className="sr-muted" id="sr-interval-warning">{compact ? t.iuModelScope : t.iuWarning}</p>
  {!compact && <p>{t.iuSeparate}</p>}
  <ResearchHelp language={language} topic="intervalHelp">{compact && <p>{t.iuWarning}</p>}</ResearchHelp>
  <button className="sr-submit" type="button" aria-describedby={'sr-interval-warning'+(state.error?' sr-interval-error':'')} disabled={!client.configured||state.status==='loading'} onClick={()=>controller.current?.submit(form)}>{state.status==='loading'?t.loading:t.iuRun}</button>
  {state.status==='loading'&&<p role="status">{t.loading}</p>}{state.error&&<p id="sr-interval-error" className="sr-error" role="alert">{state.error.code==='validation'?t.validation+' '+state.error.fields.map(k=>t[k]).join(', '):t.iuError}</p>}
  <div aria-live="polite">{state.result&&<IntervalResult result={state.result} language={language}/>}</div>
 </div>;
}
