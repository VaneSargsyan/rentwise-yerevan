import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {loadComponent} from './loadComponent.mjs';
import {adaptCoordinate} from '../src/api/coordinateAdapter.js';
import {buildCoordinateRequest,createResearchClient,ResearchError,COORDINATE_ENDPOINT} from '../src/api/researchClient.js';
import {coordinatePresets} from '../src/research/coordinatePresets.js';
import {createCoordinateController} from '../src/research/coordinateController.js';
import {translations,languages,locales} from '../src/research/translations.js';
const fixtures=JSON.parse(await readFile(new URL('./fixtures/synthetic-coordinate.json',import.meta.url),'utf8'));
const record=(key='interior')=>structuredClone(fixtures[key]);
const form=(patch={})=>({presetId:'interior',area_sqm:'60',rooms:'2',floor:'0',total_floors:'9',...patch});
const {default:SyntheticCoordinateValuation,CoordinateResult}=await loadComponent(new URL('../src/components/SyntheticCoordinateValuation.jsx',import.meta.url));
const render=(key='interior',language='hy')=>{const r=record(key);return renderToStaticMarkup(React.createElement(CoordinateResult,{report:adaptCoordinate(r.response,r.request),language}));};
const api=fetchImpl=>createResearchClient({configured:true,fetchImpl});
const json=(data,status=200)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}});
const deferred=()=>{let resolve,reject;const promise=new Promise((yes,no)=>{resolve=yes;reject=no;});return{promise,resolve,reject};};

