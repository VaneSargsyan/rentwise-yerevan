export const workflowStatuses=['started','succeeded','failed','interrupted'];
export const workflowFixtures=['positive','complete-absence','partial','failed','duplicates','restore','temporary-error'];
export const workflowErrors=['synthetic_source_failed','inventory_execution_failed','inventory_evidence_unavailable','no_inventory_commit'];
export const attemptId=v=>typeof v==='string'&&/^synthetic-attempt-[A-Za-z0-9_-]{1,70}$/.test(v);
const exact=(v,keys)=>v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
const integer=v=>Number.isSafeInteger(v)&&v>=0;
const time=v=>typeof v==='string'&&v.length<=40&&Number.isFinite(Date.parse(v));
const sha=v=>typeof v==='string'&&/^[0-9a-f]{64}$/.test(v);
const fail=()=>{throw Error('invalid_workflow_response');};
export function workflowFilters(filters={}){
 if(!filters||Object.keys(filters).some(k=>!['status','limit','offset'].includes(k)))fail();const {status,limit=20,offset=0}=filters;
 if(status!=null&&!workflowStatuses.includes(status)||!integer(limit)||limit<1||limit>50||!integer(offset)||offset>1000)fail();
 return {...(status==null?{}:{status}),limit,offset};
}
function envelope(d,keys){if(!exact(d,['schema_version','input_kind','operational_authorization','real_data_eligible','manual_execution_only','execution_via_api',...keys])||d.schema_version!=='1.0.0'||d.input_kind!=='synthetic_only'||d.operational_authorization!==false||d.real_data_eligible!==false||d.manual_execution_only!==true||d.execution_via_api!==false)fail();}
function attempt(a){
 const keys=['id','operation_id','retry_of','period','fixture_name','fixture_version','fixture_sha256','fixture_batch_id','observation_at','evaluation_at','status','started_at','finished_at','error_category','summary','reconciled','schema_version','input_kind'];
 if(!exact(a,keys)||!attemptId(a.id)||!/^synthetic-workflow-[0-9a-f]{64}$/.test(a.operation_id)||a.retry_of!==null&&(!attemptId(a.retry_of)||a.retry_of===a.id)||!workflowFixtures.includes(a.fixture_name)||a.fixture_version!=='1.0.0'||!sha(a.fixture_sha256)||!/^synthetic-weekly-batch-[0-9a-f]{64}$/.test(a.fixture_batch_id)||!workflowStatuses.includes(a.status)||!['observation_at','evaluation_at','started_at'].every(k=>time(a[k]))||typeof a.reconciled!=='boolean'||a.schema_version!=='1.0.0'||a.input_kind!=='synthetic_only'||a.error_category!==null&&!workflowErrors.includes(a.error_category))fail();
 const p=a.period;
 if(!exact(p,['id','iso_year','iso_week','timezone','start_at','end_at'])||!Number.isSafeInteger(p.iso_year)||!integer(p.iso_week)||p.iso_week<1||p.iso_week>53||p.id!==String(p.iso_year).padStart(4,'0')+'-W'+String(p.iso_week).padStart(2,'0')||p.timezone!=='Asia/Yerevan'||!time(p.start_at)||!time(p.end_at)||Date.parse(p.end_at)<=Date.parse(p.start_at)||Date.parse(a.observation_at)<Date.parse(p.start_at)||Date.parse(a.observation_at)>=Date.parse(p.end_at)||Date.parse(a.started_at)<Date.parse(a.observation_at)||a.evaluation_at!==a.observation_at)fail();
 if(a.status==='started'?(a.finished_at!==null||a.error_category!==null||a.summary!==null):( !time(a.finished_at)||Date.parse(a.finished_at)<Date.parse(a.started_at)))fail();
 if(a.status==='succeeded'&&(a.error_category!==null||a.summary===null)||a.status==='interrupted'&&(a.summary!==null||!['no_inventory_commit','inventory_evidence_unavailable'].includes(a.error_category))||a.status==='failed'&&!['synthetic_source_failed','inventory_execution_failed'].includes(a.error_category))fail();
 if(a.summary!==null){const s=a.summary,counts=['processed_observations','duplicate_observations','created_inventory','updated_inventory','stale_listings','archived_listings','restored_listings'];if(!exact(s,[...counts,'source_outcome','inventory_commit_reused'])||!counts.every(k=>integer(s[k])&&s[k]<=1000)||!['complete','partial','failed','temporary_error'].includes(s.source_outcome)||typeof s.inventory_commit_reused!=='boolean'||a.status==='succeeded'&&!['complete','partial'].includes(s.source_outcome)||a.status==='failed'&&!['failed','temporary_error'].includes(s.source_outcome))fail();}
}
export function adaptWorkflowList(d){envelope(d,['attempts','total','limit','offset']);workflowFilters({limit:d.limit,offset:d.offset});if(!integer(d.total)||!Array.isArray(d.attempts)||d.attempts.length>d.limit||d.attempts.length>d.total)fail();d.attempts.forEach(attempt);const ids=d.attempts.map(a=>a.id);if(new Set(ids).size!==ids.length)fail();for(let i=1;i<d.attempts.length;i++){const a=d.attempts[i-1],b=d.attempts[i];if(a.started_at>b.started_at||a.started_at===b.started_at&&a.id>b.id)fail();}return structuredClone(d);}
export function adaptWorkflowDetail(d){envelope(d,['attempt']);attempt(d.attempt);return structuredClone(d);}
export function adaptWorkflowSummary(d){envelope(d,['status_counts','total']);if(!exact(d.status_counts,workflowStatuses)||!Object.values(d.status_counts).every(integer)||!integer(d.total)||Object.values(d.status_counts).reduce((a,b)=>a+b,0)!==d.total)fail();return structuredClone(d);}
