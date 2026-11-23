import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {loadComponent} from './loadComponent.mjs';
import {adaptRisk} from '../src/api/riskAdapter.js';
import {createResearchClient,ResearchError,RISK_ENDPOINT} from '../src/api/researchClient.js';
import {createRiskController} from '../src/research/riskController.js';
import {signalCatalog,riskOutcomes} from '../src/research/riskVocabulary.js';
import {translations,languages,locales} from '../src/research/translations.js';
const original=JSON.parse(await readFile(new URL('./fixtures/synthetic-risk.json',import.meta.url),'utf8'));
const fixture=()=>structuredClone(original);
const {default:SyntheticRiskIndicators,RiskContent,SignalEvidence}=await loadComponent(new URL('../src/components/SyntheticRiskIndicators.jsx',import.meta.url));
const api=fetchImpl=>createResearchClient({configured:true,fetchImpl});
const response=(data,status=200)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}});
const render=(data=fixture(),props={})=>renderToStaticMarkup(React.createElement(RiskContent,{report:adaptRisk(data),...props}));
const deferred=()=>{let resolve,reject;const promise=new Promise((yes,no)=>{resolve=yes;reject=no;});return{promise,resolve,reject};};
function empty(){const r=fixture();r.results=[];for(const k of ['input_count','candidate_input_count','result_count','reference_eligible_count'])r[k]=0;for(const k of riskOutcomes)r.outcome_counts[k]=0;return r;}

