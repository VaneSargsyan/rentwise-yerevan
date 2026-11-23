import {coordinatePresets} from '../research/coordinatePresets.js';
const outcomes=['synthetic_research_estimate','outside_coverage','ambiguous_boundary','overlapping_districts','invalid_coordinate','unsupported_geometry','insufficient_evidence','blocked_dependency','insufficient_data'];
const featureNames=['nearest_metro_distance','nearest_university_distance','city_center_distance'];
const optional=['rooms','floor','total_floors'];
const exact=(v,keys)=>v!==null&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
const finite=v=>typeof v==='number'&&Number.isFinite(v);
const count=v=>Number.isSafeInteger(v)&&v>=0;
const codes=v=>Array.isArray(v)&&new Set(v).size===v.length&&v.every(c=>typeof c==='string'&&/^[a-z_]{1,120}$/.test(c));
const hash=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
const nullable=v=>v===null||finite(v);
function reject(){throw new Error('invalid_coordinate_response');}
const reasonLabels={unique_polygon_interior:'cvResolved',synthetic_district_resolved:'cvResolved',geography_not_used_as_model_predictors:'cvContextOnly',
 no_polygon_interior:'cvOutside',point_on_boundary_no_assignment:'cvBoundary',multiple_district_interiors:'cvOverlap',
 missing_server_owned_synthetic_coordinate_provenance:'cvMissingProvenance',missing_coordinate_provenance_or_verification:'cvMissingProvenance',
 coordinate_provenance_hash_mismatch:'cvInvalidCoordinate',coordinate_schema_or_crs_invalid:'cvInvalidCoordinate',
 unverified_coordinate:'cvEvidenceUnavailable',unverified_boundaries:'cvEvidenceUnavailable',invalid_or_unsupported_geometry:'cvUnsupported',
 insufficient_district_sample:'cvInsufficientData',missing_invented_model_category_mapping:'cvInsufficientEvidence'};
