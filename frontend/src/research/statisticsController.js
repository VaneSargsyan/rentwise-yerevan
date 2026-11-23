import { ResearchError } from '../api/researchClient.js';

export function createStatisticsController(client,publish) {
  let generation=0,active=null,disposed=false;
  function cancel() { generation++;active?.abort();active=null;if(!disposed)publish({status:'idle',report:null,error:null}); }
  return {
    cancel,
    dispose() {disposed=true;generation++;active?.abort();active=null;},
    async load() {
      if(disposed)return;
      cancel();const current=generation;active=new AbortController();const signal=active.signal;
      publish({status:'loading',report:null,error:null});
      try {
        const report=await client.districtStatistics({signal});
        if(!disposed && current===generation && !signal.aborted)publish({status:'success',report,error:null});
      } catch(error) {
        if(!disposed && current===generation && !signal.aborted)publish(error?.name==='AbortError' ? {status:'idle',report:null,error:null} :
          {status:'error',report:null,error:error instanceof ResearchError ? error.code : 'server'});
      }
    },
  };
}