test('risk GET is a fixed collection URL with no body or query parameters',async()=>{
 const calls=[];const r=await api(async(...args)=>{calls.push(args);return response(fixture());}).riskIndicators({listingId:'private',district:'secret'});
 assert.equal(r.examples.length,10);assert.equal(calls.length,1);const[url,options]=calls[0];assert.equal(url,RISK_ENDPOINT);assert.equal(url,'/api/research/synthetic/risk-indicators');assert.equal(options.method,'GET');assert.equal(options.body,undefined);assert.equal(options.credentials,'omit');assert.equal(options.redirect,'error');assert.equal(options.mode,'same-origin');
});
test('actual synthetic fixture adapts without mutation or fabricated aggregate scores',()=>{
 const r=fixture(),before=structuredClone(r),view=adaptRisk(r);assert.deepEqual(r,before);assert.deepEqual(view.counts,{no_detected_indicators:6,review_recommended:2,insufficient_evidence:1,invalid_input:1});assert.equal(view.rules.minimum_peers,5);assert.equal(view.rules.score_threshold,3.5);assert.equal(view.aggregate_score,undefined);assert.equal(view.probability,undefined);
});
test('adapter removes all backend identifiers, hashes, provenance and coordinates',()=>{
 const text=JSON.stringify(adaptRisk(fixture()));for(const token of ['synthetic-observation-','synthetic-build-','synthetic-run-','synthetic:','authorization_id','source_id','ingestion_run_id','dataset_sha256','fx_source','latitude','longitude'])assert.equal(text.includes(token),false,token);
 assert.equal(adaptRisk(fixture()).examples[0].example,1);
});
test('recorded original amount is displayed without reconstructing monthly AMD rent',()=>{
 const r=adaptRisk(fixture()),high=r.examples.find(row=>row.comparison?.classification==='unusually_high');assert.deepEqual(high.originalAmount,{amount:600000,currency:'AMD'});
 const html=render(fixture(),{language:'en',selectedExample:high.example});assert.ok(html.includes(translations.en.riOriginalAmount));assert.ok(html.includes('600,000'));assert.ok(html.includes('12,000'));
});
test('all supported signal categories and effects have human explanations in three languages',()=>{
 for(const lang of languages)for(const entry of Object.values(signalCatalog)){assert.ok(translations[lang][entry.title]);assert.ok(translations[lang][entry.explanation]);}
 const r=adaptRisk(fixture());assert.equal(r.examples.find(x=>x.outcome==='invalid_input').signals[0].category,'data_quality');assert.equal(r.examples.find(x=>x.outcome==='insufficient_evidence').signals[0].category,'evidence_gap');assert.equal(r.examples.find(x=>x.outcome==='review_recommended').signals[0].category,'statistical_price_anomaly');
});
test('high and low indicators preserve server MAD evidence and never use percentages',()=>{
 const view=adaptRisk(fixture());for(const classification of ['unusually_high','unusually_low']){const row=view.examples.find(x=>x.comparison?.classification===classification);const html=render(fixture(),{language:'en',selectedExample:row.example});assert.ok(html.includes(classification==='unusually_high'?translations.en.riHigh:translations.en.riLow));assert.ok(html.includes('1.4826'));assert.ok(html.includes('3.5'));assert.ok(html.includes('AMD/m²'));assert.ok(html.includes(new Intl.NumberFormat('en-US',{maximumFractionDigits:6}).format(row.comparison.score)));assert.equal(html.includes('%'),false);}
});
test('comparison medians, peer counts and thresholds come from the returned row',()=>{
 const r=adaptRisk(fixture()).examples.find(x=>x.comparison?.classification==='unusually_high');assert.equal(r.comparison.reference_sample_size,7);assert.equal(r.comparison.reference_median_amd_per_sqm,4000);assert.equal(r.comparison.reference_mad_amd_per_sqm,200);assert.equal(r.comparison.lower_threshold_amd_per_sqm,2962.18);assert.equal(r.comparison.upper_threshold_amd_per_sqm,5037.82);
});
test('no detected indicators does not claim authenticity or safety',()=>{
 const html=render(fixture(),{language:'en',selectedExample:1});assert.ok(html.includes(translations.en.riNone));assert.ok(html.includes(translations.en.riNoSignals));assert.equal(html.includes('sr-risk-signal sr-risk-effect-review'),false);
});
test('insufficient evidence stays explicit without fabricated peer statistics',()=>{
 const row=adaptRisk(fixture()).examples.find(x=>x.outcome==='insufficient_evidence');const html=render(fixture(),{language:'en',selectedExample:row.example});assert.ok(html.includes(translations.en.riInsufficientPeers));assert.ok(html.includes(translations.en.riEvidenceUnavailable));assert.equal(row.comparison.reference_sample_size,0);assert.equal(row.comparison.reference_median_amd_per_sqm,null);assert.equal(row.comparison.score,null);
});
test('invalid area is a data-quality issue, not a price anomaly or accusation',()=>{
 const row=adaptRisk(fixture()).examples.find(x=>x.outcome==='invalid_input'),html=render(fixture(),{language:'en',selectedExample:row.example});assert.ok(html.includes(translations.en.riDataQuality));assert.ok(html.includes(translations.en.riInvalidExplanation));assert.ok(html.includes('0 m²'));assert.equal(row.comparison,null);assert.equal(html.includes('sr-risk-effect-review'),false);assert.equal(/fraudulent|predatory|suspicious landlord/i.test(html),false);
});
test('empty risk collection has a clear empty state, not a fabricated example',()=>{
 const html=render(empty(),{language:'en'});assert.ok(html.includes(translations.en.riEmpty));assert.equal(html.includes('<option'),false);assert.equal(adaptRisk(empty()).examples.length,0);
});
test('malformed response shapes and unknown private fields fail closed',()=>{
 for(const value of [null,[],{},'secret',{results:[]}])assert.throws(()=>adaptRisk(value));
 for(const patch of [{input_kind:'real'},{real_data_authorized:true},{coordinate_based_valuation_supported:true},{private_owner:'secret'},{report_sha256:'invalid'},{result_count:100}])assert.throws(()=>adaptRisk({...fixture(),...patch}));
});
test('unknown signal codes and invented categories or severities are rejected',()=>{
 for(const kind of ['code','category','effect']){const r=fixture(),row=r.results.find(x=>x.signals.length>0);row.signals[0][kind]='fraudulent-private-secret';assert.throws(()=>adaptRisk(r));}
});
test('nonfinite or string evidence and arbitrary raw text cannot reach UI',()=>{
 for(const value of [NaN,Infinity,'private-secret']){const r=fixture();r.results.find(x=>x.outcome==='review_recommended').signals[0].evidence.score=value;assert.throws(()=>adaptRisk(r));}
 const r=fixture();r.results.find(x=>x.signals.length>0).signals[0].evidence.owner_phone='private-secret';assert.throws(()=>adaptRisk(r));
});
test('aggregate fraud scores and claims of assessed fraud are rejected',()=>{
 for(const patch of [{aggregate_score:true},{fraud_related_evidence_assessed:true},{quality_policy_version:2}]){const r=fixture();Object.assign(r.rules_semantics,patch);assert.throws(()=>adaptRisk(r));}
});
test('summary counts, signal reason codes and review outcomes must agree',()=>{
 for(const kind of ['counts','outcome','reason']){const r=fixture();if(kind==='counts')r.outcome_counts.review_recommended=99;else if(kind==='outcome')r.results[0].outcome='review_recommended';else r.results.find(x=>x.signals.length>0).reason_codes=[];assert.throws(()=>adaptRisk(r));}
});
test('high or low comparison cannot silently lose its matching indicator',()=>{
 const r=fixture(),row=r.results.find(x=>x.price_comparison?.classification==='unusually_high');row.signals=[];row.reason_codes=[];row.outcome='no_detected_indicators';r.outcome_counts.no_detected_indicators++;r.outcome_counts.review_recommended--;assert.throws(()=>adaptRisk(r));
});
test('cross-run, cross-authorization or duplicate observation identities are rejected',()=>{
 for(const kind of ['run','authorization','duplicate']){const r=fixture();if(kind==='run')r.results[0].ingestion_run_id='synthetic-other-run';if(kind==='authorization')r.results[0].authorization_id='synthetic-other-authorization';if(kind==='duplicate')r.results[1].observation_id=r.results[0].observation_id;assert.throws(()=>adaptRisk(r));}
});
test('unsupported scope and insufficient-peer classified comparisons fail closed',()=>{
 for(const kind of ['scope','peers']){const r=fixture(),row=r.results.find(x=>x.outcome==='review_recommended');if(kind==='scope')row.price_comparison.comparison_scope='citywide';else row.price_comparison.reference_sample_size=1;assert.throws(()=>adaptRisk(r));}
});
test('422, 503, generic HTTP and network errors are sanitized',async()=>{
 for(const[status,code]of[[422,'invalidRequest'],[503,'serviceUnavailable'],[500,'server']])await assert.rejects(api(async()=>response({detail:'private-secret'},status)).riskIndicators(),e=>e.code===code&&!e.message.includes('private'));
 await assert.rejects(api(async()=>{throw new Error('private-secret');}).riskIndicators(),{code:'network'});
});
test('malformed JSON, HTML and invalid shape cannot be shown as risk reports',async()=>{
 for(const res of [new Response('{',{headers:{'Content-Type':'application/json'}}),new Response('<html>legacy</html>'),response({secret:'private'})])await assert.rejects(api(async()=>res).riskIndicators(),{code:'invalidResponse'});
});
test('unconfigured transport sends no request and never falls back',async()=>{
 let called=false;await assert.rejects(createResearchClient({configured:false,fetchImpl:async()=>{called=true;}}).riskIndicators(),{code:'unavailable'});assert.equal(called,false);
});
test('risk AbortSignal is forwarded and late response is discarded',async()=>{
 const wait=deferred(),controller=new AbortController();let signal;const request=api(async(_,options)=>{signal=options.signal;return wait.promise;}).riskIndicators({signal:controller.signal});controller.abort();wait.resolve(response(fixture()));await assert.rejects(request,{name:'AbortError'});assert.equal(signal,controller.signal);
});
test('risk lifecycle uses only the risk endpoint, publishes loading and success',async()=>{
 const states=[],report=adaptRisk(fixture());let calls=0;const c=createRiskController({riskIndicators:async()=>{calls++;return report;},districtStatistics:()=>{throw new Error('wrong dataset');},estimate:()=>{throw new Error('wrong form');}},s=>states.push(s));await c.load();assert.equal(calls,1);assert.ok(states.some(s=>s.status==='loading'));assert.equal(states.at(-1).report,report);
});
test('stale risk success cannot replace a newer refresh',async()=>{
 const old=deferred(),recent=deferred(),states=[];let calls=0;const c=createRiskController({riskIndicators:()=>++calls===1?old.promise:recent.promise},s=>states.push(s));const first=c.load(),second=c.load();recent.resolve({revision:'new'});await second;old.resolve({revision:'old'});await first;assert.equal(states.at(-1).report.revision,'new');
});
test('stale risk error and disposed controller do not replace current data',async()=>{
 const old=deferred(),states=[];let calls=0;const c=createRiskController({riskIndicators:()=>++calls===1?old.promise:Promise.resolve({revision:'new'})},s=>states.push(s));const first=c.load();await c.load();old.reject(new ResearchError('network'));await first;assert.equal(states.at(-1).status,'success');c.dispose();const n=states.length;await c.load();assert.equal(states.length,n);
});
test('cancel and unmount abort risk requests without late updates',async()=>{
 for(const action of ['cancel','dispose']){const wait=deferred(),states=[];let signal;const c=createRiskController({riskIndicators:options=>{signal=options.signal;return wait.promise;}},s=>states.push(s));const request=c.load();c[action]();const n=states.length;wait.resolve({secret:'old'});await request;assert.equal(signal.aborted,true);assert.equal(states.length,n);}
});
test('unexpected risk controller errors cannot expose raw backend text',async()=>{
 const states=[];await createRiskController({riskIndicators:async()=>{throw new Error('private-secret');}},s=>states.push(s)).load();assert.equal(states.at(-1).error,'server');assert.equal(JSON.stringify(states).includes('private-secret'),false);
});
test('HY/EN/RU parity includes every explanation, notice and accessibility label',()=>{
 for(const language of languages){assert.deepEqual(Object.keys(translations[language]).sort(),Object.keys(translations.hy).sort());for(const value of Object.values(translations[language]))assert.ok(value.trim());const html=renderToStaticMarkup(React.createElement(SyntheticRiskIndicators,{client:{configured:false},language}));assert.ok(html.includes(translations[language].riWarning));assert.ok(html.includes(translations[language].riDisclaimer));assert.ok(html.includes(translations[language].riUnavailable));}
});
test('numeric risk evidence uses the selected locale without percentages',()=>{
 const view=adaptRisk(fixture()),row=view.examples.find(x=>x.comparison?.classification==='unusually_high');for(const language of languages){const html=render(fixture(),{language,selectedExample:row.example});const formatted=new Intl.NumberFormat(locales[language],{maximumFractionDigits:6}).format(600000);assert.ok(html.includes(formatted));assert.ok(html.includes(translations[language].riScore));assert.equal(html.includes('%'),false);}
});
test('missing currency evidence stays unavailable, no normalized rent is fabricated',()=>{
 const r=fixture();r.results[0].currency_provenance=null;assert.equal(adaptRisk(r).examples[0].originalAmount,null);assert.ok(render(r,{language:'en',selectedExample:1}).includes(translations.en.riNoAmount));
});
test('supporting fields are translated and private geographic coordinates are removed',()=>{
 const signal={code:'missing_floor_evidence',category:'data_quality',effect:'missing',evidence:{fields:['floor','total_floors']}};
 const html=renderToStaticMarkup(React.createElement(SignalEvidence,{signal,language:'en'}));assert.ok(html.includes(translations.en.floor));assert.ok(html.includes(translations.en.total_floors));assert.equal(html.includes('total_floors'),false);
});
test('panel contains no fraud accusation, private ID or cross-dataset request',async()=>{
 const html=render(fixture(),{language:'en'});assert.equal(/fraudulent|predatory|suspicious landlord|confidence score/i.test(html),false);
 for(const token of ['synthetic-observation','synthetic-build','synthetic-run','synthetic:7','fx_source'])assert.equal(html.includes(token),false,token);
 const source=await readFile(new URL('../src/components/SyntheticRiskIndicators.jsx',import.meta.url),'utf8');for(const token of ['setForm','setPrediction','ApartmentMap','PriceIndex','https://','fetch(','districtStatistics('])assert.equal(source.includes(token),false,token);
});
test('default public example selection favors review evidence but stays independent',()=>{
 const html=render(fixture(),{language:'en'});assert.ok(html.includes(translations.en.riHigh));assert.ok(html.includes('value="8" selected=""'));assert.equal((html.match(/<option /g)||[]).length,10);assert.equal(html.includes('<form'),false);
});

test('zero MAD is never accepted as a classified price anomaly',()=>{
 const r=fixture();r.results.find(x=>x.outcome==='review_recommended').price_comparison.reference_mad_amd_per_sqm=0;assert.throws(()=>adaptRisk(r));
});
test('price evidence and reason labels must agree with the comparison object',()=>{
 for(const kind of ['evidence','reason']){const r=fixture(),row=r.results.find(x=>x.outcome==='review_recommended');if(kind==='evidence')row.signals[0].evidence.score=123;else row.price_comparison.reason_codes=['within_robust_threshold'];assert.throws(()=>adaptRisk(r));}
});
