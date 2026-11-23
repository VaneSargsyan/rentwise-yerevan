import {createEstimateController} from './estimateController.js';
import {buildCoordinateRequest} from '../api/researchClient.js';
export function createCoordinateController(client,publish){
 return createEstimateController({estimate:(form,options)=>client.coordinateValuation(form,options)},publish,form=>{
  buildCoordinateRequest(form);return structuredClone(form);
 });
}
