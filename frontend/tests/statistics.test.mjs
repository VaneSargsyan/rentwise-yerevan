import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {loadComponent} from './loadComponent.mjs';
import {adaptStatistics} from '../src/api/statisticsAdapter.js';
import {createResearchClient,ResearchError,STATISTICS_ENDPOINT} from '../src/api/researchClient.js';
import {createStatisticsController} from '../src/research/statisticsController.js';
import {translations,districts,languages,locales} from '../src/research/translations.js';
const original=JSON.parse(await readFile(new URL('./fixtures/synthetic-statistics.json',import.meta.url),'utf8'));
const fixture=()=>structuredClone(original);
const {default:SyntheticDistrictStatistics,StatisticsContent}=await loadComponent(new URL('../src/components/SyntheticDistrictStatistics.jsx',import.meta.url));
const api=fetchImpl=>createResearchClient({configured:true,fetchImpl});
const response=(data,status=200)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}});
const render=(data=fixture(),props={})=>renderToStaticMarkup(React.createElement(StatisticsContent,{report:adaptStatistics(data),...props}));
const deferred=()=>{let resolve,reject;const promise=new Promise((yes,no)=>{resolve=yes;reject=no;});return{promise,resolve,reject};};
function empty(){const r=fixture();r.input_count=0;r.included_count=0;r.excluded_count=0;r.outcome='empty';r.city.count=0;for(const p of [r.city,...r.districts]){if('district'in p){p.count=0;p.relative_rent_per_sqm_index=null;p.reason_codes=['no_records'];}for(const k of ['monthly_rent_amd','monthly_rent_per_sqm_amd'])for(const f of Object.keys(p[k]))p[k][f]=null;}return r;}

