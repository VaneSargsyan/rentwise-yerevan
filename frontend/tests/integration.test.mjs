import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {loadComponent} from './loadComponent.mjs';
import {createResearchClient} from '../src/api/researchClient.js';
import {createEstimateController} from '../src/research/estimateController.js';
import {createStatisticsController} from '../src/research/statisticsController.js';
import {createRiskController} from '../src/research/riskController.js';
import {createCoordinateController} from '../src/research/coordinateController.js';
import {fieldAccessibility,focusFirstInvalid} from '../src/research/formAccessibility.js';
import {translations,languages} from '../src/research/translations.js';
import {coordinatePresets} from '../src/research/coordinatePresets.js';
const fixture=async name=>JSON.parse(await readFile(new URL(`./fixtures/synthetic-${name}.json`,import.meta.url),'utf8'));
const [statistics,risk,coordinate]=await Promise.all(['statistics','risk','coordinate'].map(fixture));
const {default:Page}=await loadComponent(new URL('../src/components/SyntheticResearch.jsx',import.meta.url));
const form={district:'Արաբկիր',area_sqm:'60',rooms:'2',floor:'0',total_floors:'9'};
// Independent invented estimate DTO, not borrowed from either analytics cohort.
const estimate={input_kind:'synthetic_only',coordinate_based_valuation_supported:false,estimated_monthly_rent_amd:240000.25,currency:'AMD',outcome:'synthetic_research_estimate',model_version:'synthetic-research-1.0.0',feature_schema_version:'1.0.0',selected_model:'linear_regression',training_provenance:{kind:'synthetic_only',generator_version:'1.0.0',seed:42,dataset_sha256:'a'.repeat(64)},uncertainty_available:false,uncertainty_reason:'not_estimated',verified_fair_market_rent:false,missing_features:[]};
const json=(data,status=200)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}});
function harness(fetchImpl){
 const client=createResearchClient({configured:true,fetchImpl});const states={};
 const controllers={estimate:createEstimateController(client,s=>states.estimate=s),statistics:createStatisticsController(client,s=>states.statistics=s),risk:createRiskController(client,s=>states.risk=s),coordinate:createCoordinateController(client,s=>states.coordinate=s)};
 return {client,states,controllers};
}
const coordinateForm=id=>({presetId:id,area_sqm:'60',rooms:'2',floor:'0',total_floors:'9'});
function response(url){return url.endsWith('/estimate')?estimate:url.endsWith('/district-statistics')?statistics:url.endsWith('/risk-indicators')?risk:coordinate.interior.response;}
async function loadAll(c){await Promise.all([c.estimate.submit(form),c.statistics.load(),c.risk.load(),c.coordinate.submit(coordinateForm('interior'))]);}

