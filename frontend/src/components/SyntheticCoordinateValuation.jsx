import React,{useEffect,useRef,useState} from 'react';
import {coordinatePresets} from '../research/coordinatePresets.js';
import {createCoordinateController} from '../research/coordinateController.js';
import {fieldAccessibility,useValidationFocus} from '../research/formAccessibility.js';
import {translations,locales} from '../research/translations.js';
const initialForm={presetId:'interior',area_sqm:'60',rooms:'2',floor:'0',total_floors:'9'};
const outcomes={synthetic_research_estimate:'cvResolved',outside_coverage:'cvOutside',ambiguous_boundary:'cvBoundary',overlapping_districts:'cvOverlap',invalid_coordinate:'cvInvalidCoordinate',unsupported_geometry:'cvUnsupported',insufficient_evidence:'cvInsufficientEvidence',blocked_dependency:'cvBlocked',insufficient_data:'cvInsufficientData'};
const errors={validation:'cvValidation',invalidRequest:'cvRejected',serviceUnavailable:'cvService',network:'cvNetwork',invalidResponse:'cvResponseError',unavailable:'cvUnavailable'};
const features={nearest_metro_distance:'cvMetro',nearest_university_distance:'cvUniversity',city_center_distance:'cvCenter'};

export function CoordinateResult({report,language='hy'}){
 const t=translations[language],format=(value,digits=2)=>value===null?t.cvEvidenceUnavailable:new Intl.NumberFormat(locales[language],{maximumFractionDigits:digits}).format(value);
 const geo=report.geography;
 return <div className="sr-cv-result">
  <section className="sr-cv-status" aria-labelledby="sr-cv-status"><h3 id="sr-cv-status">{t.cvStatus}</h3><p>{t[outcomes[report.outcome]]}</p>
   {report.explanations.filter(key=>key!==outcomes[report.outcome]).map(key=><p className="sr-hint" key={key}>{t[key]}</p>)}
  </section>
  <section className="sr-cv-model"><h3>{t.cvPrice}</h3>{report.estimate?<>
   <div className="sr-price">{format(report.estimate.amount)} <span>{t.currency}</span></div><p className="sr-muted">{t.monthly}</p>
   <dl className="sr-details"><div><dt>{t.model}</dt><dd>{t[report.estimate.model]}</dd></div><div><dt>{t.modelVersion}</dt><dd>{report.estimate.modelVersion}</dd></div>
    <div><dt>{t.schemaVersion}</dt><dd>{report.estimate.featureVersion}</dd></div><div><dt>{t.missing}</dt><dd>{report.estimate.missing.length?report.estimate.missing.map(k=>t[k]).join(', '):t.noneMissing}</dd></div>
    <div><dt>{t.uncertainty}</dt><dd>{t.uncertaintyUnavailable}</dd></div></dl>
  </>:<p className="sr-callout">{t.cvNoEstimate}</p>}</section>
  <section className="sr-cv-context"><h3>{t.cvGeography}</h3><p className="sr-hint">{t.cvContextOnly}</p><p className="sr-hint">{t.cvGeoLimit}</p>
   <dl className="sr-details"><div><dt>{t.district}</dt><dd>{report.district?t[report.district==='alpha'?'cvAlpha':'cvBeta']:t.cvEvidenceUnavailable}</dd></div>
    {[['cvCoordinateStatus',geo?.coordinateStatus],['cvBoundaryStatus',geo?.geometryStatus],['cvReferenceStatus',geo?.referenceStatus]].map(([label,status])=><div key={label}><dt>{t[label]}</dt><dd>{status==='synthetic_verified'?t.cvFixtureChecked:t.cvEvidenceUnavailable}</dd></div>)}
   </dl>
   {geo&&<dl className="sr-cv-distances">{geo.features.map(feature=><div key={feature.feature}><dt>{t[features[feature.feature]]}</dt><dd>{feature.available?`${format(feature.distanceKm,3)} km`:t.cvEvidenceUnavailable}</dd></div>)}</dl>}
   <p className="sr-hint">{t.cvDistanceMethod}</p><p className="sr-hint">{t.cvTier}</p>
  </section>
  {report.statistics&&<section className="sr-cv-snapshot"><h3>{t.cvSample}</h3><dl className="sr-details">
   {[[t.statsCount,report.statistics.sampleSize,''],[t.statsMedianSqm,report.statistics.medianPerSqm,t.statsSqmUnit],[t.statsStdRent,report.statistics.stdRent,t.currency],[t.statsStdSqm,report.statistics.stdPerSqm,t.statsSqmUnit],[t.statsIndex,report.statistics.index,'']].map(([label,value,unit])=><div key={label}><dt>{label}</dt><dd>{format(value)}{value!==null&&unit&&` ${unit}`}</dd></div>)}
  </dl><p className="sr-hint">{t.statsDdof}</p><p className="sr-hint">{t.statsIndexExplanation}</p></section>}
  {report.dependencies&&<details className="sr-provenance"><summary>{t.provenance}</summary><dl className="sr-details">
   <div><dt>{t.cvDataset}</dt><dd>{report.dependencies.datasetVersion}</dd></div><div><dt>{t.cvBoundaryVersion}</dt><dd>{report.dependencies.boundaryVersion}</dd></div><div><dt>{t.cvReferenceVersion}</dt><dd>{report.dependencies.referenceVersion}</dd></div><div><dt>{t.statsSnapshot}</dt><dd>{new Intl.DateTimeFormat(locales[language],{dateStyle:'medium',timeStyle:'short',timeZone:'UTC'}).format(new Date(report.dependencies.evaluatedAt))} UTC</dd></div>
  </dl></details>}
  <p className="sr-callout">{t.cvSafety}</p><p className="sr-hint">{t.cvLimits}</p>
 </div>;
}

