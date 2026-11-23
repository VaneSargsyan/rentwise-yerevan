// Public DTO validation only; no RDF vocabulary/entity data invented in the UI.
export const ontologyCategories=Object.freeze(['apartment','district','metro','university','city_center','value_tier']);
export const ontologyRelations=Object.freeze(['locatedInDistrict','nearestMetro','nearestUniversity','nearbyAmenity','hasValueTier','hasProximityObservation']);
export const ontologyLimitations=Object.freeze(['invented_entities_and_coordinates','district_assignment_is_synthetic','straight_line_not_travel','uncalibrated_value_tiers','real_references_not_loaded']);
const targets={locatedInDistrict:['district'],nearestMetro:['metro'],nearestUniversity:['university'],nearbyAmenity:['metro','university'],hasValueTier:['value_tier'],hasProximityObservation:['metro','university','city_center']};
const prefixes={apartment:'apartment',district:'district',metro:'metro',university:'university',city_center:'center',value_tier:'tier'};
const id=value=>typeof value==='string'&&/^(apartment|district|metro|university|center|tier):[A-Za-z][A-Za-z0-9_-]{0,79}$/.test(value);
const exact=(value,keys)=>value!==null&&typeof value==='object'&&!Array.isArray(value)&&Object.keys(value).length===keys.length&&keys.every(k=>Object.hasOwn(value,k));
const same=(a,b)=>Array.isArray(a)&&a.length===b.length&&a.every((v,i)=>v===b[i]);
const fail=()=>{throw new Error('invalid_ontology_contract');};
function labels(value){
 if(!value||typeof value!=='object'||Array.isArray(value)||Object.keys(value).length===0||Object.keys(value).some(k=>!['hy','en','ru'].includes(k))||Object.values(value).some(v=>typeof v!=='string'||!v.trim()||v.length>120||/@|<|>|\r|\n|https?:|www\.|\d{5,}/i.test(v)))fail();
}
export function ontologyLabel(entity,language){
 for(const lang of [language,'hy','en','ru'])if(entity.labels[lang])return {text:entity.labels[lang],language:lang,fallback:lang!==language};
 return {text:entity.id,language:'en',fallback:true};
}
export function validateOntologyFilters(filters={}){
 if(!filters||typeof filters!=='object'||Array.isArray(filters)||Object.keys(filters).some(k=>!['category','relationship','entity_id','sort','limit'].includes(k)))fail();
 const result={category:'all',relationship:'all',entity_id:null,sort:'id',limit:40,...filters};
 if(!['all',...ontologyCategories].includes(result.category)||!['all',...ontologyRelations].includes(result.relationship)||result.entity_id!==null&&!id(result.entity_id)||result.sort!=='id'||!Number.isInteger(result.limit)||result.limit<1||result.limit>40)fail();
 return result;
}
export function adaptOntology(data,requested={}){
 const fields=['schema_version','input_kind','ontology_version','fixture_version','provenance','graph_sha256','geographic_coordinates_verified','operational_authorization','real_data_eligible','coordinate_valuation_enabled','verified_fair_market_rent','filters','categories','relationship_types','entities','returned_count','total_count','truncated','outcome','limitations'];
 if(!exact(data,fields)||data.schema_version!=='1.0.0'||data.input_kind!=='synthetic_only'||data.ontology_version!=='0.1.0'||data.fixture_version!=='1.0.0'||data.provenance!=='existing_schema_with_invented_explorer_fixture'||typeof data.graph_sha256!=='string'||!/^[0-9a-f]{64}$/.test(data.graph_sha256)||['geographic_coordinates_verified','operational_authorization','real_data_eligible','coordinate_valuation_enabled','verified_fair_market_rent'].some(k=>data[k]!==false)||!same(data.categories,ontologyCategories)||!same(data.relationship_types,ontologyRelations)||!same(data.limitations,ontologyLimitations))fail();
 const wanted=validateOntologyFilters(requested);
 if(!exact(data.filters,Object.keys(wanted))||Object.keys(wanted).some(k=>data.filters[k]!==wanted[k]))fail();
 if(!Array.isArray(data.entities)||data.entities.length>40||data.returned_count!==data.entities.length||!Number.isInteger(data.total_count)||data.total_count<data.returned_count||data.total_count>40||data.returned_count>data.filters.limit||data.truncated!==(data.returned_count<data.total_count)||data.outcome!==(data.returned_count?'ready':'empty'))fail();
 const seen=new Set();let previous='';
 for(const entity of data.entities){
  if(!exact(entity,['id','type','labels','coordinate_status','hypothesis_only','relationships'])||!id(entity.id)||!ontologyCategories.includes(entity.type)||!entity.id.startsWith(prefixes[entity.type]+':')||seen.has(entity.id)||previous&&entity.id<=previous||data.filters.category!=='all'&&entity.type!==data.filters.category||data.filters.entity_id!==null&&entity.id!==data.filters.entity_id||!['synthetic','not_applicable','unavailable'].includes(entity.coordinate_status)||entity.hypothesis_only!==(entity.type==='value_tier')||!Array.isArray(entity.relationships)||entity.relationships.length>12)fail();
  if(entity.type==='apartment'?!['synthetic','unavailable'].includes(entity.coordinate_status):entity.coordinate_status!==(entity.type==='district'||entity.type==='value_tier'?'not_applicable':'synthetic'))fail();
  labels(entity.labels);seen.add(entity.id);previous=entity.id;let prior='';
  for(const relationship of entity.relationships){
   const r=relationship;const proximity=r.type==='hasProximityObservation';
   if(!exact(r,['type','path','target_id','target_type','target_labels','distance_km','unit','method'])||!ontologyRelations.includes(r.type)||data.filters.relationship!=='all'&&r.type!==data.filters.relationship||!id(r.target_id)||!ontologyCategories.includes(r.target_type)||!r.target_id.startsWith(prefixes[r.target_type]+':')||!same(r.path,proximity?['hasProximityObservation','proximityTarget']:[r.type]))fail();
   if(entity.type!=='apartment'||!targets[r.type].includes(r.target_type))fail();
   labels(r.target_labels);
   if(proximity?(typeof r.distance_km!=='number'||!Number.isFinite(r.distance_km)||r.distance_km<0||r.unit!=='km'||r.method!=='Haversine straight-line'):(r.distance_km!==null||r.unit!==null||r.method!==null))fail();
   const key=r.type+'|'+r.target_id;if(prior&&key<=prior)fail();prior=key;
  }
 }
 return structuredClone(data);
}
