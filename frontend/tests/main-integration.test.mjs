import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { loadComponent } from './loadComponent.mjs';
import { researchTransport } from '../researchProxy.js';
import { legacyTransport } from '../legacyProxy.js';
import { createLegacyClient } from '../src/api/legacyClient.js';
import { integrationLabels } from '../src/research/integrationLabels.js';
import { workspaceRoute } from '../src/research/workspaceNavigation.js';
import { translations } from '../src/research/translations.js';
import { build, resolveConfig } from 'vite';
import { fileURLToPath } from 'node:url';
const { default: Research } = await loadComponent(new URL('../src/components/SyntheticResearch.jsx', import.meta.url));

test('research and legacy map target separate explicit ports without overlapping routes', () => {
  const research = researchTransport('http://127.0.0.1:8001');
  const legacy = legacyTransport('http://127.0.0.1:8000');
  assert.equal(Object.values(research.proxy)[0].target, 'http://127.0.0.1:8001');
  assert.equal(Object.values(legacy.proxy)[0].target, 'http://127.0.0.1:8000');
  assert.notEqual(Object.keys(research.proxy)[0], Object.keys(legacy.proxy)[0]);
  assert.equal(new RegExp(Object.keys(legacy.proxy)[0]).test('/api/research/synthetic/estimate'), false);
  assert.equal(new RegExp(Object.keys(legacy.proxy)[0]).test('/api/price-index'), false);
});
test('legacy transport has no automatic port or production fallback', () => {
  assert.equal(legacyTransport().configured, false);
  assert.equal(legacyTransport('http://127.0.0.1:8000', 'build').configured, false);
  assert.equal(legacyTransport('http://127.0.0.1:8000', 'serve', 'production').configured, false);
});
test('production build enables both relative API clients without any development proxy', async () => {
  const root = fileURLToPath(new URL('..', import.meta.url));
  const config = await resolveConfig({root}, 'build', 'production');
  assert.equal(config.define.__RESEARCH_TRANSPORT_CONFIGURED__, 'true');
  assert.equal(config.define.__LEGACY_TRANSPORT_CONFIGURED__, 'true');
  assert.deepEqual(config.server.proxy, {});
});
test('unsafe legacy targets are rejected', () => {
  for (const value of ['https://example.com', 'http://localhost:8000', 'http://127.0.0.1:8000/private', 'http://user@127.0.0.1:8000']) assert.throws(() => legacyTransport(value));
});
test('map client uses same-origin proxy and never forwards credentials or redirects', async () => {
  const calls=[]; const client=createLegacyClient({ enabled:true, fetchImpl:async (...args)=>{calls.push(args);return {ok:true};} });
  await client('/api/location/analyze', {method:'POST', credentials:'include',redirect:'follow'});
  assert.equal(calls[0][0], '/api/location/analyze');
  assert.equal(calls[0][1].credentials,'omit');assert.equal(calls[0][1].redirect,'error');
  assert.equal(calls[0][1].mode,'same-origin');
});
test('map client cannot invoke listing, aggregate or research routes even when configured', async () => {
  const calls=[];const client=createLegacyClient({enabled:true,fetchImpl:async p=>calls.push(p)});
  for(const path of ['/api/price-index','/api/yerevanestate-price-index','/api/predict','/api/research/synthetic/estimate','http://127.0.0.1:8000/api/location/analyze'])await assert.rejects(client(path));
  assert.deepEqual(calls,[]);
});
test('unconfigured map service fails before any request', async () => {
  const client=createLegacyClient({enabled:false,fetchImpl:()=>assert.fail('unexpected fetch')});
  await assert.rejects(client('/api/location/analyze'),/unavailable/);
});
for(const language of ['hy','en','ru'])test(`embedded dashboard shares ${language} without a nested main or duplicate language header`,()=>{
  const html=renderToStaticMarkup(React.createElement(Research,{embedded:true,language,client:{configured:true}}));
  assert.equal(html.includes('<main'),false);assert.equal(html.includes('sr-languages'),false);
  assert.equal(html.includes('<h1'),false);assert.ok(html.includes(translations[language].heading));
  for(const [id,label] of integrationLabels[language].links){assert.ok(html.includes(`id="${id}"`),id);assert.ok(label.length>0);}
  assert.ok(html.includes(translations[language].warning));
});
test('isolated dashboard retains its independent default Armenian interface',()=>{
  const html=renderToStaticMarkup(React.createElement(Research,{client:{configured:true}}));
  assert.ok(html.includes('<main'));assert.ok(html.includes('sr-languages'));assert.ok(html.includes(translations.hy.heading));
});
test('integration labels have parity and explicit aggregate/real-geography boundaries',()=>{
  const expected=Object.keys(integrationLabels.hy).sort();
  for(const lang of ['hy','en','ru']){
    assert.deepEqual(Object.keys(integrationLabels[lang]).sort(),expected);
    assert.equal(integrationLabels[lang].links.length,8);
    assert.ok(integrationLabels[lang].mapNotice.length>60);assert.ok(integrationLabels[lang].publishedNotice.length>60);
  }
});
test('main shell uses shared dashboard, map and guarded aggregates with stable navigation',async()=>{
  const source=await readFile(new URL('../src/App.jsx',import.meta.url),'utf8');
  assert.ok(source.includes('<SyntheticResearch embedded language={language} view={id}'));
  assert.ok(source.includes('<ApartmentMap language={language}'));
  assert.ok(source.includes('<PriceIndex language={language} />'));
  for(const id of ['main-content','map-context','real-listing-data','published-aggregates'])assert.ok(source.includes(`id="${id}"`));
  assert.ok(source.includes('ui.realDataUnavailable'));
  assert.ok(source.includes('href="/research-demo/"'));
  assert.equal(source.includes('WsePilotStatistics'), false);
  const statuses = Object.values(integrationLabels).map(labels => labels.realDataUnavailable);
  assert.equal(new Set(statuses).size, 3);
  assert.ok(statuses.every(Boolean));
  assert.equal(/\/api\/(predict|analyze-price)|127\.0\.0\.1:8000/.test(source),false);
});
test('legacy and nested deep links resolve to their feature group', () => {
  for (const [anchor, view, group] of [
    ['research-analysis', 'sr-estimate-title', 'sr-estimate-title'],
    ['sr-result-title', 'sr-estimate-title', 'sr-estimate-title'],
    ['sr-stat-title', 'sr-stat-title', 'sr-stat-title'],
    ['rq-title', 'rq-title', 'sr-risk-title'],
    ['sr-cv-title', 'sr-cv-title', 'sr-ontology-title'],
    ['iv-title', 'iv-title', 'wf-title'],
    ['published-aggregates', 'overview', 'overview'],
    ['unknown', 'overview', 'overview'],
  ]) assert.deepEqual(workspaceRoute('#'+anchor), {anchor, view, group});
});
test('market analytics handles unavailable data without fabricated statistics', async () => {
  const source = await readFile(
    new URL('../src/components/PriceIndex.jsx', import.meta.url),
    'utf8'
  );

  assert.ok(source.includes('fetch("/api/public/analytics"'));
  assert.ok(source.includes('if (!response.ok) throw new Error()'));
  assert.ok(source.includes('result.status !== "available"'));
  assert.ok(source.includes('setData(null)'));
  assert.ok(source.includes('setError(true)'));
  assert.ok(source.includes('role="alert"'));
  assert.ok(source.includes('{data && ('));
  assert.ok(source.includes('controller.abort()'));
  assert.ok(source.includes('WSE.AM · Educational Snapshot'));
});