test('GET statistics uses exact relative endpoint, no body, credentials or redirects',async()=>{
 const calls=[];const report=await api(async(...args)=>{calls.push(args);return response(fixture());}).districtStatistics();
 assert.equal(report.includedCount,6);assert.equal(calls.length,1);const[url,options]=calls[0];assert.equal(url,'/api/research/synthetic/district-statistics');assert.equal(url,STATISTICS_ENDPOINT);assert.equal(options.method,'GET');assert.equal(options.body,undefined);assert.equal(options.credentials,'omit');assert.equal(options.mode,'same-origin');assert.equal(options.redirect,'error');
});
test('adapter returns only safe display data and never mutates response',()=>{
 const r=fixture(),before=structuredClone(r),view=adaptStatistics(r);assert.deepEqual(r,before);assert.equal(view.kind,'synthetic_statistics');assert.equal(view.standardDeviationDdof,1);
 const text=JSON.stringify(view);for(const token of ['synthetic-build-001','synthetic-run-001','authorization_id','ingestion_run_id','snapshot','pandas_version'])assert.equal(text.includes(token),false);
});
test('all twelve districts have complete translated names and appear in selector/chart',()=>{
 for(const language of languages){const html=render(fixture(),{language});for(const names of districts)assert.ok(html.includes(names[languages.indexOf(language)]));assert.equal((html.match(/<option /g)||[]).length,12);assert.ok(html.includes(new Intl.NumberFormat(locales[language],{maximumFractionDigits:2}).format(200000)));}
});
test('monthly rent, price per sqm, standard deviation and index display exact server metrics',()=>{
 const html=render(fixture(),{language:'en'});for(const value of ['200,000','100,000','3,000','75'])assert.ok(html.includes(value),value);assert.ok(html.includes('AMD/m²'));assert.ok(html.includes(translations.en.statsMedianSqm));assert.ok(html.includes(translations.en.statsStdRent));
 const row=adaptStatistics(fixture()).districts.find(r=>r.id==='Արաբկիր');assert.equal(row.index,75);assert.equal(row.rentPerSqm.median,3000);assert.equal(row.monthlyRent.sample_stddev,100000);
});
test('index explanation states citywide fixture baseline 100 and chart has baseline marker',()=>{
 const html=render(fixture(),{language:'en'});assert.ok(html.includes(translations.en.statsIndexExplanation));assert.ok(html.includes('Baseline: 100')||html.includes(translations.en.statsBaseline));assert.ok(html.includes('left:80%'));assert.ok(html.includes('width:60%'));assert.ok(html.includes('width:100%'));assert.ok(html.includes(translations.en.statsChartDescription));assert.ok(html.includes('ddof = 1'));
});
test('null metrics are unavailable, not formatted as zero',()=>{
 const html=render(fixture(),{language:'en',selectedDistrict:'Ավան'});assert.ok(html.includes(translations.en.statsNoRecords));assert.ok(html.includes(translations.en.statsMissingMetric));assert.equal(html.includes('>0<span> AMD</span>'),false);
});
test('genuine zero sample dispersion stays zero',()=>{
 const r=fixture();r.districts.find(x=>x.district==='Արաբկիր').monthly_rent_amd.sample_stddev=0;
 assert.ok(render(r,{language:'en'}).includes('0<span> AMD</span>'));
});
test('small sample withholds index and standard deviation with explicit explanation',()=>{
 const r=empty();r.input_count=r.included_count=r.city.count=1;r.outcome='ready_for_synthetic_descriptive_research';
 const row=r.districts.find(x=>x.district==='Արաբկիր');row.count=1;row.reason_codes=['insufficient_records_for_index','insufficient_city_records_for_index'];
 for(const p of [row,r.city])for(const key of ['monthly_rent_amd','monthly_rent_per_sqm_amd'])p[key]={mean:3000,median:3000,minimum:3000,maximum:3000,sample_stddev:null};
 const html=render(r,{language:'en'});assert.ok(html.includes(translations.en.statsInsufficientDistrict));assert.ok(html.includes(translations.en.statsInsufficientCity));assert.equal(adaptStatistics(r).districts.find(x=>x.id==='Արաբկիր').index,null);
});
test('empty dataset with twelve empty districts renders safely',()=>{
 const html=render(empty(),{language:'en'});assert.ok(html.includes(translations.en.statsEmpty));assert.equal((html.match(/<option /g)||[]).length,12);
});
test('empty dataset with no district rows renders without invented coverage',()=>{
 const r=empty();r.districts=[];assert.ok(render(r,{language:'en'}).includes(translations.en.statsEmpty));assert.equal(render(r).includes('<option'),false);
});
test('malformed, real-data, unsafe and legacy responses are rejected',()=>{
 for(const value of [null,[],{},'secret',{districts:[]},fixture()|0])assert.throws(()=>adaptStatistics(value));
 for(const patch of [{input_kind:'real'},{real_data_authorized:true},{coordinate_based_valuation_supported:true},{statistics_version:2},{included_count:9},{outcome:'empty'},{private_contact:'secret'}])assert.throws(()=>adaptStatistics({...fixture(),...patch}));
});
test('unknown, duplicate or incomplete district identities fail closed',()=>{
 for(const kind of ['unknown','duplicate','partial']){const r=fixture();if(kind==='unknown')r.districts[0].district='unknown';if(kind==='duplicate')r.districts[0]=r.districts[1];if(kind==='partial')r.districts.pop();assert.throws(()=>adaptStatistics(r));}
});
test('nonfinite/string/negative metrics and invalid small-sample standard deviations fail closed',()=>{
 for(const value of [Infinity,NaN,'200000',-1,true]){const r=fixture();r.districts.find(x=>x.district==='Արաբկիր').monthly_rent_amd.mean=value;assert.throws(()=>adaptStatistics(r));}
 const r=empty();r.districts[0].monthly_rent_amd.sample_stddev=0;assert.throws(()=>adaptStatistics(r));
});
test('populated statistics cannot omit valid metrics or masquerade as a published index',()=>{
 for(const field of ['mean','median','sample_stddev','relative_rent_per_sqm_index']){
  const r=fixture(), row=r.districts.find(item=>item.count>=3);
  if(field in row)row[field]=null;else row.monthly_rent_amd[field]=null;
  assert.throws(()=>adaptStatistics(r),/invalid_statistics_contract/);
 }
 assert.throws(()=>adaptStatistics({data_status:'published_market_index',source:'WSE.AM',districts:[]}),/invalid_statistics_contract/);
});
test('incompatible formulas, baseline, ddof, hashes and reason codes are rejected',()=>{
 for(const kind of ['formula','baseline','ddof','hash','reason']){const r=fixture();if(kind==='formula')r.index_definition.formula='private-secret';if(kind==='baseline')r.index_definition.city_base=50;if(kind==='ddof')r.reproducibility.standard_deviation_ddof=0;if(kind==='hash')r.reproducibility.dataset_sha256='wrong';if(kind==='reason')r.districts[0].reason_codes=['private-secret'];assert.throws(()=>adaptStatistics(r));}
});
test('network, 422, 503 and other HTTP failures map to sanitized categories',async()=>{
 for(const[status,code]of[[422,'invalidRequest'],[503,'serviceUnavailable'],[500,'server']])await assert.rejects(api(async()=>response({secret:'private'},status)).districtStatistics(),e=>e.code===code&&!e.message.includes('private'));
 await assert.rejects(api(async()=>{throw new Error('private');}).districtStatistics(),{code:'network'});
});
test('malformed JSON and HTML cannot become statistics',async()=>{
 await assert.rejects(api(async()=>new Response('<html/>')).districtStatistics(),{code:'invalidResponse'});
 await assert.rejects(api(async()=>response({secret:'private'})).districtStatistics(),{code:'invalidResponse'});
});
test('missing transport never fetches or falls back to legacy',async()=>{
 let calls=0;await assert.rejects(createResearchClient({configured:false,fetchImpl:async()=>{calls++;}}).districtStatistics(),{code:'unavailable'});assert.equal(calls,0);
});
test('request cancellation forwards AbortSignal and ignores late success',async()=>{
 const wait=deferred();let signal;const c=new AbortController();const request=api(async(_,options)=>{signal=options.signal;return wait.promise;}).districtStatistics({signal:c.signal});c.abort();wait.resolve(response(fixture()));await assert.rejects(request,{name:'AbortError'});assert.equal(signal,c.signal);
});
test('statistics controller loading and successful publication',async()=>{
 const states=[];const report=adaptStatistics(fixture());await createStatisticsController({districtStatistics:async()=>report},s=>states.push(s)).load();assert.ok(states.some(s=>s.status==='loading'));assert.equal(states.at(-1).report,report);
});
test('stale statistics success cannot replace refreshed data',async()=>{
 const old=deferred(),recent=deferred();let calls=0;const states=[];const c=createStatisticsController({districtStatistics:()=>++calls===1?old.promise:recent.promise},s=>states.push(s));
 const first=c.load(),second=c.load();recent.resolve({revision:'new'});await second;old.resolve({revision:'old'});await first;assert.equal(states.at(-1).report.revision,'new');
});
test('stale errors and disposed requests cannot publish',async()=>{
 const old=deferred();let calls=0;const states=[];const c=createStatisticsController({districtStatistics:()=>++calls===1?old.promise:Promise.resolve({revision:'new'})},s=>states.push(s));const first=c.load();await c.load();old.reject(new ResearchError('network'));await first;assert.equal(states.at(-1).status,'success');c.dispose();const n=states.length;await c.load();assert.equal(states.length,n);
});
test('explicit cancellation and unmount abort without late data',async()=>{
 for(const action of ['cancel','dispose']){const wait=deferred(),states=[];let signal;const c=createStatisticsController({districtStatistics:options=>{signal=options.signal;return wait.promise;}},s=>states.push(s));const request=c.load();c[action]();const n=states.length;wait.resolve({secret:'old'});await request;assert.equal(signal.aborted,true);assert.equal(states.length,n);}
});
test('statistics error is controlled and clears prior data',async()=>{
 const states=[];const c=createStatisticsController({districtStatistics:async()=>{throw new Error('private-secret');}},s=>states.push(s));await c.load();assert.equal(states.at(-1).error,'server');assert.equal(states.at(-1).report,null);assert.equal(JSON.stringify(states).includes('private'),false);
});
test('translation parity and localized synthetic fixture separation remain explicit',()=>{
 const keys=Object.keys(translations.hy).sort();for(const lang of languages){assert.deepEqual(Object.keys(translations[lang]).sort(),keys);for(const value of Object.values(translations[lang]))assert.ok(value.trim());const html=renderToStaticMarkup(React.createElement(SyntheticDistrictStatistics,{client:{configured:false},language:lang}));assert.ok(html.includes(translations[lang].statsWarning));assert.ok(html.includes(translations[lang].statsUnavailable));}
});
test('district detail selection is independent of the estimation form',()=>{
 const html=render(fixture(),{language:'en',selectedDistrict:'Կենտրոն'});assert.ok(html.includes('300,000'));assert.ok(html.includes('125'));assert.equal(html.includes('sr-district"'),false);assert.equal(html.includes('<form'),false);
});
test('component never imports a legacy panel, map, font or estimate mutation',async()=>{
 const source=await readFile(new URL('../src/components/SyntheticDistrictStatistics.jsx',import.meta.url),'utf8');for(const token of ['ApartmentMap','PriceIndex','setForm','setPrediction','fetch(','googleapis','openstreetmap','https://'])assert.equal(source.includes(token),false,token);
});
