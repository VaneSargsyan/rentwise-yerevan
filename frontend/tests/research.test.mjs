import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { loadComponent } from './loadComponent.mjs';
import { buildRequest, validateResponse, createResearchClient, ENDPOINT, transportConfigured, ResearchError } from '../src/api/researchClient.js';
import { createEstimateController } from '../src/research/estimateController.js';
import { translations, districts, languages, locales } from '../src/research/translations.js';
import { researchTransport } from '../researchProxy.js';

const form = (changes = {}) => ({ district: 'Արաբկիր', area_sqm: '60', rooms: '2', floor: '0', total_floors: '9', ...changes });
const result = (changes = {}) => ({ input_kind: 'synthetic_only', coordinate_based_valuation_supported: false,
  estimated_monthly_rent_amd: 240000.25, currency: 'AMD', outcome: 'synthetic_research_estimate',
  model_version: 'synthetic-research-1.0.0', feature_schema_version: '1.0.0', selected_model: 'linear_regression',
  training_provenance: { kind: 'synthetic_only', generator_version: '1.0.0', seed: 42, dataset_sha256: 'a'.repeat(64) },
  uncertainty_available: false, uncertainty_reason: 'not_estimated', verified_fair_market_rent: false, missing_features: [], ...changes });
const json = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
const deferred = () => { let resolve, reject; const promise = new Promise((yes,no) => { resolve = yes; reject = no; }); return { promise, resolve, reject }; };
const client = (fetchImpl) => createResearchClient({ configured: true, fetchImpl });
const jsxFile = new URL('../src/components/SyntheticResearch.jsx', import.meta.url);
const source = await readFile(jsxFile, 'utf8');
const { default: SyntheticResearch, EstimateResult } = await loadComponent(jsxFile);

