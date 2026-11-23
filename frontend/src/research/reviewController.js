import {reviewPatch} from '../api/reviewAdapter.js';
export function createReviewController(client,publish,requestId=()=>globalThis.crypto.randomUUID()){
 let state={listStatus:'idle',reviews:[],total:0,offset:0,filters:{},detailStatus:'idle',detail:null,updateStatus:'idle',error:null,message:null};
 let active,sequence=0,disposed=false,pending=null;
 const emit=patch=>{state={...state,...patch};if(!disposed)publish(state);};
 const start=()=>{active?.abort();active=new AbortController();return {signal:active.signal,version:++sequence};};
 const current=v=>!disposed&&v===sequence;
 const failed=(error,v,patch)=>{if(current(v)&&error.name!=='AbortError')emit({...patch,error:error.code||'server'});};
 return {
  async load(filters=state.filters,offset=0){if(state.updateStatus==='loading'||disposed)return;const {signal,version}=start();emit({filters,offset,listStatus:'loading',reviews:[],total:0,detail:null,detailStatus:'idle',error:null,message:null});try{const data=await client.reviewQueue({...filters,limit:20,offset},{signal});if(current(version))emit({reviews:data.reviews,total:data.total,listStatus:'success'});}catch(e){failed(e,version,{listStatus:'error',reviews:[],total:0});}},
  async select(id){if(state.updateStatus==='loading'||disposed)return;const {signal,version}=start();emit({detail:null,detailStatus:'loading',error:null,message:null});try{const data=await client.reviewDetail(id,{signal});if(current(version))emit({detail:data,detailStatus:'success'});}catch(e){failed(e,version,{detailStatus:'error'});}},
  async save(status,note){if(disposed||state.updateStatus==='loading'||!state.detail)return;let body;try{const key=JSON.stringify([state.detail.review.id,state.detail.review.revision,status,note]);if(pending?.key!==key)pending={key,id:requestId()};body=reviewPatch(state.detail.review,status,note,pending.id);}catch{emit({error:'reviewValidation',updateStatus:'error',message:null});return;}
   const {signal,version}=start();const id=state.detail.review.id;emit({updateStatus:'loading',error:null,message:null});try{const data=await client.updateReview(id,body,{signal});if(!current(version))return;pending=null;const matches=(!state.filters.status||state.filters.status===data.review.status)&&(!state.filters.district||state.filters.district===data.review.district);const existed=state.reviews.some(r=>r.id===id);emit({detail:data,updateStatus:'success',reviews:state.reviews.flatMap(r=>r.id===id?(matches?[data.review]:[]):[r]),total:state.total-(existed&&!matches?1:0),message:'saved'});}catch(e){failed(e,version,{updateStatus:'error'});}
  },
  dispose(){disposed=true;sequence++;active?.abort();},
 };
}