test('whole research page has unique IDs, named forms, labels and valid accessibility references',()=>{
 const html=renderToStaticMarkup(React.createElement(Page,{client:{configured:true}}));
 const ids=[...html.matchAll(/\sid="([^"]+)"/g)].map(m=>m[1]);assert.equal(new Set(ids).size,ids.length);
 for(const match of html.matchAll(/(?:aria-labelledby|aria-describedby|for)="([^"]+)"/g))for(const id of match[1].split(' '))assert.ok(ids.includes(id),id);
 assert.equal((html.match(/<h1>/g)||[]).length,1);assert.equal((html.match(/<form /g)||[]).length,2);
 assert.ok(html.includes('href="#sr-main"'));assert.ok(html.includes('tabindex="-1"'));
 for(const tag of html.matchAll(/<(?:input|select)\b[^>]*\bid="([^"]+)"/g))assert.ok(html.includes(`for="${tag[1]}"`));
 assert.equal(html.includes('<img'),false);assert.equal(html.includes('<iframe'),false);
});
test('all four independent controllers share the strict client without mixing datasets or routes',async()=>{
 const calls=[];const h=harness(async(url,options)=>{calls.push([url,options]);return json(response(url));});await loadAll(h.controllers);
 assert.equal(calls.length,4);assert.equal(new Set(calls.map(([url])=>url)).size,4);
 for(const state of Object.values(h.states))assert.equal(state.status,'success');
 assert.equal(h.states.estimate.result.estimated_monthly_rent_amd,240000.25);
 assert.notDeepEqual(h.states.statistics.report,h.states.risk.report);assert.notDeepEqual(h.states.estimate.result,h.states.coordinate.result);
 for(const [url,options] of calls){assert.ok(url.startsWith('/api/research/synthetic/'));assert.equal(options.credentials,'omit');assert.equal(options.redirect,'error');assert.equal(options.cache,'no-store');}
});
test('one malformed panel fails closed and recovers without disturbing three successful panels',async()=>{
 let broken=true;const h=harness(async url=>json(url.endsWith('/risk-indicators')&&broken?{private_contact:'DO_NOT_RENDER'}:response(url)));await loadAll(h.controllers);
 assert.equal(h.states.risk.status,'error');assert.equal(JSON.stringify(h.states).includes('DO_NOT_RENDER'),false);
 const before=[h.states.estimate,h.states.statistics,h.states.coordinate];broken=false;await h.controllers.risk.load();assert.equal(h.states.risk.status,'success');
 assert.deepEqual([h.states.estimate,h.states.statistics,h.states.coordinate],before);
});
test('editing or cancelling a panel cannot clear other panel reports',async()=>{
 const h=harness(async url=>json(response(url)));await loadAll(h.controllers);
 const retained=[h.states.statistics,h.states.risk,h.states.coordinate];h.controllers.estimate.cancel();assert.equal(h.states.estimate.result,null);
 assert.deepEqual([h.states.statistics,h.states.risk,h.states.coordinate],retained);
});
test('unmount cancellation blocks late publications independently across all four endpoints',async()=>{
 const pending=[];const h=harness((url,options)=>new Promise(resolve=>pending.push({url,options,resolve})));
 const loading=loadAll(h.controllers);assert.equal(pending.length,4);
 Object.values(h.controllers).forEach(c=>c.dispose());const before=JSON.stringify(h.states);
 pending.forEach(p=>{assert.equal(p.options.signal.aborted,true);p.resolve(json(response(p.url)));});await loading;assert.equal(JSON.stringify(h.states),before);
});
for(const preset of coordinatePresets)test(`curated ${preset.id} crosses the actual request/response adapters without other-panel requests`,async()=>{
 const calls=[];const h=harness(async(url,options)=>{calls.push(url);assert.deepEqual(JSON.parse(options.body),coordinate[preset.id].request);return json(coordinate[preset.id].response);});
 await h.controllers.coordinate.submit(coordinateForm(preset.id));assert.equal(h.states.coordinate.status,'success');assert.equal(calls.length,1);assert.ok(calls[0].endsWith('/coordinate-valuation'));assert.equal(h.states.estimate,undefined);
});
test('validation associates only invalid controls with errors and preserves optional hints',()=>{
 const error={code:'validation',fields:['floor','total_floors']};assert.deepEqual(fieldAccessibility(error,'floor','hint','error'),{'aria-invalid':true,'aria-describedby':'hint error'});
 assert.deepEqual(fieldAccessibility(error,'rooms','hint','error'),{'aria-invalid':undefined,'aria-describedby':'hint'});
 assert.equal(fieldAccessibility(null,'floor',null,'error')['aria-invalid'],undefined);
});
test('validation focus chooses the first available supported control and never resolves arbitrary input',()=>{
 const focused=[],resolved=[];const resolver=field=>{resolved.push(field);return field==='floor'?{focus:()=>focused.push(field)}:null;};
 assert.equal(focusFirstInvalid({code:'validation',fields:['private','rooms','floor']},resolver),'floor');assert.deepEqual(resolved,['rooms','floor']);assert.deepEqual(focused,['floor']);
 assert.equal(focusFirstInvalid({code:'network',fields:['floor']},resolver),null);
});
test('new messages retain translation parity and explain floor consistency in every language',()=>{
 for(const language of languages){for(const key of ['skipToMain','requiredLabel','requestFailedState','selectionAnnouncement'])assert.ok(translations[language][key]?.length>0);assert.ok(translations[language].cvValidation.length>translations[language].requiredLabel.length);}
});
test('scoped CSS supplies reflow, wrapping, keyboard skip access and 44px touch targets',async()=>{
 const css=await readFile(new URL('../src/research/research.css',import.meta.url),'utf8');
 for(const token of ['minmax(0, 1fr)','min-width: 0','overflow-wrap: anywhere','min-height: 44px','.sr-skip:focus','outline: 3px'])assert.ok(css.includes(token),token);
 assert.equal(css.includes('overflow-x: hidden'),false);
 for(const breakpoint of [480,560,800,900])assert.ok(css.includes(`@media (max-width: ${breakpoint}px)`));
});
test('control boundaries and primary text/focus colors meet computed contrast targets',async()=>{
 const css=await readFile(new URL('../src/research/research.css',import.meta.url),'utf8');
 for(const color of ['536a64','f3f6f5','155e4c','ffffff','6d8b7d','fcfdfc','26846e'])assert.ok(css.includes('#'+color)||color==='ffffff'&&css.includes('#fff'));
 const luminance=hex=>{const c=hex.match(/../g).map(v=>parseInt(v,16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return c[0]*.2126+c[1]*.7152+c[2]*.0722;};
 const ratio=(a,b)=>{const x=luminance(a),y=luminance(b);return(Math.max(x,y)+.05)/(Math.min(x,y)+.05);};
 assert.ok(ratio('536a64','f3f6f5')>=4.5);assert.ok(ratio('155e4c','ffffff')>=4.5);assert.ok(ratio('6d8b7d','fcfdfc')>=3);assert.ok(ratio('26846e','ffffff')>=3);
});

// Server rendering verifies translated views with the same reports/selection.
// Actual mounted language-button behavior remains on the manual browser checklist.
test('four localized report views retain their data and selections without issuing new requests',async()=>{
 const [{EstimateResult},{StatisticsContent},{RiskContent},{CoordinateResult}]=await Promise.all(['SyntheticResearch','SyntheticDistrictStatistics','SyntheticRiskIndicators','SyntheticCoordinateValuation'].map(name=>loadComponent(new URL(`../src/components/${name}.jsx`,import.meta.url))));
 let calls=0;const h=harness(async url=>{calls++;return json(response(url));});await loadAll(h.controllers);const before=JSON.stringify(h.states);
 for(const language of languages){
  const parts=[React.createElement(EstimateResult,{result:h.states.estimate.result,language}),React.createElement(StatisticsContent,{report:h.states.statistics.report,language,selectedDistrict:'Արաբկիր'}),React.createElement(RiskContent,{report:h.states.risk.report,language}),React.createElement(CoordinateResult,{report:h.states.coordinate.result,language})];
  for(const part of parts){const html=renderToStaticMarkup(part);assert.ok(html.length>100);assert.equal(html.includes('undefined'),false);assert.equal(html.includes('a'.repeat(64)),false);}
 }
 assert.equal(calls,4);assert.equal(JSON.stringify(h.states),before);
});
