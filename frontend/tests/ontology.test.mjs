import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {loadComponent} from './loadComponent.mjs';
import {createResearchClient,ONTOLOGY_ENDPOINT} from '../src/api/researchClient.js';
import {adaptOntology,ontologyCategories,ontologyRelations,ontologyLabel} from '../src/api/ontologyAdapter.js';
import {createOntologyController,ontologySelection} from '../src/research/ontologyController.js';
import {createEstimateController} from '../src/research/estimateController.js';
import {languages,translations} from '../src/research/translations.js';
const fixture=JSON.parse(await readFile(new URL('./fixtures/synthetic-ontology.json',import.meta.url),'utf8'));
const data=()=>structuredClone(fixture);
const json=(body,status=200)=>new Response(JSON.stringify(body),{status,headers:{'Content-Type':'application/json'}});
const client=fetchImpl=>createResearchClient({configured:true,fetchImpl});
const deferred=()=>{let resolve;const promise=new Promise(yes=>{resolve=yes;});return {promise,resolve};};
const {default:Explorer,OntologyContent,OntologyStatus}=await loadComponent(new URL('../src/components/SyntheticOntologyExplorer.jsx',import.meta.url));
const render=(props={})=>renderToStaticMarkup(React.createElement(OntologyContent,{report:adaptOntology(data()),language:'en',...props}));

// A legitimate React element tree callback test, not a DOM/browser substitute.
function elements(tree,type){
 const found=[];function visit(node){if(!node||typeof node!=='object')return;if(node.type===type)found.push(node);React.Children.forEach(node.props?.children,visit);}visit(tree);return found;
}

