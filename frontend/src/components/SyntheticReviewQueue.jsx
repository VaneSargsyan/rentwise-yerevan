import React,{useEffect,useRef,useState} from 'react';
import {createReviewController} from '../research/reviewController.js';
import {reviewStatuses,reviewTransitions} from '../api/reviewAdapter.js';
import {districts,languages,locales,translations} from '../research/translations.js';

export function ReviewForm({review,language,onSave,busy,error}){
 const t=translations[language],allowed=reviewTransitions[review.status];
 const [status,setStatus]=useState(allowed[0]||''),[note,setNote]=useState('');
 const noteRef=useRef(null);
 useEffect(()=>{if(error==='reviewValidation')noteRef.current?.focus();},[error]);
 if(!allowed.length)return <p>{t.rqTerminal}</p>;
 return <form onSubmit={event=>{event.preventDefault();onSave(status,note);}} noValidate aria-label={t.rqSave}>
  <div className="sr-field"><label htmlFor="rq-new-status">{t.rqStatus}</label><select id="rq-new-status" value={status} disabled={busy} onChange={e=>setStatus(e.target.value)}>{allowed.map(s=><option key={s} value={s}>{t['rq_'+s]}</option>)}</select></div>
  <div className="sr-field"><label htmlFor="rq-note">{t.rqNote}</label><textarea ref={noteRef} id="rq-note" value={note} maxLength={500} disabled={busy} required={['reviewed','dismissed'].includes(status)} aria-invalid={error==='reviewValidation'||undefined} aria-describedby={'rq-note-hint'+(error==='reviewValidation'?' rq-validation':'')} onChange={e=>setNote(e.target.value)}/><p className="sr-hint" id="rq-note-hint">{t.rqNoteHint}</p></div>
  {error==='reviewValidation'&&<p role="alert" id="rq-validation">{t.rqValidation}</p>}
  <button className="sr-submit" type="submit" disabled={busy}>{busy?t.rqSaving:t.rqSave}</button>
 </form>;
}
export function ReviewContent({state,language,onSelect,onSave,onReload}){
 const t=translations[language],r=state.detail?.review;
 const number=value=>new Intl.NumberFormat(locales[language],{maximumFractionDigits:6}).format(value);
 return <div className="sr-review-grid">
  <div><ul className="sr-review-list" aria-label={t.rqTitle}>{state.reviews.map(item=><li key={item.id}><button type="button" disabled={state.updateStatus==='loading'} aria-pressed={r?.id===item.id} onClick={()=>onSelect(item.id)}><span>{item.listing_id}</span> · {t['rq_'+item.status]}<br/><span>{districts.find(d=>d[0]===item.district)?.[languages.indexOf(language)]}</span></button></li>)}</ul></div>
  <div aria-busy={state.detailStatus==='loading'||state.updateStatus==='loading'}>{state.detailStatus==='loading'?<p role="status">{t.rqLoading}</p>:!r?<p>{t.rqSelect}</p>:<>
   <h3>{r.listing_id} · {t['rq_'+r.status]}</h3>
   <h4>{t.rqReason}</h4><p>{r.explanation_code==='above_robust_threshold'?t.rqAbove:t.rqBelow}</p>
   <details className="sr-audit"><summary>{t.riEvidence}</summary><p className="sr-review-id">{r.id}</p><p>{r.observation_id} · {r.run_id}</p>
   <dl className="sr-details">{[[t.rqPrice,r.monthly_rent_per_sqm_amd],[t.rqBaseline,r.evidence.peer_median],[t.rqMad,r.evidence.peer_mad],[t.rqScore,r.evidence.score],[t.rqPeers,r.evidence.reference_count],[t.rqThreshold,r.evidence.score_threshold]].map(([label,value])=><div key={label}><dt>{label}</dt><dd>{number(value)}</dd></div>)}</dl>
   <p className="sr-hint">{t.riScope} · {r.detection_method_version}</p></details>
   <p>{t.rqActor}</p><ReviewForm key={r.id+':'+r.revision} review={r} language={language} onSave={onSave} busy={state.updateStatus==='loading'} error={state.error}/>
   {state.error==='conflict'&&<button type="button" onClick={()=>onReload(r.id)}>{t.rqReload}</button>}
   <details className="sr-audit"><summary>{t.rqHistory}</summary><ol>{state.detail.history.map(e=><li key={e.id}><p>{e.previous_status?t['rq_'+e.previous_status]+' → ':''}{t['rq_'+e.new_status]} · <time dateTime={e.occurred_at}>{new Intl.DateTimeFormat(locales[language],{dateStyle:'medium',timeStyle:'medium',timeZone:'UTC'}).format(new Date(e.occurred_at))} UTC</time></p><p>{e.actor_id==='synthetic-review-seed'?t.rqCreated:t.rqActor}</p>{e.note&&<p className="sr-review-note">{e.note}</p>}</li>)}</ol></details>
  </>}</div>
 </div>;
}
export default function SyntheticReviewQueue({client,language='hy'}){
 const t=translations[language],controller=useRef(null);
 const [state,setState]=useState({listStatus:'idle',reviews:[],total:0,offset:0,filters:{},detailStatus:'idle',detail:null,updateStatus:'idle',error:null,message:null});
 useEffect(()=>{const next=createReviewController(client,setState);controller.current=next;return()=>next.dispose();},[client]);
 const busy=state.updateStatus==='loading';
 function filter(key,value){controller.current?.load({...state.filters,[key]:value||undefined});}
 return <section className="sr-card sr-review" aria-labelledby="rq-title"><h2 id="rq-title" tabIndex={-1}>{t.rqTitle}</h2><p className="sr-callout sr-section-warning">{t.rqWarning}</p>
  <div className="sr-list-toolbar">
  <div className="sr-fields"><div className="sr-field"><label htmlFor="rq-status">{t.rqStatus}</label><select id="rq-status" value={state.filters.status||''} disabled={busy} onChange={e=>filter('status',e.target.value)}><option value="">{t.rqAll}</option>{reviewStatuses.map(s=><option key={s} value={s}>{t['rq_'+s]}</option>)}</select></div>
  <div className="sr-field"><label htmlFor="rq-district">{t.district}</label><select id="rq-district" value={state.filters.district||''} disabled={busy} onChange={e=>filter('district',e.target.value)}><option value="">{t.rqAll}</option>{districts.map(d=><option key={d[0]} value={d[0]}>{d[languages.indexOf(language)]}</option>)}</select></div></div>
  <button type="button" className="sr-submit" disabled={!client.configured||busy||state.listStatus==='loading'} onClick={()=>controller.current?.load()}>{state.listStatus==='loading'?t.rqLoading:t.rqLoad}</button>
  </div>
  {state.listStatus==='loading'&&<p role="status">{t.rqLoading}</p>}
  {state.listStatus==='success'&&!state.reviews.length&&<p role="status">{t.rqEmpty}</p>}
  {state.error&&state.error!=='reviewValidation'&&<p role="alert" className="sr-error">{state.error==='conflict'?t.rqConflict:state.error==='localOnly'?t.rqLocalOnly:t.rqError}</p>}
  {state.message&&<p role="status">{t.rqSaved}</p>}
  {state.reviews.length > 0 && <ReviewContent state={state} language={language} onSelect={id=>controller.current?.select(id)} onReload={id=>controller.current?.select(id)} onSave={(status,note)=>controller.current?.save(status,note)}/>}
  {(state.total>20||state.offset>0)&&<nav aria-label={t.rqTitle}><button type="button" disabled={busy||state.listStatus==='loading'||state.offset===0} onClick={()=>controller.current?.load(state.filters,state.offset-20)}>{t.rqPrevious}</button><button type="button" disabled={busy||state.listStatus==='loading'||state.offset+20>=state.total||state.offset+20>1000} onClick={()=>controller.current?.load(state.filters,state.offset+20)}>{t.rqNext}</button></nav>}
 </section>;
}
