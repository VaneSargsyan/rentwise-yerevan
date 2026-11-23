import {adaptInterval} from './intervalAdapter.js';
import {attemptId,workflowFilters,adaptWorkflowList,adaptWorkflowDetail,adaptWorkflowSummary} from './workflowAdapter.js';
import {inventoryId,inventoryFilters,adaptInventoryList,adaptInventoryDetail,adaptInventoryHistory} from './inventoryAdapter.js';
import {reviewId,reviewFilters,adaptReviewList,adaptReviewDetail,adaptReviewHistory} from './reviewAdapter.js';
import { districts } from '../research/translations.js';
import { adaptStatistics } from './statisticsAdapter.js';
import { adaptRisk } from './riskAdapter.js';
import { adaptCoordinate } from './coordinateAdapter.js';
import { adaptOntology, validateOntologyFilters } from './ontologyAdapter.js';
import { coordinatePresets } from '../research/coordinatePresets.js';

export const WORKFLOW_ENDPOINT='/api/research/synthetic/workflow';
export const INVENTORY_ENDPOINT='/api/research/synthetic/inventory';
export const REVIEWS_ENDPOINT = '/api/research/synthetic/outlier-reviews';
export const INTERVAL_ENDPOINT='/api/research/synthetic/estimate-interval';
export const ENDPOINT = '/api/research/synthetic/estimate';
export const STATISTICS_ENDPOINT = '/api/research/synthetic/district-statistics';
export const RISK_ENDPOINT = '/api/research/synthetic/risk-indicators';
export const ONTOLOGY_ENDPOINT = '/api/research/synthetic/ontology/explore';
export const COORDINATE_ENDPOINT = '/api/research/synthetic/coordinate-valuation';
export const transportConfigured = typeof __RESEARCH_TRANSPORT_CONFIGURED__ === 'boolean' && __RESEARCH_TRANSPORT_CONFIGURED__;
const optional = ['rooms', 'floor', 'total_floors'];
const fields = ['district', 'area_sqm', ...optional];
export class ResearchError extends Error {
  constructor(code, fields = []) { super(code); this.code = code; this.fields = fields; }
}
function numeric(value, name, min, max, nullable) {
  if (nullable && (value == null || (typeof value === 'string' && value.trim() === ''))) return null;
  if (!['number', 'string'].includes(typeof value) || (typeof value === 'string' && !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(value.trim()))) throw new ResearchError('validation', [name]);
  const number = Number(value);
  if (!Number.isFinite(number) || number < min || number > max || (name !== 'area_sqm' && !Number.isInteger(number))) throw new ResearchError('validation', [name]);
  return number;
}
export function buildRequest(form) {
  if (!form || !districts.some(([value]) => value === form.district)) throw new ResearchError('validation', ['district']);
  const payload = {
    district: form.district, area_sqm: numeric(form.area_sqm, 'area_sqm', 15, 350, false),
    rooms: numeric(form.rooms, 'rooms', 1, 10, true), floor: numeric(form.floor, 'floor', 0, 40, true),
    total_floors: numeric(form.total_floors, 'total_floors', 1, 40, true),
  };
  if (payload.floor !== null && payload.total_floors !== null && payload.floor > payload.total_floors) throw new ResearchError('validation', ['floor', 'total_floors']);
  return payload;
}
export function buildCoordinateRequest(form) {
  const preset = coordinatePresets.find(item => item.id === form?.presetId);
  if (!preset) throw new ResearchError('validation', ['presetId']);
  // Reuse structural bounds only. This fixed validation category is not a district inference.
  const { district: ignored, ...features } = buildRequest({ ...form, district: 'Արաբկիր' });
  void ignored;
  return { latitude: preset.latitude, longitude: preset.longitude, ...features };
}
function exact(value, keys) {
  return value !== null && typeof value === 'object' && !Array.isArray(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key));
}
export function validateResponse(data, request) {
  const keys = ['input_kind', 'coordinate_based_valuation_supported', 'estimated_monthly_rent_amd', 'currency', 'outcome', 'model_version', 'feature_schema_version', 'selected_model', 'training_provenance', 'uncertainty_available', 'uncertainty_reason', 'verified_fair_market_rent', 'missing_features'];
  const p = data?.training_provenance;
  const expectedMissing = optional.filter(key => request[key] === null);
  if (!exact(data, keys) || data.input_kind !== 'synthetic_only' || data.coordinate_based_valuation_supported !== false ||
      typeof data.estimated_monthly_rent_amd !== 'number' || !Number.isFinite(data.estimated_monthly_rent_amd) || data.estimated_monthly_rent_amd <= 0 ||
      data.currency !== 'AMD' || data.outcome !== 'synthetic_research_estimate' || data.model_version !== 'synthetic-research-1.0.0' || data.feature_schema_version !== '1.0.0' ||
      !['median_baseline', 'linear_regression', 'random_forest'].includes(data.selected_model) || data.uncertainty_available !== false || data.uncertainty_reason !== 'not_estimated' || data.verified_fair_market_rent !== false ||
      !exact(p, ['kind', 'generator_version', 'seed', 'dataset_sha256']) || p.kind !== 'synthetic_only' || p.generator_version !== '1.0.0' || !Number.isSafeInteger(p.seed) || p.seed < 0 || p.seed >= 2 ** 32 || typeof p.dataset_sha256 !== 'string' || !/^[0-9a-f]{64}$/.test(p.dataset_sha256) ||
      !Array.isArray(data.missing_features) || data.missing_features.length !== expectedMissing.length || new Set(data.missing_features).size !== expectedMissing.length || data.missing_features.some(key => !expectedMissing.includes(key))) throw new ResearchError('invalidResponse');
  return structuredClone(data);
}
export function createResearchClient({ fetchImpl = (...args) => globalThis.fetch(...args), configured = transportConfigured } = {}) {
  async function requestJson(endpoint, options, signal, query = '') {
    if (!configured) throw new ResearchError('unavailable');
    const isReview=endpoint===REVIEWS_ENDPOINT || /^\/api\/research\/synthetic\/outlier-reviews\/synthetic-review-[0-9a-f]{64}(?:\/history)?$/.test(endpoint);
    const isInventory=endpoint===INVENTORY_ENDPOINT||/^\/api\/research\/synthetic\/inventory\/synthetic-inventory-[0-9a-f]{64}(?:\/history)?$/.test(endpoint);
    const isWorkflow=/^\/api\/research\/synthetic\/workflow\/(?:summary|attempts(?:\/synthetic-attempt-[A-Za-z0-9_-]{1,70})?)$/.test(endpoint);
    if (!isWorkflow && !isInventory && !isReview && ![ENDPOINT,INTERVAL_ENDPOINT,STATISTICS_ENDPOINT,RISK_ENDPOINT,COORDINATE_ENDPOINT,ONTOLOGY_ENDPOINT].includes(endpoint)) throw new ResearchError('invalidRequest');
    let response;
    try {
      response = await fetchImpl(endpoint + query, { ...options, signal, credentials: 'omit', mode: 'same-origin', cache: 'no-store', redirect: 'error', referrerPolicy: 'no-referrer' });
    } catch (error) { if (error?.name === 'AbortError') throw error; throw new ResearchError('network'); }
    if (signal?.aborted) throw new DOMException('Aborted', 'AbortError');
    if((isReview||isInventory||isWorkflow)&&[403,404,409].includes(response.status))throw new ResearchError({403:'localOnly',404:'notFound',409:'conflict'}[response.status]);
    if (response.status === 422) throw new ResearchError('invalidRequest');
    if (response.status === 503) throw new ResearchError('serviceUnavailable');
    if (!response.ok) throw new ResearchError('server');
    if (response.headers.get('content-type')?.split(';')[0].trim().toLowerCase() !== 'application/json') throw new ResearchError('invalidResponse');
    let data;
    try { data = await response.json(); } catch { throw new ResearchError('invalidResponse'); }
    if (signal?.aborted) throw new DOMException('Aborted', 'AbortError');
    return data;
  }
  return {
    configured,
    async estimateInterval(form,{signal}={}) {
      const payload=buildRequest(form);
      const data=await requestJson(INTERVAL_ENDPOINT,{method:'POST',headers:{Accept:'application/json','Content-Type':'application/json'},body:JSON.stringify(payload)},signal);
      try{return adaptInterval(data,payload);}catch{throw new ResearchError('invalidResponse');}
    },
    async workflowAttempts(filters={}, {signal}={}) {
      let query;try{query='?'+new URLSearchParams(workflowFilters(filters));}catch{throw new ResearchError('validation');}
      const data=await requestJson(WORKFLOW_ENDPOINT+'/attempts',{method:'GET',headers:{Accept:'application/json'}},signal,query);
      try{return adaptWorkflowList(data);}catch{throw new ResearchError('invalidResponse');}
    },
    async workflowAttempt(id,{signal}={}) {
      if(!attemptId(id))throw new ResearchError('validation');
      const data=await requestJson(WORKFLOW_ENDPOINT+'/attempts/'+id,{method:'GET',headers:{Accept:'application/json'}},signal);
      try{const result=adaptWorkflowDetail(data);if(result.attempt.id!==id)throw Error();return result;}catch{throw new ResearchError('invalidResponse');}
    },
    async workflowSummary({signal}={}) {
      const data=await requestJson(WORKFLOW_ENDPOINT+'/summary',{method:'GET',headers:{Accept:'application/json'}},signal);
      try{return adaptWorkflowSummary(data);}catch{throw new ResearchError('invalidResponse');}
    },
    async inventory(filters={}, {signal}={}) {
      let query;try{query='?'+new URLSearchParams(inventoryFilters(filters));}catch{throw new ResearchError('validation');}
      const data=await requestJson(INVENTORY_ENDPOINT,{method:'GET',headers:{Accept:'application/json'}},signal,query);
      try{return adaptInventoryList(data);}catch{throw new ResearchError('invalidResponse');}
    },
    async inventoryDetail(id,{signal}={}) {
      if(!inventoryId(id))throw new ResearchError('validation');
      const data=await requestJson(INVENTORY_ENDPOINT+'/'+id,{method:'GET',headers:{Accept:'application/json'}},signal);
      try{const result=adaptInventoryDetail(data);if(result.listing.id!==id)throw Error();return result;}catch{throw new ResearchError('invalidResponse');}
    },
    async inventoryHistory(id,filters={}, {signal}={}) {
      if(!inventoryId(id)||Object.keys(filters).some(k=>!['limit','offset'].includes(k)))throw new ResearchError('validation');
      let query;try{query='?'+new URLSearchParams(inventoryFilters(filters));}catch{throw new ResearchError('validation');}
      const data=await requestJson(INVENTORY_ENDPOINT+'/'+id+'/history',{method:'GET',headers:{Accept:'application/json'}},signal,query);
      try{const result=adaptInventoryHistory(data);if(result.listing_id!==id)throw Error();return result;}catch{throw new ResearchError('invalidResponse');}
    },
    async reviewQueue(filters={}, {signal}={}) {
      let query;try{query='?'+new URLSearchParams(reviewFilters(filters));}catch{throw new ResearchError('validation');}
      const data=await requestJson(REVIEWS_ENDPOINT,{method:'GET',headers:{Accept:'application/json'}},signal,query);
      try{return adaptReviewList(data);}catch{throw new ResearchError('invalidResponse');}
    },
    async reviewDetail(id,{signal}={}) {
      if(!reviewId(id))throw new ResearchError('validation');
      const data=await requestJson(REVIEWS_ENDPOINT+'/'+id,{method:'GET',headers:{Accept:'application/json'}},signal);
      try{const result=adaptReviewDetail(data);if(result.review.id!==id)throw Error();return result;}catch{throw new ResearchError('invalidResponse');}
    },
    async reviewHistory(id,filters={}, {signal}={}) {
      if(!reviewId(id)||Object.keys(filters).some(k=>!['limit','offset'].includes(k)))throw new ResearchError('validation');
      let query;try{query='?'+new URLSearchParams(reviewFilters(filters));}catch{throw new ResearchError('validation');}
      const data=await requestJson(REVIEWS_ENDPOINT+'/'+id+'/history',{method:'GET',headers:{Accept:'application/json'}},signal,query);
      try{const result=adaptReviewHistory(data);if(result.review_id!==id)throw Error();return result;}catch{throw new ResearchError('invalidResponse');}
    },
    async updateReview(id,body,{signal}={}) {
      if(!reviewId(id))throw new ResearchError('validation');
      const data=await requestJson(REVIEWS_ENDPOINT+'/'+id,{method:'PATCH',headers:{Accept:'application/json','Content-Type':'application/json','X-Rentwise-Synthetic-Review':'local-demo'},body:JSON.stringify(body)},signal);
      try{const result=adaptReviewDetail(data,true);if(result.review.id!==id)throw Error();return result;}catch{throw new ResearchError('invalidResponse');}
    },
    async ontologyExplore(filters = {}, { signal } = {}) {
      let selected;
      try { selected = validateOntologyFilters(filters); } catch { throw new ResearchError('validation'); }
      const params = new URLSearchParams();
      for (const [key,value] of Object.entries(filters)) if (value !== null) params.set(key,String(selected[key]));
      const query = params.size ? '?' + params.toString() : '';
      const data = await requestJson(ONTOLOGY_ENDPOINT, { method: 'GET', headers: { Accept: 'application/json' } }, signal, query);
      try { return adaptOntology(data, filters); } catch { throw new ResearchError('invalidResponse'); }
    },
    async estimate(form, { signal } = {}) {
      const payload = buildRequest(form);
      const data = await requestJson(ENDPOINT, { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify(payload) }, signal);
      return validateResponse(data, payload);
    },
    async coordinateValuation(form, { signal } = {}) {
      const payload = buildCoordinateRequest(form);
      const data = await requestJson(COORDINATE_ENDPOINT, { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify(payload) }, signal);
      try { return adaptCoordinate(data, payload); } catch { throw new ResearchError('invalidResponse'); }
    },
    async riskIndicators({ signal } = {}) {
      const data = await requestJson(RISK_ENDPOINT, { method: 'GET', headers: { Accept: 'application/json' } }, signal);
      try { return adaptRisk(data); } catch { throw new ResearchError('invalidResponse'); }
    },
    async districtStatistics({ signal } = {}) {
      const data = await requestJson(STATISTICS_ENDPOINT, { method: 'GET', headers: { Accept: 'application/json' } }, signal);
      try { return adaptStatistics(data); } catch { throw new ResearchError('invalidResponse'); }
    },
  };
}
export const requestFields = Object.freeze(fields);