test('request payload is exactly the backend schema with numeric floor zero', () => {
  assert.deepEqual(buildRequest(form()), { district: 'Արաբկիր', area_sqm: 60, rooms: 2, floor: 0, total_floors: 9 });
});
test('condition, coordinates, asking rent and authorization metadata are excluded', () => {
  const payload = buildRequest(form({ condition: 'secret', latitude: 40.18, longitude: 44.52, authorization_id: 'private', asking_rent_amd: 200000 }));
  assert.deepEqual(Object.keys(payload).sort(), ['area_sqm','district','floor','rooms','total_floors']);
});
test('missing optional values remain null, distinct from ground floor', () => {
  assert.equal(buildRequest(form({ floor: '' })).floor, null);
  assert.equal(buildRequest(form({ floor: '0' })).floor, 0);
  assert.equal(buildRequest(form({ rooms: null, total_floors: undefined })).rooms, null);
  assert.equal(buildRequest(form({ rooms: null, total_floors: undefined })).total_floors, null);
});
test('invalid numeric values and inconsistent floors are rejected', () => {
  for (const changes of [{ area_sqm: '' },{ area_sqm: 0 },{ area_sqm: 351 },{ area_sqm: NaN },{ area_sqm: Infinity },{ area_sqm: true },{ area_sqm: [] },{ area_sqm: '0x32' },{ rooms: 0 },{ rooms: 2.5 },{ rooms: 11 },{ floor: -1 },{ floor: 41 },{ floor: 8, total_floors: 4 },{ total_floors: 0 }]) assert.throws(() => buildRequest(form(changes)), ResearchError);
});
test('all twelve canonical districts validate; unknown and English labels fail closed', () => {
  for (const [district] of districts) assert.equal(buildRequest(form({ district })).district, district);
  for (const district of ['Arabkir', 'unknown', '', null, '__proto__']) assert.throws(() => buildRequest(form({ district })), ResearchError);
  assert.equal(new Set(districts.map(([id]) => id)).size, 12);
});
test('requests use only the relative synthetic estimate URL, with no credentials or redirects', async () => {
  const calls = [];
  const api = client(async (...args) => { calls.push(args); return json(result()); });
  const received = await api.estimate(form());
  assert.equal(received.estimated_monthly_rent_amd, 240000.25);
  assert.equal(calls.length, 1);const [url, options] = calls[0];
  assert.equal(url, '/api/research/synthetic/estimate');assert.equal(url, ENDPOINT);
  assert.deepEqual(JSON.parse(options.body), buildRequest(form()));
  assert.equal(options.method, 'POST');assert.equal(options.mode, 'same-origin');assert.equal(options.credentials, 'omit');
  assert.equal(options.redirect, 'error');assert.equal(options.cache, 'no-store');assert.equal(options.referrerPolicy, 'no-referrer');
});
test('transport must be explicitly enabled; no default server or fallback request', async () => {
  let calls = 0;
  await assert.rejects(createResearchClient({ fetchImpl: async () => { calls++; } }).estimate(form()), { code: 'unavailable' });
  assert.equal(transportConfigured, false);assert.equal(calls, 0);
});
test('strict synthetic response is accepted without fabricated backend flags', () => {
  const data = validateResponse(result(), buildRequest(form()));
  assert.equal(data.verified_fair_market_rent, false);
  for (const key of ['operational_authorization','real_data_eligible','coordinate_valuation_enabled']) assert.equal(Object.hasOwn(data,key), false);
});
test('unexpected response fields and private identifiers are rejected', () => {
  for (const extra of [{ authorization_id: 'private' },{ observation_id: 'private' },{ confidence: .95 },{ operational_authorization: false }]) assert.throws(() => validateResponse(result(extra), buildRequest(form())), { code: 'invalidResponse' });
});
test('nonfinite, nonpositive, string or malformed estimates are rejected', () => {
  for (const value of [NaN,Infinity,0,-1,'240000',null,true]) assert.throws(() => validateResponse(result({ estimated_monthly_rent_amd: value }), buildRequest(form())), ResearchError);
  for (const value of [null,[],{},'private']) assert.throws(() => validateResponse(value, buildRequest(form())), ResearchError);
});
test('unsafe provenance, versions, currencies and safety claims are rejected', () => {
  for (const changes of [{ input_kind: 'real' },{ coordinate_based_valuation_supported: true },{ verified_fair_market_rent: true },{ uncertainty_available: true },{ uncertainty_reason: 'verified' },{ currency: 'USD' },{ model_version: 'future' },{ feature_schema_version: '2.0.0' },{ outcome: 'real_estimate' },{ selected_model: 'unknown' },{ training_provenance: { ...result().training_provenance, kind: 'real' } },{ training_provenance: { ...result().training_provenance, dataset_sha256: 'wrong' } },{ training_provenance: { ...result().training_provenance, seed: true } }]) assert.throws(() => validateResponse(result(changes), buildRequest(form())), ResearchError);
});
test('missing-feature metadata must match submitted nulls exactly', () => {
  assert.deepEqual(validateResponse(result({ missing_features: ['floor'] }), buildRequest(form({ floor: '' }))).missing_features, ['floor']);
  for (const missing_features of [[],['rooms'],['floor','floor'],['phone']]) assert.throws(() => validateResponse(result({ missing_features }), buildRequest(form({ floor: '' }))), ResearchError);
});
test('422 errors map to a translated category without echoing body values', async () => {
  await assert.rejects(client(async () => json({ detail: 'private-value' },422)).estimate(form()), error => error.code === 'invalidRequest' && !error.message.includes('private'));
});
test('503 service errors map to a controlled category', async () => {
  await assert.rejects(client(async () => json({ detail: 'stack trace private' },503)).estimate(form()), { code: 'serviceUnavailable' });
});
test('other HTTP failures and network errors are sanitized', async () => {
  await assert.rejects(client(async () => json({},500)).estimate(form()), { code: 'server' });
  await assert.rejects(client(async () => { throw new TypeError('private endpoint'); }).estimate(form()), error => error.code === 'network' && !error.message.includes('private'));
});
test('HTML fallback and malformed JSON responses cannot become estimates', async () => {
  await assert.rejects(client(async () => new Response('<html>legacy</html>')).estimate(form()), { code: 'invalidResponse' });
  await assert.rejects(client(async () => new Response('{', { headers: { 'Content-Type': 'application/json' } })).estimate(form()), { code: 'invalidResponse' });
});
test('AbortSignal is forwarded and cancellation is never a network error', async () => {
  const controller = new AbortController();let seen;
  const pending = deferred();const api = client(async (_,options) => { seen = options.signal; return pending.promise; });
  const request = api.estimate(form(), { signal: controller.signal });controller.abort();pending.resolve(json(result()));
  await assert.rejects(request, { name: 'AbortError' });assert.equal(seen, controller.signal);
});
test('editing cancels an in-flight request and ignores a transport that returns late', async () => {
  const pending = deferred();const states = [];let signal;
  const controller = createEstimateController({ estimate: async (_,o) => { signal=o.signal; return pending.promise; } }, s => states.push(s));
  const request = controller.submit(form());controller.cancel();pending.resolve(result());await request;
  assert.equal(signal.aborted, true);assert.equal(states.at(-1).status, 'idle');assert.equal(states.some(s => s.status === 'success'), false);
});
test('a stale response never replaces a newer successful request', async () => {
  const old = deferred(), recent = deferred();let calls = 0;const states = [];
  const controller = createEstimateController({ estimate: () => ++calls === 1 ? old.promise : recent.promise }, s => states.push(s));
  const first = controller.submit(form());const second = controller.submit(form({ area_sqm: '70' }));
  recent.resolve(result({ estimated_monthly_rent_amd: 300000 }));await second;
  old.resolve(result({ estimated_monthly_rent_amd: 100000 }));await first;
  assert.equal(states.at(-1).result.estimated_monthly_rent_amd, 300000);assert.equal(states.filter(s => s.status === 'success').length, 1);
});
test('a stale error cannot overwrite a newer result', async () => {
  const old=deferred();let calls=0;const states=[];
  const controller=createEstimateController({ estimate: () => ++calls===1 ? old.promise : Promise.resolve(result()) },s=>states.push(s));
  const first=controller.submit(form());await controller.submit(form());old.reject(new ResearchError('network'));await first;
  assert.equal(states.at(-1).status,'success');
});
test('unmount disposes requests and blocks late publication', async () => {
  const pending=deferred();const states=[];const controller=createEstimateController({ estimate:()=>pending.promise },s=>states.push(s));
  const request=controller.submit(form());controller.dispose();const count=states.length;pending.resolve(result());await request;await controller.submit(form());assert.equal(states.length,count);
});
test('controller displays safe validation and service errors with no raw exception text', async () => {
  let calls=0;const states=[];const controller=createEstimateController({ estimate:async()=>{calls++;throw new ResearchError('serviceUnavailable');} },s=>states.push(s));
  await controller.submit(form({ rooms: 0 }));assert.equal(calls,0);assert.equal(states.at(-1).error.code,'validation');
  await controller.submit(form());assert.equal(states.at(-1).error.code,'serviceUnavailable');assert.equal(states.at(-1).result,null);
});
test('translation keys have complete HY/EN/RU parity with nonempty text', () => {
  const keys=Object.keys(translations.hy).sort();
  for (const language of languages) { assert.deepEqual(Object.keys(translations[language]).sort(),keys);for(const value of Object.values(translations[language])) assert.equal(typeof value==='string' && value.trim().length>0,true); }
});
test('fresh UI defaults to Armenian, contains all fields and no unsupported inputs', () => {
  const html=renderToStaticMarkup(React.createElement(SyntheticResearch,{client:{configured:true}}));
  assert.ok(html.includes(translations.hy.heading));assert.ok(html.includes(translations.hy.warning));
  for(const name of ['district','area_sqm','rooms','floor','total_floors']) assert.ok(html.includes(`id="sr-${name}"`));
  for(const name of ['condition','latitude','longitude','asking_rent_amd','authorization_id']) assert.equal(html.includes(`id="sr-${name}"`),false);
  assert.ok(html.includes('value="0"'));assert.ok(html.includes('aria-live="polite"'));
});
test('result view is localized in all languages, formats rent, explains missing features and uncertainty', () => {
  for(const language of languages) {
    const r=result({missing_features:['floor']});const html=renderToStaticMarkup(React.createElement(EstimateResult,{result:r,language}));const t=translations[language];
    assert.ok(html.includes(t.linear_regression));assert.ok(html.includes(t.uncertaintyUnavailable));assert.ok(html.includes(t.floor));assert.ok(html.includes(t.modelNote));
    const number=new Intl.NumberFormat(locales[language],{maximumFractionDigits:2}).format(r.estimated_monthly_rent_amd);
    assert.ok(html.includes(number));assert.equal(html.includes('a'.repeat(64)),false);assert.equal(html.includes('authorization'),false);
  }
});
test('unconfigured UI disables submit and always shows safety limitations', () => {
  const html=renderToStaticMarkup(React.createElement(SyntheticResearch,{client:{configured:false}}));
  assert.ok(html.includes(translations.hy.unavailable));assert.ok(html.includes(translations.hy.safetyCopy));assert.ok(html.includes(translations.hy.flagNote));assert.ok(/type="submit" disabled/.test(html));
});
test('proxy requires explicit loopback configuration and cannot activate for builds', () => {
  assert.deepEqual(researchTransport(),{configured:false,proxy:undefined});
  const proxy=researchTransport('http://127.0.0.1:8001');assert.equal(proxy.configured,true);assert.deepEqual(Object.keys(proxy.proxy),['^/api/research/synthetic/']);
  assert.equal(proxy.proxy['^/api/research/synthetic/'].target,'http://127.0.0.1:8001');assert.equal(proxy.proxy['^/api/research/synthetic/'].followRedirects,false);
  assert.equal(researchTransport('http://[::1]:8001').configured,true);
  assert.equal(researchTransport('http://127.0.0.1:8001','build').configured,false);
  assert.equal(researchTransport('http://127.0.0.1:8001','serve','production').configured,false);
});
test('unsafe proxy origins, DNS aliases, paths, credentials and queries are refused', () => {
  for(const target of ['https://127.0.0.1:8001','http://localhost:8001','http://example.com:8001','http://127.0.0.1','http://127.0.0.1:8001/legacy','http://u:p@127.0.0.1:8001','http://127.0.0.1:8001?x=y','http://127.0.0.1:8001/#x']) assert.throws(()=>researchTransport(target));
});
test('research entry, component graph and styles contain no legacy, map, external-font or tile imports', async () => {
  const entry=await readFile(new URL('../src/research-main.jsx',import.meta.url),'utf8');
  const html=await readFile(new URL('../research-demo/index.html',import.meta.url),'utf8');
  const css=await readFile(new URL('../src/research/research.css',import.meta.url),'utf8');
  const graph=entry+source+html+css;
  for(const token of ['ApartmentMap','PriceIndex','App.jsx','App.css','leaflet','googleapis','openstreetmap','@import','https://']) assert.equal(graph.includes(token),false,token);
  assert.ok(html.includes('lang="hy"'));assert.ok(css.includes('system-ui'));assert.equal(html.includes('<link'),false);
  assert.equal(renderToStaticMarkup(React.createElement(SyntheticResearch,{client:{configured:true}})).includes('<img'),false);
});
