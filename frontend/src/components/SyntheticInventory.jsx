import React,{useEffect,useRef,useState} from 'react';
import {inventoryStatuses} from '../api/inventoryAdapter.js';
import {createInventoryController} from '../research/inventoryController.js';
import {translations,districts,languages,locales} from '../research/translations.js';

export function InventoryContent({state,language='hy',onSelect}){
 const t=translations[language],record=state.detail?.listing,h=state.history;
 const time=value=>new Intl.DateTimeFormat(locales[language],{dateStyle:'medium',timeStyle:'medium',timeZone:'UTC'}).format(new Date(value))+' UTC';
 const number=value=>new Intl.NumberFormat(locales[language],{maximumFractionDigits:2}).format(value);
 return <div className="sr-review-grid"><ul className="sr-review-list" aria-label={t.ivTitle}>{state.listings.map(r=><li key={r.id}><button type="button" aria-pressed={record?.id===r.id} onClick={()=>onSelect(r.id)}>{t.ivListing} {r.source_listing_id} · {t['iv_'+r.status]}<br/>{districts.find(d=>d[0]===r.district)?.[languages.indexOf(language)]} · {number(r.monthly_rent_amd)} {t.currency}</button></li>)}</ul>
  <div aria-busy={state.detailStatus==='loading'}>{state.detailStatus==='loading'?<p role="status">{t.ivLoading}</p>:!record?<p>{t.ivSelect}</p>:<>
   <h3>{t.ivListing} {record.source_listing_id} · {t['iv_'+record.status]}</h3>
   <dl className="sr-details"><div><dt>{t.rent}</dt><dd>{number(record.monthly_rent_amd)} {t.currency}</dd></div><div><dt>{t.area_sqm}</dt><dd>{number(record.area_sqm)}</dd></div><div><dt>{t.ivLastSeen}</dt><dd><time dateTime={record.last_seen_at}>{time(record.last_seen_at)}</time></dd></div><div><dt>{t.ivAbsences}</dt><dd>{number(record.absence_dates.length)}</dd></div><div><dt>{t.ivRevision}</dt><dd>{number(record.revision)}</dd></div></dl>
   <p className="sr-callout">{t['ivReason_'+record.last_reason]}</p>
   <details className="sr-audit"><summary>{t.ivObservationHistory}</summary>
    <p className="sr-review-id">{record.id}</p><p>{record.source_identity} · {record.input_kind}</p>
    <p>{record.last_successful_observation_id}</p><p>{record.last_successful_batch_id}</p>
   </details>
   {h&&<details className="sr-audit"><summary>{t.ivHistory}</summary><ol start={h.offset+1}>{h.events.map(e=><li key={e.id}><p>{e.previous_status?t['iv_'+e.previous_status]+' → ':''}{t['iv_'+e.new_status]} · <time dateTime={e.occurred_at}>{time(e.occurred_at)}</time></p><p>{t['ivReason_'+e.reason]}</p><p>{t.ivEvidence}: {e.evidence_reference}</p><p>{e.operation_id} · {t.ivRevision} {number(e.revision)}</p></li>)}</ol>
    {(h.total>20||h.offset>0)&&<nav aria-label={t.ivHistory}><button type="button" disabled={h.offset===0} onClick={()=>onSelect(record.id,h.offset-20)}>{t.ivHistoryPrevious}</button><button type="button" disabled={h.offset+20>=h.total||h.offset+20>1000} onClick={()=>onSelect(record.id,h.offset+20)}>{t.ivHistoryNext}</button></nav>}</details>}
  </>}</div></div>;
}
export default function SyntheticInventory({client,language='hy'}){
 const t=translations[language],controller=useRef(null);
 const [state,setState]=useState({listStatus:'idle',listings:[],total:0,offset:0,status:null,detailStatus:'idle',detail:null,history:null,error:null});
 useEffect(()=>{const next=createInventoryController(client,setState);controller.current=next;return()=>next.dispose();},[client]);
 return <section className="sr-card sr-review sr-inventory" aria-labelledby="iv-title"><h2 id="iv-title" tabIndex={-1}>{t.ivTitle}</h2><p className="sr-callout sr-section-warning">{t.ivWarning}</p><details className="sr-help"><summary>{t.ivReadOnly}</summary><p>{t.ivLimitations}</p></details>
  <div className="sr-list-toolbar">
  <div className="sr-field"><label htmlFor="iv-status">{t.ivStatus}</label><select id="iv-status" value={state.status||''} onChange={e=>controller.current?.load(e.target.value||null)}><option value="">{t.rqAll}</option>{inventoryStatuses.map(s=><option key={s} value={s}>{t['iv_'+s]}</option>)}</select></div>
  <button className="sr-submit" type="button" disabled={!client.configured||state.listStatus==='loading'} onClick={()=>controller.current?.load()}>{state.listStatus==='loading'?t.ivLoading:t.ivLoad}</button>
  </div>
  {state.listStatus==='loading'&&<p role="status">{t.ivLoading}</p>}{state.listStatus==='success'&&!state.listings.length&&<p role="status">{t.ivEmpty}</p>}{state.error&&<p role="alert" className="sr-error">{state.error==='conflict'?t.ivConflict:t.ivError}</p>}
  {state.listings.length > 0 && <InventoryContent state={state} language={language} onSelect={(id,offset)=>controller.current?.select(id,offset)}/>}
  {(state.total>20||state.offset>0)&&<nav aria-label={t.ivTitle}><button type="button" disabled={state.listStatus==='loading'||state.offset===0} onClick={()=>controller.current?.load(state.status,state.offset-20)}>{t.rqPrevious}</button><button type="button" disabled={state.listStatus==='loading'||state.offset+20>=state.total||state.offset+20>1000} onClick={()=>controller.current?.load(state.status,state.offset+20)}>{t.rqNext}</button></nav>}
 </section>;
}
