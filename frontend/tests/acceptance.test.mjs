// Component/controller evidence only: these tests do not claim mounted-browser acceptance.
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
import {createOntologyController} from '../src/research/ontologyController.js';
import {createReviewController} from '../src/research/reviewController.js';
import {createInventoryController} from '../src/research/inventoryController.js';
import {createWorkflowController} from '../src/research/workflowController.js';
import {translations} from '../src/research/translations.js';
const capture=async name=>JSON.parse(await readFile(new URL('./fixtures/synthetic-'+name+'.json',import.meta.url),'utf8'));
const [statistics,risk,coordinate,ontology,reviews,inventory,workflow]=await Promise.all(['statistics','risk','coordinate','ontology','reviews','inventory','workflow'].map(capture));
const {default:Page}=await loadComponent(new URL('../src/components/SyntheticResearch.jsx',import.meta.url));
// Explicit response stub for transport/controller testing, not an actual model result.
const estimate={input_kind:'synthetic_only',coordinate_based_valuation_supported:false,estimated_monthly_rent_amd:240000.25,currency:'AMD',outcome:'synthetic_research_estimate',model_version:'synthetic-research-1.0.0',feature_schema_version:'1.0.0',selected_model:'linear_regression',training_provenance:{kind:'synthetic_only',generator_version:'1.0.0',seed:42,dataset_sha256:'a'.repeat(64)},uncertainty_available:false,uncertainty_reason:'not_estimated',verified_fair_market_rent:false,missing_features:[]};
const form={district:'Արաբկիր',area_sqm:'60',rooms:'2',floor:'0',total_floors:'9'};
const json=d=>new Response(JSON.stringify(d),{status:200,headers:{'Content-Type':'application/json'}});
function response(url){const path=new URL(url,'http://synthetic.invalid').pathname;
 if(path.endsWith('/estimate'))return estimate;if(path.endsWith('/district-statistics'))return statistics;
 if(path.endsWith('/risk-indicators'))return risk;if(path.endsWith('/coordinate-valuation'))return coordinate.interior.response;
 if(path.endsWith('/ontology/explore'))return ontology;if(path.endsWith('/outlier-reviews'))return reviews.listing;
 if(path.endsWith('/inventory'))return inventory.listing;if(path.endsWith('/workflow/attempts'))return workflow.listing;
 if(path.endsWith('/workflow/summary'))return workflow.summary;throw Error('Unexpected route');
}
function harness(fetchImpl){const client=createResearchClient({configured:true,fetchImpl}),states={};
 const publish=key=>s=>states[key]=s;
 return {client,states,controllers:{estimate:createEstimateController(client,publish('estimate')),statistics:createStatisticsController(client,publish('statistics')),risk:createRiskController(client,publish('risk')),coordinate:createCoordinateController(client,publish('coordinate')),ontology:createOntologyController(client,publish('ontology')),reviews:createReviewController(client,publish('reviews')),inventory:createInventoryController(client,publish('inventory')),workflow:createWorkflowController(client,publish('workflow'))}};
}
async function loadAll(c){await Promise.all([c.estimate.submit(form),c.statistics.load(),c.risk.load(),c.coordinate.submit({...form,presetId:'interior'}),c.ontology.load(),c.reviews.load(),c.inventory.load(),c.workflow.load()]);}

test('eight panels render together with Armenian default and unique accessible references',()=>{
 const html=renderToStaticMarkup(React.createElement(Page,{client:{configured:true}}));
 for(const id of ['sr-estimate-title','sr-stat-title','sr-risk-title','sr-cv-title','sr-ontology-title','rq-title','iv-title','wf-title'])assert.ok(html.includes(`id="${id}"`),id);
 for(const key of ['formTitle','statsTitle','riTitle','cvTitle','oeTitle','rqTitle','ivTitle','wfTitle'])assert.ok(html.includes(translations.hy[key]),key);
 const ids=[...html.matchAll(/\sid="([^"]+)"/g)].map(m=>m[1]);assert.equal(new Set(ids).size,ids.length);
 for(const m of html.matchAll(/(?:aria-labelledby|aria-describedby|for)="([^"]+)"/g))for(const id of m[1].split(' '))assert.ok(ids.includes(id),id);
 assert.equal((html.match(/<form /g)||[]).length,2);assert.ok(html.includes('href="#sr-main"'));
});
test('eight independent controllers share one strict client without cohort mixing',async()=>{
 const calls=[];const h=harness(async(url,o)=>{calls.push([url,o]);return json(response(url));});await loadAll(h.controllers);
 for(const key of ['estimate','statistics','risk','coordinate','ontology'])assert.equal(h.states[key].status,'success',key);
 for(const key of ['reviews','inventory','workflow'])assert.equal(h.states[key].listStatus,'success',key);
 assert.equal(calls.length,9);assert.equal(new Set(calls.map(([url])=>url)).size,9);
 for(const [url,o]of calls){assert.ok(url.startsWith('/api/research/synthetic/'));assert.equal(o.credentials,'omit');assert.equal(o.redirect,'error');}
 assert.equal(h.states.reviews.reviews.length,2);assert.equal(h.states.inventory.listings.length,3);assert.equal(h.states.workflow.attempts.length,1);
});
test('one malformed panel fails closed while seven others retain their reports',async()=>{
 let broken=true;const h=harness(async url=>json(url.includes('/ontology/explore')&&broken?{private_description:'SYNTHETIC_SENTINEL'}:response(url)));
 await loadAll(h.controllers);assert.equal(h.states.ontology.status,'error');assert.equal(JSON.stringify(h.states).includes('SYNTHETIC_SENTINEL'),false);
 const before=structuredClone(Object.fromEntries(Object.entries(h.states).filter(([key])=>key!=='ontology')));
 broken=false;await h.controllers.ontology.load();assert.equal(h.states.ontology.status,'success');
 assert.deepEqual(Object.fromEntries(Object.entries(h.states).filter(([key])=>key!=='ontology')),before);
});
test('read-only inventory/workflow loads and disposal never issue mutation requests',async()=>{
 const calls=[];const h=harness(async(url,o)=>{calls.push([url,o.method]);return json(response(url));});
 await Promise.all([h.controllers.inventory.load(),h.controllers.workflow.load()]);Object.values(h.controllers).forEach(c=>c.dispose());
 assert.equal(calls.length,3);assert.ok(calls.every(([,method])=>method==='GET'));
});
