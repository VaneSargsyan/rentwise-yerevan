import {districts} from '../research/translations.js';
export const reviewStatuses=['pending','under_review','reviewed','dismissed'];
export const reviewTransitions={pending:['under_review','dismissed'],under_review:['reviewed','dismissed'],reviewed:[],dismissed:[]};
export const reviewId=value=>typeof value==='string'&&/^synthetic-review-[0-9a-f]{64}$/.test(value);
const fail=()=>{throw new Error('invalid_review_response');};
const exact=(v,keys)=>v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
const finite=v=>typeof v==='number'&&Number.isFinite(v);
const integer=v=>Number.isSafeInteger(v)&&v>=0;
const time=v=>typeof v==='string'&&v.length<=40&&Number.isFinite(Date.parse(v));
export function safeReviewNote(value){if(value==null)return null;if(typeof value!=='string'||value.length>500||/[@<>]|https?:\/\/|www\.|\d{5,}/i.test(value)||[...value].some(c=>c.charCodeAt(0)<32||c.charCodeAt(0)===127))fail();return value.trim()||null;}
export function reviewFilters(filters={}){
 if(!filters||Object.keys(filters).some(k=>!['status','district','limit','offset'].includes(k)))fail();
 const {status,district,limit=20,offset=0}=filters;
 if(status!=null&&!reviewStatuses.includes(status)||district!=null&&!districts.some(d=>d[0]===district)||!integer(limit)||limit<1||limit>50||!integer(offset)||offset>1000)fail();
 return Object.fromEntries(Object.entries({status,district,limit,offset}).filter(([,v])=>v!=null));
}
export function reviewPatch(current,status,note,request_id){
 if(!reviewId(current?.id)||!reviewTransitions[current.status]?.includes(status)||!integer(current.revision)||typeof request_id!=='string'||!/^[A-Za-z0-9_-]{8,80}$/.test(request_id))fail();
 note=safeReviewNote(note);if(['reviewed','dismissed'].includes(status)&&!note)fail();
 return {status,note,expected_revision:current.revision,request_id};
}
function envelope(data,keys){if(!exact(data,['schema_version','input_kind','operational_authorization','real_data_eligible','authenticated_reviewer',...keys])||data.schema_version!=='1.0.0'||data.input_kind!=='synthetic_only'||data.operational_authorization!==false||data.real_data_eligible!==false||data.authenticated_reviewer!==false)fail();}
function record(r){
 const keys=['id','listing_id','observation_id','run_id','source','input_kind','district','monthly_rent_amd','area_sqm','monthly_rent_per_sqm_amd','currency_provenance','comparison_scope','explanation_code','explanation','indicator_category','fraud_related_evidence_assessed','evidence','detection_method_version','status','revision','created_at','updated_at','reviewer_id','note'];
 if(!exact(r,keys)||!reviewId(r.id)||!/^synthetic:[1-9][0-9]*$/.test(r.listing_id)||!/^synthetic-[A-Za-z0-9_-]+$/.test(r.observation_id)||r.run_id!=='synthetic-run-001'||r.source!=='synthetic'||r.input_kind!=='synthetic_only'||!districts.some(d=>d[0]===r.district)||!['monthly_rent_amd','area_sqm','monthly_rent_per_sqm_amd'].every(k=>finite(r[k])&&r[k]>0)||r.comparison_scope!=='same_district_leave_one_out'||!['above_robust_threshold','below_robust_threshold'].includes(r.explanation_code)||typeof r.explanation!=='string'||r.explanation.length>500||r.indicator_category!=='statistical_price_anomaly'||r.fraud_related_evidence_assessed!==false||r.detection_method_version!=='district-mad-1/risk-1'||!reviewStatuses.includes(r.status)||!integer(r.revision)||!time(r.created_at)||!time(r.updated_at)||!['synthetic-review-seed','synthetic-local-demo-reviewer'].includes(r.reviewer_id))fail();
 safeReviewNote(r.note);
 const c=r.currency_provenance;
 if(!exact(c,['original_currency','original_price','fx_rate','fx_unit','fx_date','fx_source'])||c.original_currency!=='AMD'||typeof c.original_price!=='string'||!Number.isFinite(Number(c.original_price))||Number(c.original_price)!==r.monthly_rent_amd||['fx_rate','fx_unit','fx_date','fx_source'].some(k=>c[k]!==null))fail();
 const e=r.evidence, ek=['classification','score','reference_count','peer_median','peer_mad','lower_threshold','upper_threshold','minimum_peers','score_threshold','group_id','inventory_status','complete_absences'];
 if(!exact(e,ek)||!['unusually_high','unusually_low'].includes(e.classification)||!['score','peer_median','peer_mad','lower_threshold','upper_threshold','score_threshold'].every(k=>finite(e[k]))||!integer(e.reference_count)||e.reference_count<5||e.minimum_peers!==5||e.peer_mad<=0||Math.abs(e.score)<=e.score_threshold||e.score_threshold!==3.5||e.group_id!==null||e.inventory_status!==null||e.complete_absences!==null)fail();
}
function event(e,id){if(!exact(e,['id','review_id','previous_status','new_status','revision','occurred_at','actor_id','note','event_type'])||typeof e.id!=='string'||e.id.length>100||e.review_id!==id||!reviewStatuses.includes(e.new_status)||!integer(e.revision)||!time(e.occurred_at)||!['synthetic-review-seed','synthetic-local-demo-reviewer'].includes(e.actor_id)||!['created','status_change'].includes(e.event_type))fail();safeReviewNote(e.note);if(e.revision===0?(e.previous_status!==null||e.new_status!=='pending'||e.event_type!=='created'):(!reviewTransitions[e.previous_status]?.includes(e.new_status)||e.event_type!=='status_change'))fail();}
export function adaptReviewList(data){envelope(data,['reviews','total','limit','offset']);reviewFilters({limit:data.limit,offset:data.offset});if(!Array.isArray(data.reviews)||data.reviews.length>data.limit||!integer(data.total)||data.total<data.reviews.length)fail();data.reviews.forEach(record);const ids=data.reviews.map(r=>r.id);if(new Set(ids).size!==ids.length||ids.join()!==[...ids].sort().join())fail();return structuredClone(data);}
export function adaptReviewDetail(data,update=false){envelope(data,['review','history','history_total',...(update?['event','replayed']:[])]);record(data.review);if(!Array.isArray(data.history)||data.history.length!==data.history_total||data.history_total!==data.review.revision+1||data.history.length>50)fail();data.history.forEach((e,i)=>{event(e,data.review.id);if(e.revision!==i||i&&e.previous_status!==data.history[i-1].new_status)fail();});const latest=data.history.at(-1);if(latest.new_status!==data.review.status||latest.note!==data.review.note||latest.occurred_at!==data.review.updated_at)fail();if(update){event(data.event,data.review.id);if(typeof data.replayed!=='boolean'||!data.history.some(e=>JSON.stringify(e)===JSON.stringify(data.event)))fail();}return structuredClone(data);}
export function adaptReviewHistory(data){envelope(data,['review_id','events','total','limit','offset']);if(!reviewId(data.review_id)||!integer(data.total)||!Array.isArray(data.events)||data.events.length>data.limit)fail();reviewFilters({limit:data.limit,offset:data.offset});data.events.forEach((e,i)=>{event(e,data.review_id);if(e.revision!==data.offset+i)fail();});return structuredClone(data);}