test('compiled main entry contains the preserved Leaflet map and every research capability', async()=>{
  const root=fileURLToPath(new URL('..',import.meta.url));
  const result=await build({root,configFile:fileURLToPath(new URL('../vite.config.js',import.meta.url)),logLevel:'silent',build:{write:false}});
  const chunks=new Map(result.output.filter(item=>item.type==='chunk').map(item=>[item.fileName,item]));
  const entry=[...chunks.values()].find(item=>item.isEntry&&item.name==='main');assert.ok(entry);
  const seen=new Set();const loaded=[];
  function visit(c){if(seen.has(c.fileName))return;seen.add(c.fileName);loaded.push(c);for(const name of [...c.imports,...c.dynamicImports])visit(chunks.get(name));}
  visit(entry);
  const modules=loaded.flatMap(c=>Object.keys(c.modules)).join('\n'),code=loaded.map(c=>c.code).join('\n');
  for(const name of ['App.jsx','ApartmentMap.jsx','SyntheticResearch.jsx','leaflet'])assert.ok(modules.includes(name),name);
  for(const endpoint of ['estimate','estimate-interval','district-statistics','risk-indicators','coordinate-valuation','ontology/explore','outlier-reviews','inventory','workflow'])assert.ok(code.includes('/api/research/synthetic/'+endpoint),endpoint);
  assert.equal(code.includes('http://127.0.0.1:8000/api/predict'),false);
});
