import { buildRequest, ResearchError } from '../api/researchClient.js';

// Sequence checks remain necessary even when a transport ignores AbortSignal.
export function createEstimateController(client, publish, prepare = buildRequest) {
  let generation = 0;
  let active = null;
  let disposed = false;
  function cancel() {
    generation += 1;
    active?.abort(); active = null;
    if (!disposed) publish({ status: 'idle', result: null, error: null });
  }
  return {
    cancel,
    dispose() { disposed = true; generation += 1; active?.abort(); active = null; },
    async submit(form) {
      if (disposed) return;
      cancel(); const current = generation;
      let payload;
      try { payload = prepare(form); }
      catch (error) { publish({ status: 'error', result: null, error: { code: 'validation', fields: error.fields || [] } }); return; }
      active = new AbortController(); const signal = active.signal;
      publish({ status: 'loading', result: null, error: null });
      try {
        const result = await client.estimate(payload, { signal });
        if (!disposed && current === generation && !signal.aborted) publish({ status: 'success', result, error: null });
      } catch (error) {
        if (!disposed && current === generation && !signal.aborted) {
          publish(error?.name === 'AbortError' ? { status: 'idle', result: null, error: null } :
            { status: 'error', result: null, error: { code: error instanceof ResearchError ? error.code : 'server', fields: error instanceof ResearchError ? error.fields : [] } });
        }
      }
    },
  };
}