function geography(v){
 if(v===null)return null;
 if(!exact(v,['features','value_tier','value_tier_status','coordinate_status','geometry_status','reference_status','feature_schema_version','ontology_version'])||v.value_tier!=='UnassessedLocationTier'||v.value_tier_status!=='uncalibrated_hypothesis_no_distance_thresholds'||v.feature_schema_version!=='1.0.0'||v.ontology_version!=='0.1.0'||
 ['coordinate_status','geometry_status','reference_status'].some(k=>!['synthetic_verified','unavailable'].includes(v[k]))||!Array.isArray(v.features)||v.features.length!==3)reject();
 const seen=new Set();const features=v.features.map(f=>{
  if(!exact(f,['feature','available','distance_km','reference_id','reference_name','unit','method','earth_radius_km','rounding_decimals','used_by_model','verification_status','reason_codes'])||!featureNames.includes(f.feature)||seen.has(f.feature)||typeof f.available!=='boolean'||f.unit!=='km'||f.method!=='straight_line_haversine'||f.earth_radius_km!==6371||f.rounding_decimals!==3||f.used_by_model!==false||!codes(f.reason_codes))reject();
  seen.add(f.feature);
  if(f.available){if(!finite(f.distance_km)||f.distance_km<0||typeof f.reference_id!=='string'||!/^synthetic-[A-Za-z0-9_-]{1,90}$/.test(f.reference_id)||typeof f.reference_name!=='string'||f.reference_name.length>160||f.verification_status!=='synthetic_verified')reject();}
  else if(f.distance_km!==null||f.reference_id!==null||f.reference_name!==null||f.verification_status!=='unavailable')reject();
  // Reference labels are public, but not needed in this translated context view.
  return {feature:f.feature,available:f.available,distanceKm:f.distance_km};
 });
 return{features,coordinateStatus:v.coordinate_status,geometryStatus:v.geometry_status,referenceStatus:v.reference_status};
}
function estimate(v,request){
 if(!exact(v,['outcome','estimated_monthly_rent_amd','currency','selected_model','model_version','feature_schema_version','training_provenance','uncertainty_available','uncertainty_reason','verified_fair_market_rent','missing_features','evaluation'])||v.outcome!=='synthetic_research_estimate'||!finite(v.estimated_monthly_rent_amd)||v.estimated_monthly_rent_amd<=0||v.estimated_monthly_rent_amd>1e12||v.currency!=='AMD'||!['median_baseline','linear_regression','random_forest'].includes(v.selected_model)||v.model_version!=='synthetic-research-1.0.0'||v.feature_schema_version!=='1.0.0'||v.uncertainty_available!==false||v.uncertainty_reason!=='not_estimated'||v.verified_fair_market_rent!==false)reject();
 const expected=optional.filter(k=>request[k]===null);
 if(!Array.isArray(v.missing_features)||new Set(v.missing_features).size!==expected.length||v.missing_features.length!==expected.length||v.missing_features.some(k=>!expected.includes(k)))reject();
 const p=v.training_provenance;
 if(!exact(p,['kind','generator_version','seed','dataset_sha256'])||p.kind!=='synthetic_only'||p.generator_version!=='1.0.0'||!count(p.seed)||p.seed>=2**32||!hash(p.dataset_sha256))reject();
 const e=v.evaluation;
 if(!exact(e,['split','preprocessing_fit','selection','train_records','test_records','train_groups','test_groups','baseline','selected','spatial_validation_available','real_world_accuracy_established'])||e.split!=='GroupShuffleSplit'||e.preprocessing_fit!=='training_only'||e.selection!=='training_only_GroupKFold'||e.spatial_validation_available!==false||e.real_world_accuracy_established!==false||['train_records','test_records','train_groups','test_groups'].some(k=>!count(e[k])))reject();
 for(const m of [e.baseline,e.selected])if(!exact(m,['sample_size','property_groups','mae_amd','rmse_amd','r2','r2_reason'])||!count(m.sample_size)||!count(m.property_groups)||!nullable(m.mae_amd)||!nullable(m.rmse_amd)||!nullable(m.r2)||(m.mae_amd!==null&&m.mae_amd<0)||(m.rmse_amd!==null&&m.rmse_amd<0)||(m.r2_reason!==null&&(typeof m.r2_reason!=='string'||!/^[a-z_]+$/.test(m.r2_reason))))reject();
 return{amount:v.estimated_monthly_rent_amd,model:v.selected_model,modelVersion:v.model_version,featureVersion:v.feature_schema_version,missing:[...v.missing_features]};
}
function statistics(v){
 if(v===null)return null;
 if(!exact(v,['sample_size','median_monthly_rent_per_sqm_amd','monthly_rent_sample_stddev_amd','rent_per_sqm_sample_stddev_amd','relative_rent_per_sqm_index','standard_deviation_ddof','reason_codes'])||!count(v.sample_size)||v.standard_deviation_ddof!==1||!codes(v.reason_codes)||['median_monthly_rent_per_sqm_amd','monthly_rent_sample_stddev_amd','rent_per_sqm_sample_stddev_amd','relative_rent_per_sqm_index'].some(k=>!nullable(v[k])||(v[k]!==null&&v[k]<0))||(v.sample_size<2&&(v.monthly_rent_sample_stddev_amd!==null||v.rent_per_sqm_sample_stddev_amd!==null)))reject();
 return{sampleSize:v.sample_size,medianPerSqm:v.median_monthly_rent_per_sqm_amd,stdRent:v.monthly_rent_sample_stddev_amd,stdPerSqm:v.rent_per_sqm_sample_stddev_amd,index:v.relative_rent_per_sqm_index};
}
function dependencies(v){
 if(v===null)return null;
 const hashes=['membership_sha256','prepared_membership_sha256','dataset_sha256','dependency_sha256','boundary_geometry_sha256','boundary_approval_sha256','reference_approval_sha256'];
 if(!exact(v,['dataset_version',...hashes,'boundary_version','reference_version','statistics_version','outlier_version','evaluated_at'])||v.dataset_version!=='synthetic-coordinate-cohort-1.0.0'||hashes.some(k=>!hash(v[k]))||v.boundary_version!=='1.0.0'||v.reference_version!=='1.0.0'||v.statistics_version!==1||v.outlier_version!==1||typeof v.evaluated_at!=='string'||!/^\d{4}-\d{2}-\d{2}T.*(?:Z|\+00:00)$/.test(v.evaluated_at)||!Number.isFinite(Date.parse(v.evaluated_at)))reject();
 return{datasetVersion:v.dataset_version,boundaryVersion:v.boundary_version,referenceVersion:v.reference_version,evaluatedAt:v.evaluated_at};
}
export function adaptCoordinate(data,request){
 const keys=['schema_version','input_kind','outcome','synthetic_district','model_district_category','geographic_context','estimate','district_statistics','asking_price_comparison','dependencies','missing_features','reason_codes','limitations','operational_authorization','real_data_eligible','coordinate_valuation_enabled','verified_fair_market_rent','synthetic_coordinate_demo'];
 if(!exact(data,keys)||data.schema_version!=='1.0.0'||data.input_kind!=='synthetic_only'||!outcomes.includes(data.outcome)||data.synthetic_coordinate_demo!==true||['operational_authorization','real_data_eligible','coordinate_valuation_enabled','verified_fair_market_rent'].some(k=>data[k]!==false)||!codes(data.reason_codes)||!Array.isArray(data.missing_features)||new Set(data.missing_features).size!==data.missing_features.length||data.missing_features.some(k=>![...optional,'coordinate_provenance'].includes(k))||!codes(data.limitations)||!['invented_coordinates_and_district_mapping_only','distances_are_context_not_trained_predictors','synthetic_metrics_not_real_world_accuracy','no_spatial_generalization_or_uncertainty_claim','not_fair_market_valuation_or_fraud_detection'].every(k=>data.limitations.includes(k))||data.asking_price_comparison!==null)reject();
 const geo=geography(data.geographic_context),stats=statistics(data.district_statistics),deps=dependencies(data.dependencies);
 const resolved=['synthetic_research_estimate','insufficient_data'].includes(data.outcome);
 if(resolved){
  const mapping={'synthetic-district-alpha':'Արաբկիր','synthetic-district-beta':'Կենտրոն'};
  if(!Object.hasOwn(mapping,data.synthetic_district)||mapping[data.synthetic_district]!==data.model_district_category||!geo||!stats||!deps||[geo.coordinateStatus,geo.geometryStatus,geo.referenceStatus].some(s=>s!=='synthetic_verified')||geo.features.some(f=>!f.available))reject();
 }else if(data.synthetic_district!==null||data.model_district_category!==null||data.estimate!==null||stats!==null||deps!==null||(geo&&geo.features.some(f=>f.available)))reject();
 const preset=coordinatePresets.find(p=>p.latitude===request.latitude&&p.longitude===request.longitude);
 if(!preset)reject();
 if(resolved){
  if(['boundary','hole','outside','missing-provenance'].includes(preset.id))reject();
  const expectedReasons=['synthetic_district_resolved','geography_not_used_as_model_predictors',...(data.outcome==='insufficient_data'?['insufficient_district_sample']:[])];
  if(data.reason_codes.length!==expectedReasons.length||expectedReasons.some(code=>!data.reason_codes.includes(code)))reject();
 }
 const prediction=data.outcome==='synthetic_research_estimate'?estimate(data.estimate,request):null;
 if(data.outcome==='synthetic_research_estimate'&&(stats.sampleSize<3||JSON.stringify([...prediction.missing].sort())!==JSON.stringify([...data.missing_features].sort())))reject();
 if(data.outcome==='insufficient_data'&&(data.estimate!==null||stats.sampleSize>=3))reject();
 return{kind:'synthetic_coordinate_demo',outcome:data.outcome,district:data.synthetic_district==='synthetic-district-alpha'?'alpha':data.synthetic_district==='synthetic-district-beta'?'beta':null,
  geography:geo,estimate:prediction,statistics:stats,dependencies:deps,missing:[...data.missing_features],explanations:[...new Set(data.reason_codes.map(code=>reasonLabels[code]||'cvChecksUnavailable'))],
  operationalAuthorization:false,realDataEligible:false,coordinateValuationEnabled:false,verifiedFairMarketRent:false};
}
