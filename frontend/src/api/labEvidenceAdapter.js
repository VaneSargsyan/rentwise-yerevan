export function validLabEvidence(kind, data) {
  if (!data || (data.input_kind ?? data.training_kind) !== 'synthetic_only') return false;
  if (kind === 'parsing') return Array.isArray(data.examples)
    && ['discovered', 'accepted', 'quarantined', 'imported'].every(key => Number.isInteger(data[key]) && data[key] >= 0)
    && data.examples.length === data.accepted + data.quarantined;
  if (kind === 'schedule') return ['available', 'unavailable'].includes(data.journal_status)
    && (data.last_success === null || (typeof data.last_success?.at === 'string' && Number.isFinite(Date.parse(data.last_success.at))))
    && data.scheduler_status === 'example_only' && data.next_run === null;
  return kind === 'pipeline' && typeof data.versions?.pandas === 'string'
    && typeof data.versions?.sklearn === 'string'
    && ['median_baseline', 'linear_regression', 'random_forest'].every(key => data.test_metrics?.[key]);
}