test('coordinate request is exact documented POST with no proof or district fields',()=>{
 assert.deepEqual(buildCoordinateRequest(form()),{latitude:10.5,longitude:20.5,area_sqm:60,rooms:2,floor:0,total_floors:9});
 const payload=buildCoordinateRequest(form({latitude:40.18,longitude:44.52,district:'real',condition:'secret',authorization_id:'private',operational_authorization:true,asking_monthly_rent_amd:500000,crs:'other'}));assert.deepEqual(payload,buildCoordinateRequest(form()));
});
test('all eight curated presets match documented backend examples without shapes',()=>{
 assert.equal(coordinatePresets.length,8);for(const p of coordinatePresets){const r=record(p.id);assert.equal(p.latitude,r.request.latitude);assert.equal(p.longitude,r.request.longitude);assert.deepEqual(buildCoordinateRequest(form({presetId:p.id})),r.request);assert.equal(p.geometry,undefined);assert.equal(p.provenance,undefined);}
});
test('preset module traces its sources and contains no real Yerevan coordinates',async()=>{
 const source=await readFile(new URL('../src/research/coordinatePresets.js',import.meta.url),'utf8');assert.ok(source.includes('scripts/preview_coordinate_valuation.py'));assert.ok(source.includes('backend/app/datasets/synthetic_coordinate_valuation.py'));for(const p of coordinatePresets){assert.ok(p.latitude<30);assert.ok(p.longitude<30);}
});
test('arbitrary, missing and real-coordinate inputs cannot bypass preset selection',()=>{
 for(const f of [{},{latitude:40.18,longitude:44.52},form({presetId:'real'}),form({presetId:'__proto__'})])assert.throws(()=>buildCoordinateRequest(f),ResearchError);
});
test('floor zero and nullable optional input values are preserved',()=>{
 assert.equal(buildCoordinateRequest(form()).floor,0);assert.equal(buildCoordinateRequest(form({floor:''})).floor,null);assert.equal(buildCoordinateRequest(form({rooms:'',total_floors:''})).rooms,null);
});
test('invalid structural values and inconsistent floors are rejected before requests',()=>{
 for(const patch of [{area_sqm:0},{area_sqm:351},{area_sqm:NaN},{rooms:2.5},{rooms:11},{floor:-1},{floor:10,total_floors:9},{total_floors:0},{floor:true}])assert.throws(()=>buildCoordinateRequest(form(patch)),ResearchError);
});
test('client uses exact coordinate endpoint, JSON, same-origin and no credentials',async()=>{
 const calls=[];const r=await api(async(...args)=>{calls.push(args);return json(record().response);}).coordinateValuation(form());const[url,options]=calls[0];assert.equal(url,COORDINATE_ENDPOINT);assert.equal(url,'/api/research/synthetic/coordinate-valuation');assert.equal(options.method,'POST');assert.equal(options.headers['Content-Type'],'application/json');assert.deepEqual(JSON.parse(options.body),record().request);assert.equal(options.credentials,'omit');assert.equal(options.mode,'same-origin');assert.equal(options.redirect,'error');assert.equal(r.outcome,'synthetic_research_estimate');
});
test('success adapter preserves estimate and context while stripping private metadata',()=>{
 const r=record(),before=structuredClone(r),v=adaptCoordinate(r.response,r.request);assert.deepEqual(r,before);assert.equal(v.estimate.amount,220530.51);assert.equal(v.district,'alpha');const text=JSON.stringify(v);for(const token of ['membership_sha256','dataset_sha256','authorization','synthetic-model-','synthetic-metro-','train_records','mae_amd','r2','Արաբկիր'])assert.equal(text.includes(token),false,token);
});
test('all four false operational flags are required rather than fabricated',()=>{
 const v=adaptCoordinate(record().response,record().request);for(const k of ['operationalAuthorization','realDataEligible','coordinateValuationEnabled','verifiedFairMarketRent'])assert.equal(v[k],false);
 for(const key of ['operational_authorization','real_data_eligible','coordinate_valuation_enabled','verified_fair_market_rent']){const r=record();r.response[key]=true;assert.throws(()=>adaptCoordinate(r.response,r.request));delete r.response[key];assert.throws(()=>adaptCoordinate(r.response,r.request));}
});
test('documented interior, beta and disconnected cases are supported independently',()=>{
 for(const key of ['interior','university','beta','disconnected']){const r=record(key),v=adaptCoordinate(r.response,r.request);assert.equal(v.outcome,'synthetic_research_estimate');assert.equal(v.district,key==='beta'?'beta':'alpha');}
});
test('boundary, hole, outside and missing provenance never yield prices',()=>{
 for(const [key,outcome]of [['boundary','ambiguous_boundary'],['hole','outside_coverage'],['outside','outside_coverage'],['missing-provenance','insufficient_evidence']]){const r=record(key),v=adaptCoordinate(r.response,r.request);assert.equal(v.outcome,outcome);assert.equal(v.estimate,null);assert.equal(v.district,null);assert.ok(render(key,'en').includes(translations.en.cvNoEstimate));}
});
test('overlap, insufficient data and revoked dependencies preserve blocked results',()=>{
 for(const [key,outcome]of [['overlap','overlapping_districts'],['small','insufficient_data'],['blocked','blocked_dependency']]){const r=record(key),v=adaptCoordinate(r.response,r.request);assert.equal(v.outcome,outcome);assert.equal(v.estimate,null);}
});
test('invalid and unsupported geometry outcomes have localized no-estimate display',()=>{
 for(const [outcome,reason]of [['invalid_coordinate','coordinate_schema_or_crs_invalid'],['unsupported_geometry','invalid_or_unsupported_geometry']]){const r=record('outside');r.response.outcome=outcome;r.response.reason_codes=[reason];const v=adaptCoordinate(r.response,r.request),html=renderToStaticMarkup(React.createElement(CoordinateResult,{report:v,language:'en'}));assert.ok(html.includes(translations.en.cvNoEstimate));assert.equal(v.estimate,null);}
});
test('a refused outcome cannot smuggle a successful estimate or district',()=>{
 for(const key of ['estimate','synthetic_district','district_statistics','dependencies']){const r=record('outside');r.response[key]=record().response[key];assert.throws(()=>adaptCoordinate(r.response,r.request));}
});
test('negative documented presets cannot be promoted to successful valuations',()=>{
 for(const key of ['boundary','hole','outside','missing-provenance'])assert.throws(()=>adaptCoordinate(record().response,record(key).request));
});
test('unknown reason codes are never exposed as human messages or hidden successes',()=>{
 const r=record('blocked');r.response.reason_codes=['private_owner_name'];const v=adaptCoordinate(r.response,r.request);assert.deepEqual(v.explanations,['cvChecksUnavailable']);assert.equal(JSON.stringify(v).includes('private_owner_name'),false);
 const success=record();success.response.reason_codes.push('permission_withdrawn');assert.throws(()=>adaptCoordinate(success.response,success.request));
});
test('all malformed, partial, unexpected or non-synthetic responses fail closed',()=>{
 for(const v of [null,[],{},'private'])assert.throws(()=>adaptCoordinate(v,record().request));
 for(const patch of [{input_kind:'real'},{schema_version:'2.0.0'},{synthetic_coordinate_demo:false},{private_owner:'secret'},{outcome:'real_valuation'}])assert.throws(()=>adaptCoordinate({...record().response,...patch},record().request));
});
test('nonpositive/nonfinite/string model outputs and confidence claims are rejected',()=>{
 for(const value of [0,-1,NaN,Infinity,'200000',null]){const r=record();r.response.estimate.estimated_monthly_rent_amd=value;assert.throws(()=>adaptCoordinate(r.response,r.request));}
 for(const patch of [{uncertainty_available:true},{verified_fair_market_rent:true},{model_version:'future'},{confidence:.9}]){const r=record();Object.assign(r.response.estimate,patch);assert.throws(()=>adaptCoordinate(r.response,r.request));}
});
test('model evaluation is validated but never displayed as real-world accuracy',()=>{
 const r=record();r.response.estimate.evaluation.real_world_accuracy_established=true;assert.throws(()=>adaptCoordinate(r.response,r.request));
 const html=render('interior','en');for(const token of ['0.993914','5865.126569','MAE','RMSE','R²','%'])assert.equal(html.includes(token),false,token);
});
test('missing floor is explicit and mismatched missing-feature evidence is rejected',()=>{
 const r=record('missing-floor'),v=adaptCoordinate(r.response,r.request);assert.deepEqual(v.estimate.missing,['floor']);assert.ok(render('missing-floor','en').includes(translations.en.floor));r.response.estimate.missing_features=[];assert.throws(()=>adaptCoordinate(r.response,r.request));
});
test('unavailable statistical metrics remain null rather than zero',()=>{
 const r=record();r.response.district_statistics.median_monthly_rent_per_sqm_amd=null;const v=adaptCoordinate(r.response,r.request);assert.equal(v.statistics.medianPerSqm,null);const html=renderToStaticMarkup(React.createElement(CoordinateResult,{report:v,language:'en'}));assert.ok(html.includes(translations.en.cvEvidenceUnavailable));
});
test('Haversine distances are direct context, never trained travel features',()=>{
 const r=record(),v=adaptCoordinate(r.response,r.request);assert.equal(v.geography.features[0].distanceKm,0);assert.equal(v.geography.features[1].distanceKm,222.39);const html=render('interior','en');assert.ok(html.includes(translations.en.cvContextOnly));assert.ok(html.includes(translations.en.cvDistanceMethod));assert.ok(html.includes(translations.en.cvTier));assert.ok(html.includes('0 km'));
});
test('wrong units, travel methods, radius, verification or model-use claims fail closed',()=>{
 for(const patch of [{unit:'minutes'},{method:'walking'},{earth_radius_km:1},{used_by_model:true},{verification_status:'real_verified'},{distance_km:-1}]){const r=record();Object.assign(r.response.geographic_context.features[0],patch);assert.throws(()=>adaptCoordinate(r.response,r.request));}
});
test('unavailable geography never invents references, distances or confidence',()=>{
 const r=record('outside'),v=adaptCoordinate(r.response,r.request);assert.ok(v.geography.features.every(f=>f.available===false&&f.distanceKm===null));r.response.geographic_context.features[0].distance_km=0;assert.throws(()=>adaptCoordinate(r.response,r.request));
});
test('wrong dependency hashes, versions, sample conventions and district mappings are rejected',()=>{
 for(const kind of ['hash','version','ddof','mapping']){const r=record();if(kind==='hash')r.response.dependencies.membership_sha256='private';if(kind==='version')r.response.dependencies.boundary_version='future';if(kind==='ddof')r.response.district_statistics.standard_deviation_ddof=0;if(kind==='mapping')r.response.model_district_category='Կենտրոն';assert.throws(()=>adaptCoordinate(r.response,r.request));}
});
test('HTTP validation, unavailable service and network failures are sanitized',async()=>{
 for(const[status,code]of [[422,'invalidRequest'],[503,'serviceUnavailable'],[500,'server']])await assert.rejects(api(async()=>json({detail:'private-secret'},status)).coordinateValuation(form()),e=>e.code===code&&!e.message.includes('private-secret'));
 await assert.rejects(api(async()=>{throw new Error('private');}).coordinateValuation(form()),{code:'network'});
});
test('malformed JSON, HTML fallback and unsafe shapes are rejected by the client',async()=>{
 for(const res of [new Response('<html/>'),new Response('{',{headers:{'Content-Type':'application/json'}}),json({private:'secret'})])await assert.rejects(api(async()=>res).coordinateValuation(form()),{code:'invalidResponse'});
});
test('unconfigured transport and invalid preset cannot issue network requests',async()=>{
 let calls=0;const fetchImpl=async()=>{calls++;};await assert.rejects(createResearchClient({configured:false,fetchImpl}).coordinateValuation(form()),{code:'unavailable'});await assert.rejects(api(fetchImpl).coordinateValuation(form({presetId:'real'})),ResearchError);assert.equal(calls,0);
});
test('AbortSignal forwards cancellation, including transports that return late',async()=>{
 const wait=deferred(),c=new AbortController();let signal;const request=api(async(_,o)=>{signal=o.signal;return wait.promise;}).coordinateValuation(form(),{signal:c.signal});c.abort();wait.resolve(json(record().response));await assert.rejects(request,{name:'AbortError'});assert.equal(signal,c.signal);
});
test('coordinate controller validates before loading and never calls other datasets',async()=>{
 const states=[];let calls=0;const c=createCoordinateController({coordinateValuation:async()=>{calls++;return{kind:'coordinate'};},estimate:()=>{throw new Error('wrong dataset');}},s=>states.push(s));await c.submit(form({presetId:'real'}));assert.equal(calls,0);assert.equal(states.at(-1).error.code,'validation');await c.submit(form());assert.equal(calls,1);assert.equal(states.at(-1).status,'success');
});
test('input edits abort work, clear old results and block stale success',async()=>{
 const wait=deferred(),states=[];let signal;const c=createCoordinateController({coordinateValuation:(_,o)=>{signal=o.signal;return wait.promise;}},s=>states.push(s));const request=c.submit(form());c.cancel();wait.resolve({private:'old'});await request;assert.equal(signal.aborted,true);assert.equal(states.at(-1).status,'idle');assert.equal(states.at(-1).result,null);
});
test('stale success or failure cannot replace a newer coordinate response',async()=>{
 for(const fail of [false,true]){const old=deferred(),states=[];let calls=0;const c=createCoordinateController({coordinateValuation:()=>++calls===1?old.promise:Promise.resolve({outcome:'outside_coverage'})},s=>states.push(s));const first=c.submit(form());await c.submit(form({presetId:'outside'}));if(fail)old.reject(new ResearchError('network'));else old.resolve({outcome:'old'});await first;assert.equal(states.at(-1).result.outcome,'outside_coverage');}
});
test('unmount prevents late publication and failed new requests clear prior estimates',async()=>{
 const states=[];let fail=false;const c=createCoordinateController({coordinateValuation:async()=>{if(fail)throw new ResearchError('serviceUnavailable');return{amount:1};}},s=>states.push(s));await c.submit(form());fail=true;await c.submit(form());assert.equal(states.at(-1).result,null);assert.equal(states.at(-1).error.code,'serviceUnavailable');c.dispose();const n=states.length;await c.submit(form());assert.equal(states.length,n);
});
test('all new text has HY/EN/RU parity and values use locale-aware formatting',()=>{
 for(const language of languages){assert.deepEqual(Object.keys(translations[language]).sort(),Object.keys(translations.hy).sort());for(const value of Object.values(translations[language]))assert.ok(value.trim());const html=render('interior',language);assert.ok(html.includes(translations[language].cvLimits));assert.ok(html.includes(translations[language].cvSafety));assert.ok(html.includes(new Intl.NumberFormat(locales[language],{maximumFractionDigits:2}).format(220530.51)));}
});
test('fresh form is Armenian with documented presets, floor zero, separate inputs and no map',()=>{
 const html=renderToStaticMarkup(React.createElement(SyntheticCoordinateValuation,{client:{configured:true}}));assert.ok(html.includes(translations.hy.cvWarning));assert.equal((html.match(/<option /g)||[]).length,8);assert.ok(html.includes('id="sr-cv-floor"'));assert.ok(html.includes('value="0"'));assert.equal(html.includes('id="sr-cv-latitude"'),false);assert.ok(html.includes('WGS84 / EPSG:4326'));assert.ok(html.includes('aria-live="polite"'));
});
test('disabled transport shows a localized notice and disabled submit',()=>{
 const html=renderToStaticMarkup(React.createElement(SyntheticCoordinateValuation,{client:{configured:false},language:'en'}));assert.ok(html.includes(translations.en.cvUnavailable));assert.ok(/type="submit".*?disabled/.test(html));
});
test('no private identifiers, model-evaluation percentages, real names or map requests are rendered',async()=>{
 const html=render('interior','en');for(const value of ['synthetic-metro-alpha','membership_sha256','7a370fbd','source_binding','authorization_id','Արաբկիր','Kentron','MAE','R²','%'])assert.equal(html.includes(value),false,value);
 const source=await readFile(new URL('../src/components/SyntheticCoordinateValuation.jsx',import.meta.url),'utf8');for(const token of ['leaflet','ApartmentMap','setPrediction','setSelectedDistrict','fetch(','https://','openstreetmap'])assert.equal(source.includes(token),false,token);
});
