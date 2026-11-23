import {createStatisticsController} from './statisticsController.js';

// Share cancellation/generation semantics, not datasets or selection state.
export function createRiskController(client,publish){
 return createStatisticsController({districtStatistics:options=>client.riskIndicators(options)},publish);
}