test('ontology client loads only the fixed same-origin GET endpoint',async()=>{
 const calls=[];const report=await client(async(...args)=>{calls.push(args);return json(data());}).ontologyExplore();
 assert.equal(report.entities.length,21);assert.equal(calls.length,1);const [url,options]=calls[0];
 assert.equal(url,ONTOLOGY_ENDPOINT);assert.equal(options.method,'GET');assert.equal(options.credentials,'omit');assert.equal(options.redirect,'error');assert.equal(options.cache,'no-store');
});
test('safe filter encoding is allowlisted and invalid filters never fetch',async()=>{
 let calls=0;const api=client(async url=>{calls++;assert.equal(url,ONTOLOGY_ENDPOINT+'?category=apartment');const d=data();d.filters.category='apartment';d.entities=d.entities.filter(e=>e.type==='apartment');d.returned_count=d.total_count=2;return json(d);});
 assert.equal((await api.ontologyExplore({category:'apartment'})).entities.length,2);
 for(const filters of [{sparql:'SERVICE'},{sort:'desc'},{limit:0},{limit:41},{limit:NaN},{entity_id:'../../private'},{category:'unknown'}])await assert.rejects(api.ontologyExplore(filters),{code:'validation'});
 assert.equal(calls,1);
});
test('disabled transport never fetches ontology',async()=>{
 let calls=0;await assert.rejects(createResearchClient({configured:false,fetchImpl:()=>{calls++;}}).ontologyExplore(),{code:'unavailable'});assert.equal(calls,0);
});
test('strict metadata requires synthetic provenance and all false operational flags',()=>{
 for(const field of ['geographic_coordinates_verified','operational_authorization','real_data_eligible','coordinate_valuation_enabled','verified_fair_market_rent']){const d=data();d[field]=true;assert.throws(()=>adaptOntology(d));}
 for(const change of [{input_kind:'real'},{ontology_version:'future'},{graph_sha256:'wrong'},{provenance:'private/path'}])assert.throws(()=>adaptOntology({...data(),...change}));
});
test('missing malformed or private response fields fail closed',async()=>{
 for(const value of [null,[],{},'private',{...data(),contact_phone:'SECRET'}])await assert.rejects(client(async()=>json(value)).ontologyExplore(),{code:'invalidResponse'});
 const d=data();d.entities[0].description='SECRET';assert.throws(()=>adaptOntology(d));
});
test('invalid labels are rejected rather than displayed as contact data',()=>{
 for(const value of ['contact@example.com','<script>','https://private','phone 123456789','']){const d=data();d.entities[0].labels.en=value;assert.throws(()=>adaptOntology(d));}
});
test('entity uniqueness ordering count limits and filters are validated',()=>{
 const reversed=data();reversed.entities.reverse();assert.throws(()=>adaptOntology(reversed));
 const duplicate=data();duplicate.entities[1]=duplicate.entities[0];assert.throws(()=>adaptOntology(duplicate));
 for(const changes of [{returned_count:99},{total_count:41},{outcome:'empty'},{truncated:true}])assert.throws(()=>adaptOntology({...data(),...changes}));
});
test('relationship path type distance and target semantics are strict',()=>{
 for(const change of [{path:['nearestMetro']},{distance_km:-1},{distance_km:NaN},{unit:'m'},{method:'walking'}]){
  const d=data();const r=d.entities[0].relationships.find(r=>r.type==='hasProximityObservation');Object.assign(r,change);assert.throws(()=>adaptOntology(d));
 }
 const d=data();const r=d.entities[0].relationships.find(r=>r.type==='nearestMetro');r.target_type='university';r.target_id='university:demo';assert.throws(()=>adaptOntology(d));
});
test('zero-distance and unavailable coordinates remain distinct',()=>{
 const report=adaptOntology(data());assert.ok(report.entities[0].relationships.some(r=>r.distance_km===0));assert.equal(report.entities.find(e=>e.id==='apartment:b').coordinate_status,'unavailable');assert.ok(render().includes('0 km'));
});
test('category and entity selection use the received RDF projection only',()=>{
 const report=adaptOntology(data());const selected=ontologySelection(report,'university',null);
 assert.equal(selected.current.id,'university:demo');assert.equal(selected.entities.length,1);
 assert.equal(ontologySelection(report,'apartment','apartment:unknown').current,null);
});
test('native category/entity change callbacks and related-entity buttons select actual entities',()=>{
 const chosen=[];const tree=OntologyContent({report:adaptOntology(data()),language:'en',onCategory:value=>chosen.push(['category',value]),onSelect:(id,type)=>chosen.push([id,type]),onRelationship:value=>chosen.push(['relationship',value])});
 const controls=elements(tree,'select');assert.equal(controls.length,3);
 controls[0].props.onChange({target:{value:'metro'}});controls[1].props.onChange({target:{value:'apartment:b'}});controls[2].props.onChange({target:{value:'hasValueTier'}});
 const button=elements(tree,'button')[0];assert.equal(button.props.type,'button');button.props.onClick();
 assert.deepEqual(chosen.slice(0,3),[['category','metro'],['apartment:b','apartment'],['relationship','hasValueTier']]);assert.ok(chosen[3][0].includes(':'));
});
test('native keyboard semantics and accessible labels are retained',()=>{
 const html=render();for(const id of ['category','entity','relation']){assert.ok(html.includes(`for="sr-ontology-${id}"`));assert.ok(html.includes(`id="sr-ontology-${id}"`));}
 assert.equal(html.includes('role="combobox"'),false);assert.equal(html.includes('tabindex="-1"'),false);assert.ok(html.includes('type="button"'));assert.ok(html.includes('role="status"'));
 // Real arrow/Enter/Tab behavior belongs to browser verification; native controls
 // deliberately have no custom keyboard interception.
});
test('relationship facts render original labels and truthful distance/uncertainty text',()=>{
 const html=render();assert.ok(html.includes('Invented center A'));assert.ok(html.includes(translations.en.oeDistanceNote));assert.ok(html.includes(translations.en.oeTierWarning));
 assert.equal(html.includes('urn:'),false);assert.equal(html.includes('local:explorer'),false);
});
test('missing relationship and empty catalog states are explicit',()=>{
 assert.ok(render({selected:'apartment:b',relationship:'nearestMetro'}).includes(translations.en.oeNoRelations));
 const report=adaptOntology(data());report.entities=[];assert.ok(render({report}).includes(translations.en.oeEmpty));
});
test('HY EN RU controls warnings and labels have complete translation parity',()=>{
 for(const language of languages){
  const html=render({language});for(const key of ['oeCategory','oeEntity','oeRelationship','oeNoRelations','oeDistanceNote','oeFallback'])assert.ok(translations[language][key]);
  assert.ok(html.includes(translations[language].oeCategory));assert.ok(html.includes(translations[language].oeDistanceNote));
  const keys=Object.keys(translations.hy).filter(k=>k.startsWith('oe'));for(const key of keys)assert.ok(translations[language][key]?.trim());
 }
 assert.equal(ontologyCategories.length,6);assert.equal(ontologyRelations.length,6);
});
test('missing label translations use an explicit original-language fallback',()=>{
 const district=adaptOntology(data()).entities.find(e=>e.id==='district:arabkir');const label=ontologyLabel(district,'en');assert.equal(label.language,'hy');assert.equal(label.fallback,true);
 const html=render({category:'district',selected:district.id});assert.ok(html.includes('lang="hy"'));assert.ok(html.includes(translations.en.oeFallback));
});
test('explorer section always shows synthetic and geographic warnings',()=>{
 for(const language of languages){const html=renderToStaticMarkup(React.createElement(Explorer,{client:{configured:false},language}));assert.ok(html.includes(translations[language].oeSyntheticWarning));assert.ok(html.includes(translations[language].oeGeoWarning));assert.ok(html.includes(translations[language].oeUnavailable));assert.ok(html.includes('disabled=""'));}
});
test('loading then success uses independent controller state',async()=>{
 const pending=deferred(),states=[];const c=createOntologyController(client(()=>pending.promise),s=>states.push(s));const request=c.load();assert.equal(states.at(-1).status,'loading');pending.resolve(json(data()));await request;assert.equal(states.at(-1).status,'success');assert.equal(states.at(-1).report.entities.length,21);
});
test('failure is sanitized and a subsequent reload recovers',async()=>{
 let fail=true;const states=[];const c=createOntologyController(client(async()=>json(fail?{detail:'SECRET'}:data(),fail?503:200)),s=>states.push(s));await c.load();assert.equal(states.at(-1).error,'serviceUnavailable');assert.equal(JSON.stringify(states).includes('SECRET'),false);fail=false;await c.load();assert.equal(states.at(-1).status,'success');
});
test('late response after cancellation or disposal cannot populate the explorer',async()=>{
 for(const method of ['cancel','dispose']){const pending=deferred();const states=[];const c=createOntologyController(client(()=>pending.promise),s=>states.push(s));const request=c.load();c[method]();const count=states.length;pending.resolve(json(data()));await request;assert.equal(states.length,count);assert.equal(states.some(s=>s.status==='success'),false);}
});
test('stale response cannot overwrite a newer ontology load',async()=>{
 const old=deferred();let count=0;const states=[];const c=createOntologyController(client(()=>++count===1?old.promise:Promise.resolve(json(data()))),s=>states.push(s));const first=c.load();await c.load();old.resolve(json({private:'SECRET'}));await first;assert.equal(states.at(-1).status,'success');
});
test('ontology changes and errors do not alter estimate controller state',async()=>{
 const estimateStates=[],ontologyStates=[];const estimate=createEstimateController({estimate:async()=>({marker:'independent'})},s=>estimateStates.push(s));
 const form={district:'Արաբկիր',area_sqm:'60',rooms:'2',floor:'0',total_floors:'9'};await estimate.submit(form);const before=structuredClone(estimateStates);
 const explorer=createOntologyController(client(async()=>json({},503)),s=>ontologyStates.push(s));await explorer.load();assert.equal(ontologyStates.at(-1).status,'error');assert.deepEqual(estimateStates,before);
});
test('changing report language is pure and makes no extra requests',async()=>{
 let calls=0;const report=await client(async()=>{calls++;return json(data());}).ontologyExplore();const before=JSON.stringify(report);
 for(const language of languages)render({report,language,category:'metro',selected:'metro:demo'});
 assert.equal(calls,1);assert.equal(JSON.stringify(report),before);
});
test('explorer uses only scoped responsive CSS and is mounted inside research demo',async()=>{
 const root=await readFile(new URL('../src/components/SyntheticResearch.jsx',import.meta.url),'utf8');const css=await readFile(new URL('../src/research/research.css',import.meta.url),'utf8');
 assert.ok(root.includes('<SyntheticOntologyExplorer client={client} language={language} />'));assert.ok(css.includes('.synthetic-research .sr-ontology-controls'));assert.ok(css.includes('minmax(0,1fr)'));
});

