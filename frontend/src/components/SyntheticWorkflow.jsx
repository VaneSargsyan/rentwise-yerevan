import React,{useEffect,useRef,useState} from 'react';
import {createWorkflowController} from '../research/workflowController.js';
import {workflowStatuses} from '../api/workflowAdapter.js';
import {translations,locales} from '../research/translations.js';

export function WorkflowContent({state,language='hy',onSelect}){
 const t=translations[language],a=state.attempt;
 const time=value=>new Intl.DateTimeFormat(locales[language],{dateStyle:'medium',timeStyle:'medium',timeZone:'UTC'}).format(new Date(value))+' UTC';
 const number=value=>new Intl.NumberFormat(locales[language]).format(value);
 return <div className="sr-review-grid"><ul className="sr-review-list" aria-label={t.wfHistory}>{state.attempts.map(item=><li key={item.id}><button type="button" aria-pressed={a?.id===item.id} onClick={()=>onSelect(item.id)}>{item.period.id} · {t['wf_'+item.status]}<br/>{item.id}</button></li>)}</ul><div aria-busy={state.detailStatus==='loading'}>
  {state.detailStatus==='loading'?<p role="status">{t.wfLoading}</p>:!a?<p>{t.wfSelect}</p>:<>
   <h3>{a.period.id} · {t['wf_'+a.status]}</h3>
   <details className="sr-audit"><summary>{t.provenance}</summary><p className="sr-review-id">{a.id}</p>
   <dl className="sr-details"><div><dt>{t.wfPeriod}</dt><dd>{a.period.id} · {a.period.timezone}</dd></div><div><dt>{t.wfFixture}</dt><dd>{a.fixture_name} · {a.fixture_version}</dd></div><div><dt>{t.wfExecution}</dt><dd><time dateTime={a.started_at}>{time(a.started_at)}</time></dd></div><div><dt>{t.wfObservation}</dt><dd><time dateTime={a.observation_at}>{time(a.observation_at)}</time></dd></div>{a.finished_at&&<div><dt>{t.wfFinished}</dt><dd><time dateTime={a.finished_at}>{time(a.finished_at)}</time></dd></div>}{a.retry_of&&<div><dt>{t.wfRetry}</dt><dd>{a.retry_of}</dd></div>}</dl><p>{a.fixture_batch_id}</p><p>{a.fixture_sha256}</p><p>{a.operation_id}</p><p>{a.input_kind}</p></details>
   {a.error_category&&<p className="sr-callout">{t['wfError_'+a.error_category]}</p>}{a.reconciled&&<p>{t.wfReconciled}</p>}
   <h4>{t.wfSummary}</h4>{a.summary?<><dl className="sr-details">{[['wfProcessed','processed_observations'],['wfCreated','created_inventory'],['wfUpdated','updated_inventory'],['wfStale','stale_listings'],['wfArchived','archived_listings'],['wfRestored','restored_listings']].map(([label,key])=><div key={key}><dt>{t[label]}</dt><dd>{number(a.summary[key])}</dd></div>)}</dl>{a.summary.inventory_commit_reused&&<p>{t.wfReused}</p>}</>:<p>{t.wfUnavailable}</p>}
  </>}
 </div></div>;
}
export default function SyntheticWorkflow({client,language='hy'}){
 const t=translations[language],controller=useRef(null);
 const [state,setState]=useState({listStatus:'idle',attempts:[],total:0,status:null,offset:0,summary:null,detailStatus:'idle',attempt:null,error:null});
 useEffect(()=>{const next=createWorkflowController(client,setState);controller.current=next;return()=>next.dispose();},[client]);
 return <section className="sr-card sr-review" aria-labelledby="wf-title"><h2 id="wf-title" tabIndex={-1}>{t.wfTitle}</h2><p className="sr-callout sr-section-warning">{t.wfOffline}</p><details className="sr-help"><summary>{t.wfFixture}</summary><p>{t.wfManual}</p></details>
  <div className="sr-list-toolbar">
  <div className="sr-field"><label htmlFor="wf-status">{t.rqStatus}</label><select id="wf-status" value={state.status||''} onChange={e=>controller.current?.load(e.target.value||null)}><option value="">{t.rqAll}</option>{workflowStatuses.map(s=><option key={s} value={s}>{t['wf_'+s]}</option>)}</select></div>
  <button className="sr-submit" type="button" disabled={!client.configured||state.listStatus==='loading'} onClick={()=>controller.current?.load()}>{state.listStatus==='loading'?t.wfLoading:t.wfLoad}</button>
  </div>
  {state.listStatus==='loading'&&<p role="status">{t.wfLoading}</p>}{state.listStatus==='success'&&!state.attempts.length&&<p role="status">{t.wfEmpty}</p>}{state.error&&<p className="sr-error" role="alert">{t.wfError}</p>}
  {state.summary&&<details><summary>{t.wfCounts}</summary><dl className="sr-details">{workflowStatuses.map(s=><div key={s}><dt>{t['wf_'+s]}</dt><dd>{new Intl.NumberFormat(locales[language]).format(state.summary.status_counts[s])}</dd></div>)}</dl></details>}
  {state.attempts.length > 0 && <WorkflowContent state={state} language={language} onSelect={id=>controller.current?.select(id)}/>}
  {(state.total>20||state.offset>0)&&<nav aria-label={t.wfHistory}><button type="button" disabled={state.listStatus==='loading'||state.offset===0} onClick={()=>controller.current?.load(state.status,state.offset-20)}>{t.rqPrevious}</button><button type="button" disabled={state.listStatus==='loading'||state.offset+20>=state.total||state.offset+20>1000} onClick={()=>controller.current?.load(state.status,state.offset+20)}>{t.rqNext}</button></nav>}
 </section>;
}
