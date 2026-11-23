import ResearchHelp from './ResearchHelp.jsx';
import React,{useEffect,useRef,useState} from 'react';
import {translations,locales} from '../research/translations.js';
import {createOntologyController,ontologySelection} from '../research/ontologyController.js';
import {ontologyLabel} from '../api/ontologyAdapter.js';

function EntityName({entity,language}){
 const label=ontologyLabel(entity,language);
 return <span lang={label.language}>{label.text}</span>;
}
export function OntologyContent({report,language='hy',category='apartment',selected=null,relationship='all',onCategory=()=>{},onSelect=()=>{},onRelationship=()=>{}}){
 const t=translations[language];const {entities,current}=ontologySelection(report,category,selected);
 const relationships=current?.relationships.filter(r=>relationship==='all'||r.type===relationship)??[];
 return <>
  <div className="sr-ontology-controls">
   <div className="sr-field"><label htmlFor="sr-ontology-category">{t.oeCategory}</label><select id="sr-ontology-category" value={category} onChange={e=>onCategory(e.target.value)}>{['all',...report.categories].map(value=><option key={value} value={value}>{value==='all'?t.oeAll:t['oeType_'+value]}</option>)}</select></div>
   <div className="sr-field"><label htmlFor="sr-ontology-entity">{t.oeEntity}</label><select id="sr-ontology-entity" value={current?.id??''} disabled={!entities.length} onChange={e=>onSelect(e.target.value,category)}>{!current&&<option value="">{t.oeEmpty}</option>}{entities.map(entity=><option key={entity.id} value={entity.id} lang={ontologyLabel(entity,language).language}>{ontologyLabel(entity,language).text}</option>)}</select></div>
   <div className="sr-field"><label htmlFor="sr-ontology-relation">{t.oeRelationship}</label><select id="sr-ontology-relation" value={relationship} onChange={e=>onRelationship(e.target.value)}>{['all',...report.relationship_types].map(value=><option key={value} value={value}>{value==='all'?t.oeAll:t['oeRelation_'+value]}</option>)}</select></div>
  </div>
  {report.truncated&&<p className="sr-callout">{t.oeTruncated}</p>}
  {!current?<p role="status" className="sr-callout">{t.oeEmpty}</p>:<div className="sr-ontology-detail">
   <div className="sr-ontology-node"><p>{t['oeType_'+current.type]}</p><h3><EntityName entity={current} language={language}/></h3></div>
   <p className="sr-visually-hidden" role="status" aria-atomic="true">{t.selectionAnnouncement}: <EntityName entity={current} language={language}/></p>

   {current.hypothesis_only&&<p className="sr-callout">{t.oeTierWarning}</p>}
   {!relationships.length?<p className="sr-callout">{t.oeNoRelations}</p>:<ul className="sr-ontology-relations">{relationships.map(r=><li key={r.type+'|'+r.target_id}>
    <p className="sr-ontology-edge"><span aria-hidden="true">↓</span>{t['oeRelation_'+r.type]}</p><button className="sr-stat-retry" type="button" onClick={()=>onSelect(r.target_id,r.target_type)}><EntityName entity={{id:r.target_id,labels:r.target_labels}} language={language}/></button>
    <p className="sr-hint">{t['oeType_'+r.target_type]}</p>
    {r.distance_km!==null&&<p>{t.oeDistance}: <strong>{new Intl.NumberFormat(locales[language],{maximumFractionDigits:3}).format(r.distance_km)} {r.unit}</strong></p>}
   </li>)}</ul>}
   <details className="sr-provenance"><summary>{t.oeEntity} · {t.oeCoordinates}</summary>
   <dl className="sr-details"><div><dt>{t.oeEntity}</dt><dd>{current.id}</dd></div><div><dt>{t.oeCategory}</dt><dd>{t['oeType_'+current.type]}</dd></div><div><dt>{t.oeCoordinates}</dt><dd>{t['oeStatus_'+current.coordinate_status]}</dd></div></dl>
    {relationships.length > 0 && <dl className="sr-details">{relationships.map(r => <div key={r.type+'|'+r.target_id}>
      <dt><EntityName entity={{id:r.target_id,labels:r.target_labels}} language={language}/></dt><dd>{r.target_id}</dd>
    </div>)}</dl>}
   </details>
  </div>}

  <details className="sr-provenance"><summary>{t.oeProvenance}</summary><p>{t.oeFallback}</p><p>{t.oeDistanceNote}</p><p>{t.oeTierWarning}</p><dl className="sr-details">{[['oeVersion',report.ontology_version],['oeFixtureVersion',report.fixture_version],['oeFingerprint',report.graph_sha256]].map(([key,value])=><div key={key}><dt>{t[key]}</dt><dd>{value}</dd></div>)}</dl></details>
 </>;
}

export function OntologyStatus({state,configured,language='hy'}){
 const t=translations[language];
 return <>{!configured&&<p>{t.oeUnavailable}</p>}
  {state.status==='loading'&&<p className="sr-loading" role="status">{t.oeLoading}</p>}
  {state.error&&<p className="sr-error" role="alert">{t.oeError}</p>}</>;
}

export default function SyntheticOntologyExplorer({client,language='hy'}){
 const [state,setState]=useState({status:'idle',report:null,error:null});
 const [category,setCategory]=useState('apartment'),[selected,setSelected]=useState(null),[relationship,setRelationship]=useState('all');
 const controller=useRef(null);const t=translations[language];
 useEffect(()=>{const next=createOntologyController(client,setState);controller.current=next;if(client.configured)next.load();else next.cancel();return()=>next.dispose();},[client]);
 function chooseCategory(value){setCategory(value);setSelected(null);}
 function chooseEntity(value,type){setCategory(type);setSelected(value);document.getElementById('sr-ontology-entity')?.focus();}
 return <section className="sr-card sr-ontology" aria-labelledby="sr-ontology-title" aria-busy={state.status==='loading'}>
  <h2 id="sr-ontology-title" tabIndex={-1}>{t.oeTitle}</h2><p className="sr-muted">{t.oeIntro}</p>
  <p className="sr-callout sr-section-warning">{t.oeSyntheticWarning}</p>
  <ResearchHelp language={language} topic="ontologyHelp"><p>{t.oeGeoWarning}</p></ResearchHelp>
  <OntologyStatus state={state} configured={client.configured} language={language}/>
  {client.configured&&state.report&&<OntologyContent report={state.report} language={language} category={category} selected={selected} relationship={relationship} onCategory={chooseCategory} onSelect={chooseEntity} onRelationship={setRelationship}/>}
  <button className="sr-stat-retry" type="button" disabled={!client.configured||state.status==='loading'} onClick={()=>controller.current?.load()}>{t.oeReload}</button>
 </section>;
}
