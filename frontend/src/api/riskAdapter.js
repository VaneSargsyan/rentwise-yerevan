import {districts} from '../research/translations.js';
import {riskOutcomes,signalCatalog,comparisonReasons,riskFields,evidenceFields} from '../research/riskVocabulary.js';
const exact=(v,keys)=>v!==null&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
const subset=(v,keys)=>v!==null&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).every(k=>keys.includes(k));
const finite=v=>typeof v==='number'&&Number.isFinite(v);
const count=v=>Number.isSafeInteger(v)&&v>=0;
const identity=v=>typeof v==='string'&&/^synthetic-[A-Za-z0-9_-]{1,90}$/.test(v);
const hash=v=>typeof v==='string'&&/^[0-9a-f]{64}$/.test(v);
const time=v=>typeof v==='string'&&/^\d{4}-\d{2}-\d{2}T.*(?:Z|\+00:00)$/.test(v)&&Number.isFinite(Date.parse(v));
function reject(){throw new Error('invalid_risk_contract');}
function codes(v,allowed){return Array.isArray(v)&&new Set(v).size===v.length&&v.every(c=>allowed.includes(c));}
function numericText(v){return finite(v)||(typeof v==='string'&&/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(v)&&Number.isFinite(Number(v)));}
function currency(v){
 if(v===null)return null;
 if(!exact(v,['original_currency','original_price','fx_rate','fx_unit','fx_date','fx_source'])||![null,'AMD','USD'].includes(v.original_currency)||
    ['original_price','fx_rate','fx_unit'].some(k=>v[k]!==null&&!numericText(v[k]))||
    (v.fx_date!==null&&(typeof v.fx_date!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(v.fx_date)))||
    (v.fx_source!==null&&v.fx_source!=='https://api.cba.am/exchangerates.asmx'&&!identity(v.fx_source)))reject();
 // This is the supplied ORIGINAL amount, not reconstructed normalized AMD rent.
 return v.original_currency&&v.original_price!==null?{amount:Number(v.original_price),currency:v.original_currency}:null;
}
function evidence(v){
 if(!subset(v,evidenceFields))reject();
 const numbers=['numeric_value','minimum','maximum','score','floor','total_floors','latitude','longitude','age_days','original_price','tolerance_amd'];
 const counts=['reference_sample_size','maximum_days','observation_occurrences','listing_occurrences'];
 for(const[k,value]of Object.entries(v)){
  if(value===null)continue;
  if(numbers.includes(k)&&!finite(value))reject();
  if(counts.includes(k)&&!count(value))reject();
  if(k==='field'&&!riskFields.includes(value))reject();
  if(k==='fields'&&!codes(value,riskFields))reject();
  if(k==='comparison_scope'&&value!=='same_district_leave_one_out')reject();
  if(k==='reason_codes'&&!codes(value,comparisonReasons))reject();
  if(k==='supported'&&!codes(value,['AMD','USD']))reject();
  if(k==='currency'&&!['AMD','USD'].includes(value))reject();
  if(k==='fx_date'&&(typeof value!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(value)))reject();
 }
 // Coordinates and raw provenance are intentionally excluded from the display DTO.
 return Object.fromEntries(Object.entries(v).filter(([k,value])=>value!==null&&!['latitude','longitude','fx_date'].includes(k)));
}
function comparison(v){
 if(v===null)return null;
 const values=['reference_median_amd_per_sqm','reference_mad_amd_per_sqm','robust_scale_amd_per_sqm','score','lower_threshold_amd_per_sqm','upper_threshold_amd_per_sqm','monthly_rent_per_sqm_amd'];
 if(!exact(v,['classification','comparison_scope','reference_sample_size',...values,'reason_codes'])||!['normal','unusually_high','unusually_low','insufficient_data','invalid_input'].includes(v.classification)||
 v.comparison_scope!=='same_district_leave_one_out'||!count(v.reference_sample_size)||values.some(k=>v[k]!==null&&!finite(v[k]))||!codes(v.reason_codes,comparisonReasons))reject();
 for(const k of ['reference_median_amd_per_sqm','reference_mad_amd_per_sqm','robust_scale_amd_per_sqm','monthly_rent_per_sqm_amd'])if(v[k]!==null&&v[k]<0)reject();
 if(['normal','unusually_high','unusually_low'].includes(v.classification)&&values.some(k=>v[k]===null))reject();
 if(['insufficient_data','invalid_input'].includes(v.classification)&&v.score!==null)reject();
 if(['normal','unusually_high','unusually_low'].includes(v.classification)&&(v.reference_mad_amd_per_sqm<=0||v.robust_scale_amd_per_sqm<=0))reject();
 const expectedReason={normal:'within_robust_threshold',unusually_high:'above_robust_threshold',unusually_low:'below_robust_threshold'}[v.classification];
 if(expectedReason&&(v.reason_codes.length!==1||v.reason_codes[0]!==expectedReason))reject();
 if(v.classification==='insufficient_data'&&(!v.reason_codes.length||v.reason_codes.some(code=>!['insufficient_district_peers','zero_mad_unclassifiable'].includes(code))||v.lower_threshold_amd_per_sqm!==null||v.upper_threshold_amd_per_sqm!==null))reject();
 return structuredClone(v);
}
export function adaptRisk(data){
 const keys=['input_kind','coordinate_based_valuation_supported','mode','rules','snapshot','input_count','candidate_input_count','result_count','excluded_reason_counts','outcome_counts','results','reference_eligible_count','price_reference_sha256','rules_semantics','limitations','currency_conversion_performed','real_data_authorized','database_accessed','network_accessed','files_written','report_sha256'];
 if(!exact(data,keys)||data.input_kind!=='synthetic_only'||data.mode!=='report-only'||data.coordinate_based_valuation_supported!==false||
 ['currency_conversion_performed','real_data_authorized','database_accessed','network_accessed','files_written'].some(k=>data[k]!==false)||
 ![data.input_count,data.candidate_input_count,data.result_count,data.reference_eligible_count].every(count)||!hash(data.price_reference_sha256)||!hash(data.report_sha256)||
 !Array.isArray(data.results)||data.results.length!==data.result_count||data.candidate_input_count>data.input_count||data.result_count>data.candidate_input_count||data.reference_eligible_count>data.result_count||
 !subset(data.excluded_reason_counts,Object.keys(data.excluded_reason_counts||{}))||Object.entries(data.excluded_reason_counts).some(([k,v])=>!/^[a-z_]{1,100}$/.test(k)||!count(v)))reject();
 if(!exact(data.snapshot,['ingestion_run_id','authorization_id','evaluated_at'])||!identity(data.snapshot.ingestion_run_id)||!identity(data.snapshot.authorization_id)||!time(data.snapshot.evaluated_at))reject();
 const rules=data.rules;
 if(!exact(rules,['version','minimum_peers','score_threshold','stale_after_days','maximum_fx_age_days'])||rules.version!==2||!count(rules.minimum_peers)||rules.minimum_peers<3||!finite(rules.score_threshold)||rules.score_threshold<=0||!count(rules.stale_after_days)||rules.stale_after_days<1||!count(rules.maximum_fx_age_days))reject();
 const semantics=data.rules_semantics;
 if(!exact(semantics,['aggregate_score','priority','currency_tolerance_amd','quality_policy_version','reference_coordinates_status','fraud_related_evidence_assessed'])||semantics.aggregate_score!==false||semantics.fraud_related_evidence_assessed!==false||semantics.currency_tolerance_amd!==0.01||semantics.quality_policy_version!==1||semantics.reference_coordinates_status!=='unverified'||
 JSON.stringify(semantics.priority)!==JSON.stringify(['invalid_input','review_recommended','insufficient_evidence','no_detected_indicators']))reject();
 if(!Array.isArray(data.limitations)||!['synthetic_only','not_a_fraud_probability_or_verdict','no_citywide_fallback'].every(v=>data.limitations.includes(v))||data.limitations.some(v=>typeof v!=='string'||!/^[a-z_]{1,120}$/.test(v)))reject();
 const seen=new Set(),totals=Object.fromEntries(riskOutcomes.map(k=>[k,0]));
 const examples=data.results.map((row,index)=>{
  if(!exact(row,['source','source_id','listing_id','observation_id','ingestion_run_id','authorization_id','observed_at','district','currency_provenance','outcome','signals','price_comparison','reason_codes'])||row.source!=='synthetic'||typeof row.source_id!=='string'||!/^[1-9][0-9]{0,15}$/.test(row.source_id)||row.listing_id!==`synthetic:${row.source_id}`||!identity(row.observation_id)||seen.has(row.observation_id)||row.ingestion_run_id!==data.snapshot.ingestion_run_id||row.authorization_id!==data.snapshot.authorization_id||
 (row.observed_at!==null&&!time(row.observed_at))||(row.district!==null&&!districts.some(([id])=>id===row.district))||!riskOutcomes.includes(row.outcome)||!Array.isArray(row.signals)||!codes(row.reason_codes,Object.keys(signalCatalog)))reject();
  seen.add(row.observation_id);totals[row.outcome]++;
  const signals=row.signals.map(signal=>{
   const known=signalCatalog[signal?.code];if(!exact(signal,['code','category','effect','evidence'])||!known||signal.category!==known.category||signal.effect!==known.effect)reject();
   return{code:signal.code,category:signal.category,effect:signal.effect,evidence:evidence(signal.evidence)};
  });
  if(new Set(signals.map(s=>s.code)).size!==signals.length||JSON.stringify([...row.reason_codes].sort())!==JSON.stringify(signals.map(s=>s.code).sort()))reject();
  const effects=signals.map(s=>s.effect);const expected=effects.includes('invalid')?'invalid_input':effects.includes('review')?'review_recommended':effects.includes('missing')?'insufficient_evidence':'no_detected_indicators';
  if(row.outcome!==expected)reject();
  const price=comparison(row.price_comparison);
  if(price&&['normal','unusually_high','unusually_low'].includes(price.classification)&&price.reference_sample_size<rules.minimum_peers)reject();
  if(price?.classification==='unusually_high'&&!signals.some(s=>s.code==='unusually_high_price'))reject();
  if(price?.classification==='unusually_low'&&!signals.some(s=>s.code==='unusually_low_price'))reject();
  if(signals.some(s=>s.code==='unusually_high_price')&&price?.classification!=='unusually_high')reject();
  if(signals.some(s=>s.code==='unusually_low_price')&&price?.classification!=='unusually_low')reject();
  for(const signal of signals.filter(s=>s.category==='statistical_price_anomaly'))if(signal.evidence.score!==price.score||signal.evidence.reference_sample_size!==price.reference_sample_size||signal.evidence.comparison_scope!==price.comparison_scope)reject();
  return{example:index+1,district:row.district,outcome:row.outcome,originalAmount:currency(row.currency_provenance),signals,comparison:price};
 });
 if(!exact(data.outcome_counts,riskOutcomes)||riskOutcomes.some(k=>!count(data.outcome_counts[k])||data.outcome_counts[k]!==totals[k]))reject();
 return{kind:'synthetic_risk_collection',rules:{...rules},counts:{...data.outcome_counts},examples,evaluatedAt:data.snapshot.evaluated_at};
}