export default function SyntheticCoordinateValuation({client,language='hy'}){
 const [form,setForm]=useState(initialForm),[state,setState]=useState({status:'idle',result:null,error:null});
 const controller=useRef(null);const t=translations[language];const preset=coordinatePresets.find(p=>p.id===form.presetId);
 useValidationFocus(state.error,'sr-cv-');
 const coordinates=new Intl.NumberFormat(locales[language],{maximumFractionDigits:6});
 useEffect(()=>{const next=createCoordinateController(client,setState);controller.current=next;next.cancel();return()=>next.dispose();},[client]);
 function update(key,value){controller.current?.cancel();setForm(previous=>({...previous,[key]:value}));}
 function submit(event){event.preventDefault();controller.current?.submit(form);}
 return <section className="sr-card sr-cv" aria-labelledby="sr-cv-title">
  <h2 id="sr-cv-title" tabIndex={-1}>{t.cvTitle}</h2><p className="sr-muted">{t.cvIntro}</p><p className="sr-callout">{t.cvWarning}</p>
  {!client.configured&&<p className="sr-muted">{t.cvUnavailable}</p>}
  <div className="sr-cv-workspace"><form onSubmit={submit} noValidate aria-labelledby="sr-cv-input-title" aria-describedby={state.error?'sr-cv-error':undefined}>
   <h3 id="sr-cv-input-title">{t.cvInputs}</h3><div className="sr-field"><label htmlFor="sr-cv-preset">{t.cvPreset}</label><select id="sr-cv-preset" {...fieldAccessibility(state.error,'presetId','sr-cv-preset-note','sr-cv-error')} value={form.presetId} onChange={event=>update('presetId',event.target.value)}>
    {coordinatePresets.map(p=><option key={p.id} value={p.id}>{t[p.label]}</option>)}
   </select></div><p className="sr-hint" id="sr-cv-preset-note">{t.cvPresetNote}</p><p className="sr-hint">{t.cvCrs}</p>
   <dl className="sr-details"><div><dt>{t.cvLatitude}</dt><dd>{coordinates.format(preset.latitude)}</dd></div><div><dt>{t.cvLongitude}</dt><dd>{coordinates.format(preset.longitude)}</dd></div></dl>
   <div className="sr-fields">{[['area_sqm',15,350,'0.1'],['rooms',1,10,'1'],['floor',0,40,'1'],['total_floors',1,40,'1']].map(([key,min,max,step])=><div className="sr-field" key={key}><label htmlFor={`sr-cv-${key}`}>{t[key]}{key==='area_sqm'&&<span className="sr-optional"> · {t.requiredLabel}</span>}{key!=='area_sqm'&&<span className="sr-optional"> · {t.optional}</span>}</label>
    <input id={`sr-cv-${key}`} type="number" min={min} max={max} step={step} required={key==='area_sqm'} value={form[key]} {...fieldAccessibility(state.error,key,'sr-cv-optional','sr-cv-error')} onChange={event=>update(key,event.target.value)}/>
   </div>)}</div><p id="sr-cv-optional" className="sr-hint">{t.optionalNote}</p>
   {state.error&&<p className="sr-error" id="sr-cv-error" role="alert">{t[errors[state.error.code]||'cvServerError']}</p>}
   <button type="submit" className="sr-submit" disabled={!client.configured||state.status==='loading'}>{state.status==='loading'?t.cvLoading:t.cvSubmit}<span aria-hidden="true">↗</span></button>
  </form>
  <div className="sr-cv-output" aria-live="polite" aria-busy={client.configured&&state.status==='loading'}>{client.configured&&state.status==='loading'?<p className="sr-loading" role="status">{t.cvLoading}</p>:client.configured&&state.result?<CoordinateResult report={state.result} language={language}/>:state.error?<p className="sr-callout">{t.requestFailedState}</p>:<p className="sr-empty">{t.cvReady}</p>}</div>
  </div><p className="sr-hint">{t.cvLimits}</p>
 </section>;
}
