import test from 'node:test';
import assert from 'node:assert/strict';
import { build } from 'vite';
import { fileURLToPath } from 'node:url';

test('compiled research entry excludes legacy modules, external fonts, maps and every other API', async () => {
  const root=fileURLToPath(new URL('..',import.meta.url));
  const result=await build({ root, configFile:fileURLToPath(new URL('../vite.config.js',import.meta.url)),logLevel:'silent',build:{write:false} });
  const output=result.output;
  const entry=output.find(item=>item.type==='chunk' && item.isEntry && item.name==='research');
  assert.ok(entry);
  const byName=new Map(output.map(item=>[item.fileName,item]));
  const loaded=[];const seen=new Set();
  function visit(chunk) { if(seen.has(chunk.fileName))return;seen.add(chunk.fileName);loaded.push(chunk);for(const name of [...chunk.imports,...chunk.dynamicImports])visit(byName.get(name)); }
  visit(entry);
  const modules=loaded.flatMap(chunk=>Object.keys(chunk.modules)).join('\n');
  const js=loaded.map(chunk=>chunk.code).join('\n');
  for(const name of ['/App.jsx','ApartmentMap','PriceIndex','leaflet','location_analyzer'])assert.equal(modules.includes(name),false,name);
  for(const name of ['/api/predict','/api/analyze-price','/api/location','/api/amenities','/api/price-index','tile.openstreetmap','fonts.googleapis'])assert.equal(js.includes(name),false,name);
  assert.ok(js.includes('/api/research/synthetic/estimate'));
  assert.ok(js.includes('/api/research/synthetic/estimate-interval'));
  assert.ok(js.includes('/api/research/synthetic/district-statistics'));
  assert.ok(js.includes('/api/research/synthetic/risk-indicators'));
  assert.ok(js.includes('/api/research/synthetic/coordinate-valuation'));
  assert.ok(js.includes('/api/research/synthetic/ontology/explore'));
  assert.ok(js.includes('/api/research/synthetic/outlier-reviews'));
  assert.ok(js.includes('/api/research/synthetic/inventory'));
  assert.ok(js.includes('/api/research/synthetic/workflow'));
  assert.equal(js.includes('Google Maps'),false);
  const css=output.filter(item=>item.type==='asset' && /research-.*\.css$/.test(item.fileName));
  assert.equal(css.length,1);assert.ok(css[0].source.includes('system-ui'));assert.equal(/@import|https?:\/\/|url\(/.test(css[0].source),false);
  const html=output.find(item=>item.fileName==='research-demo/index.html').source;
  assert.equal(html.includes('/assets/main-'),false);assert.ok(html.includes('lang="hy"'));
});
