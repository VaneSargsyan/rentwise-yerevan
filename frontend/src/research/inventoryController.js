// Independent read controller; it cannot seed, retire or restore records.
export function createInventoryController(client,publish){
 let state={listStatus:'idle',listings:[],total:0,offset:0,status:null,detailStatus:'idle',detail:null,history:null,error:null};
 let active,sequence=0,disposed=false;
 const emit=p=>{state={...state,...p};if(!disposed)publish(state);};
 const start=()=>{active?.abort();active=new AbortController();return {signal:active.signal,version:++sequence};};
 const current=v=>!disposed&&v===sequence;
 return {
  async load(status=state.status,offset=0){if(disposed)return;const {signal,version}=start();emit({listStatus:'loading',listings:[],total:0,offset,status,detail:null,history:null,detailStatus:'idle',error:null});try{const d=await client.inventory({status,limit:20,offset},{signal});if(current(version))emit({listStatus:'success',listings:d.listings,total:d.total});}catch(e){if(current(version)&&e.name!=='AbortError')emit({listStatus:'error',error:e.code||'server'});}},
  async select(id,offset=0){if(disposed)return;const {signal,version}=start();emit({detailStatus:'loading',detail:null,history:null,error:null});try{const [detail,history]=await Promise.all([client.inventoryDetail(id,{signal}),client.inventoryHistory(id,{limit:20,offset},{signal})]);if(history.total!==detail.listing.revision+1)throw {code:'conflict'};if(current(version))emit({detailStatus:'success',detail,history});}catch(e){if(current(version)&&e.name!=='AbortError')emit({detailStatus:'error',error:e.code||'server'});}},
  dispose(){disposed=true;sequence++;active?.abort();},
 };
}
