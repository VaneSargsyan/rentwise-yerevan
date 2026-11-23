import {createStatisticsController} from './statisticsController.js';

// Reuse cancellation/generation semantics, not another panel's request or dataset.
export function createOntologyController(client,publish){
 return createStatisticsController({districtStatistics:options=>client.ontologyExplore({},options)},publish);
}

export function ontologySelection(report,category,selected){
 const entities=report.entities.filter(e=>category==='all'||e.type===category);
 return {entities,current:selected===null?entities[0]??null:entities.find(e=>e.id===selected)??null};
}
