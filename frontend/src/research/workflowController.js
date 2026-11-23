// History only. No API execution, retry, cleanup, seeding or reconciliation actions.
export function createWorkflowController(client,publish){
 let state={listStatus:'idle',attempts:[],total:0,status:null,offset:0,summary:null,detailStatus:'idle',attempt:null,error:null};
 let active,sequence=0,disposed=false;
 const emit=p=>{state={...state,...p};if(!disposed)publish(state);};
 const start=()=>{active?.abort();active=new AbortController();return {signal:active.signal,version:++sequence};};
 const current=v=>!disposed&&v===sequence;
 return {
  async load(status=state.status,offset=0){if(disposed)return;const {signal,version}=start();emit({listStatus:'loading',attempts:[],total:0,status,offset,summary:null,detailStatus:'idle',attempt:null,error:null});try{const [list,summary]=await Promise.all([client.workflowAttempts({status,limit:20,offset},{signal}),client.workflowSummary({signal})]);if(current(version))emit({listStatus:'success',attempts:list.attempts,total:list.total,summary});}catch(e){if(current(version)&&e.name!=='AbortError')emit({listStatus:'error',error:e.code||'server'});}},
  async select(id){if(disposed)return;const {signal,version}=start();emit({detailStatus:'loading',attempt:null,error:null});try{const d=await client.workflowAttempt(id,{signal});if(current(version))emit({detailStatus:'success',attempt:d.attempt});}catch(e){if(current(version)&&e.name!=='AbortError')emit({detailStatus:'error',error:e.code||'server'});}},
  dispose(){disposed=true;sequence++;active?.abort();},
 };
}