test('actual loading and failure view announces status or alert without raw errors',()=>{
 for(const language of languages){
  const loading=renderToStaticMarkup(React.createElement(OntologyStatus,{state:{status:'loading',error:null},configured:true,language}));
  assert.ok(loading.includes('role="status"'));assert.ok(loading.includes(translations[language].oeLoading));
  const failed=renderToStaticMarkup(React.createElement(OntologyStatus,{state:{status:'error',error:'PRIVATE_SECRET'},configured:true,language}));
  assert.ok(failed.includes('role="alert"'));assert.ok(failed.includes(translations[language].oeError));assert.equal(failed.includes('PRIVATE_SECRET'),false);
 }
});

test('all five controllers share a client without request or dataset interference',async()=>{
 const [{createStatisticsController},{createRiskController},{createCoordinateController}]=await Promise.all([
  import('../src/research/statisticsController.js'),import('../src/research/riskController.js'),import('../src/research/coordinateController.js')]);
 const fixtures=await Promise.all(['statistics','risk','coordinate'].map(async name=>JSON.parse(await readFile(new URL(`./fixtures/synthetic-${name}.json`,import.meta.url),'utf8'))));
 const estimate={input_kind:'synthetic_only',coordinate_based_valuation_supported:false,estimated_monthly_rent_amd:240000.25,currency:'AMD',outcome:'synthetic_research_estimate',model_version:'synthetic-research-1.0.0',feature_schema_version:'1.0.0',selected_model:'linear_regression',training_provenance:{kind:'synthetic_only',generator_version:'1.0.0',seed:42,dataset_sha256:'a'.repeat(64)},uncertainty_available:false,uncertainty_reason:'not_estimated',verified_fair_market_rent:false,missing_features:[]};
 const calls=[];const api=client(async url=>{calls.push(url);return json(url.endsWith('/estimate')?estimate:url.endsWith('/district-statistics')?fixtures[0]:url.endsWith('/risk-indicators')?fixtures[1]:url.endsWith('/coordinate-valuation')?fixtures[2].interior.response:data());});
 const states={};const controllers={estimate:createEstimateController(api,s=>states.estimate=s),statistics:createStatisticsController(api,s=>states.statistics=s),risk:createRiskController(api,s=>states.risk=s),coordinate:createCoordinateController(api,s=>states.coordinate=s),ontology:createOntologyController(api,s=>states.ontology=s)};
 const form={district:'Արաբկիր',area_sqm:'60',rooms:'2',floor:'0',total_floors:'9'};
 await Promise.all([controllers.estimate.submit(form),controllers.statistics.load(),controllers.risk.load(),controllers.coordinate.submit({...form,presetId:'interior'}),controllers.ontology.load()]);
 assert.equal(new Set(calls).size,5);assert.equal(calls.length,5);assert.ok(Object.values(states).every(s=>s.status==='success'));
 const before=structuredClone([states.estimate,states.statistics,states.risk,states.coordinate]);controllers.ontology.cancel();
 assert.deepEqual([states.estimate,states.statistics,states.risk,states.coordinate],before);assert.equal(states.ontology.report,null);
});
