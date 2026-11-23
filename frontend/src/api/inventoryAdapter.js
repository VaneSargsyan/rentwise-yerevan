import {districts} from '../research/translations.js';
export const inventoryStatuses=['active','temporarily_unavailable','stale_candidate','archived'];
export const inventoryReasons=['listing_observed','listing_restored','explicit_temporary_unavailability','insufficient_restoration_evidence','complete_snapshot_absence','explicit_synthetic_removal','partial_snapshot_no_retirement','failed_snapshot_no_retirement','temporary_error_no_retirement','repeated_complete_absence','explicit_removal_requires_review','qualified_absences_and_minimum_age'];
export const inventoryId=value=>typeof value==='string'&&/^synthetic-inventory-[0-9a-f]{64}$/.test(value);
const token=v=>typeof v==='string'&&/^synthetic-[A-Za-z0-9_-]{1,100}$/.test(v);
const integer=v=>Number.isSafeInteger(v)&&v>=0;
const date=v=>typeof v==='string'&&v.length<=40&&Number.isFinite(Date.parse(v));
const exact=(v,keys)=>v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
const fail=()=>{throw Error('invalid_inventory_response');};
export function inventoryFilters(filters={}){
 if(!filters||Object.keys(filters).some(k=>!['status','limit','offset'].includes(k)))fail();
 const {status,limit=20,offset=0}=filters;
 if(status!=null&&!inventoryStatuses.includes(status)||!integer(limit)||limit<1||limit>50||!integer(offset)||offset>1000)fail();
 return {...(status==null?{}:{status}),limit,offset};
}
function envelope(d,keys){if(!exact(d,['schema_version','input_kind','operational_authorization','real_data_eligible','mutable_via_api',...keys])||d.schema_version!=='1.0.0'||d.input_kind!=='synthetic_only'||d.operational_authorization!==false||d.real_data_eligible!==false||d.mutable_via_api!==false)fail();}
function record(r){
 const keys=['id','source','source_identity','source_listing_id','input_kind','district','monthly_rent_amd','area_sqm','original_currency','original_amount','status','created_at','updated_at','last_seen_at','last_successful_observation_id','last_successful_batch_id','material_sha256','absence_dates','explicit_removal','last_cleanup_evidence','last_evidence_at','last_batch_id','last_evidence_reference','revision','last_reason','policy_version'];
 if(!exact(r,keys)||!inventoryId(r.id)||r.source!=='synthetic'||r.source_identity!=='synthetic-inventory-demo'||!/^[1-9][0-9]{0,15}$/.test(r.source_listing_id)||r.input_kind!=='synthetic_only'||!districts.some(d=>d[0]===r.district)||!['monthly_rent_amd','area_sqm','original_amount'].every(k=>typeof r[k]==='number'&&Number.isFinite(r[k])&&r[k]>0)||r.original_currency!=='AMD'||r.original_amount!==r.monthly_rent_amd||!inventoryStatuses.includes(r.status)||!integer(r.revision)||r.policy_version!=='1.0.0'||!inventoryReasons.includes(r.last_reason)||!['created_at','updated_at','last_seen_at','last_evidence_at'].every(k=>date(r[k]))||!['last_successful_observation_id','last_successful_batch_id','last_batch_id','last_evidence_reference'].every(k=>token(r[k]))||r.last_cleanup_evidence!==null&&!token(r.last_cleanup_evidence)||!/^[0-9a-f]{64}$/.test(r.material_sha256)||typeof r.explicit_removal!=='boolean'||!Array.isArray(r.absence_dates)||r.absence_dates.some(v=>typeof v!=='string'||!/^\d{4}-\d\d-\d\d$/.test(v))||r.absence_dates.some((v,i)=>i&&v<=r.absence_dates[i-1])||Date.parse(r.last_seen_at)>Date.parse(r.last_evidence_at)||Date.parse(r.updated_at)<Date.parse(r.last_evidence_at))fail();
}
export function adaptInventoryList(d){envelope(d,['listings','total','limit','offset']);inventoryFilters({limit:d.limit,offset:d.offset});if(!integer(d.total)||!Array.isArray(d.listings)||d.listings.length>d.limit||d.listings.length>d.total)fail();d.listings.forEach(record);const ids=d.listings.map(r=>r.id);if(new Set(ids).size!==ids.length||ids.join()!==[...ids].sort().join())fail();return structuredClone(d);}
export function adaptInventoryDetail(d){envelope(d,['listing']);record(d.listing);return structuredClone(d);}
export function adaptInventoryHistory(d){envelope(d,['listing_id','events','total','limit','offset']);inventoryFilters({limit:d.limit,offset:d.offset});if(!inventoryId(d.listing_id)||!integer(d.total)||!Array.isArray(d.events)||d.events.length>d.limit||d.events.length>d.total)fail();for(const [i,e]of d.events.entries()){
 if(!exact(e,['id','listing_id','revision','previous_status','new_status','reason','occurred_at','evidence_reference','operation_id'])||!token(e.id)||e.listing_id!==d.listing_id||e.revision!==i+d.offset||!inventoryStatuses.includes(e.new_status)||!inventoryReasons.includes(e.reason)||!date(e.occurred_at)||!token(e.evidence_reference)||!token(e.operation_id)||(e.revision===0?e.previous_status!==null:!inventoryStatuses.includes(e.previous_status)))fail();
 }return structuredClone(d);}
