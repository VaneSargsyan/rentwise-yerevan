export const groupedViews = {
  'sr-risk-title': ['sr-risk-title', 'rq-title'],
  'sr-ontology-title': ['sr-ontology-title', 'sr-cv-title'],
  'wf-title': ['wf-title', 'iv-title'],
};

const destinations = new Map([
  ['rw-real-estimator', 'sr-estimate-title'],
  ['sr-estimate-title', 'sr-estimate-title'],
  ['research-analysis', 'sr-estimate-title'],
  ['sr-main', 'sr-estimate-title'],
  ['sr-result-title', 'sr-estimate-title'],
  ['map-context', 'map-context'],
  ['sr-stat-title', 'sr-stat-title'],
  ...Object.values(groupedViews).flat().map(id => [id, id]),
]);

export function workspaceRoute(hash) {
  const anchor = hash.slice(1);
  const view = destinations.get(anchor) ?? 'overview';
  const group = Object.keys(groupedViews).find(
    id => groupedViews[id].includes(view)
  ) ?? view;

  return { anchor, view, group };
}
