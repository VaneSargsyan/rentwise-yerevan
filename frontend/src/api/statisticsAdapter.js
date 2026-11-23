import { districts } from '../research/translations.js';

const metricKeys = ['mean','median','minimum','maximum','sample_stddev'];
const reasonCodes = ['no_records','insufficient_records_for_index','insufficient_city_records_for_index'];
function exact(value, keys) { return value !== null && typeof value === 'object' && !Array.isArray(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value,key)); }
function count(value) { return Number.isSafeInteger(value) && value >= 0; }
function nullablePositive(value) { return value === null || (typeof value === 'number' && Number.isFinite(value) && value > 0); }
function reject() { throw new Error('invalid_statistics_contract'); }
function metrics(value, n) {
  if (!exact(value,metricKeys) || metricKeys.slice(0,4).some(key => !nullablePositive(value[key])) ||
      !(value.sample_stddev === null || (typeof value.sample_stddev === 'number' && Number.isFinite(value.sample_stddev) && value.sample_stddev >= 0)) ||
      (n === 0 && metricKeys.some(key => value[key] !== null)) ||
      (n > 0 && metricKeys.slice(0,4).some(key => value[key] === null)) ||
      ((n < 2) !== (value.sample_stddev === null))) reject();
  const {minimum,maximum,mean,median}=value;
  if ((minimum !== null && maximum !== null && minimum > maximum) || [mean,median].some(v => v !== null && ((minimum !== null && v < minimum) || (maximum !== null && v > maximum)))) reject();
  return {...value};
}
function population(value) {
  if (!count(value.count)) reject();
  return {count:value.count,monthlyRent:metrics(value.monthly_rent_amd,value.count),rentPerSqm:metrics(value.monthly_rent_per_sqm_amd,value.count)};
}
export function adaptStatistics(data) {
  const keys=['input_kind','coordinate_based_valuation_supported','mode','statistics_version','snapshot','unit_of_analysis','input_count','included_count','excluded_count','exclusion_reason_counts','outcome','city','districts','index_definition','reproducibility','limitations','currency_conversion_performed','real_data_authorized','database_accessed','network_accessed','files_written'];
  if (!exact(data,keys) || data.input_kind !== 'synthetic_only' || data.coordinate_based_valuation_supported !== false || data.mode !== 'report-only' || data.statistics_version !== 1 ||
      data.unit_of_analysis !== 'one_observation_per_source_listing_in_selected_run' || !['ready_for_synthetic_descriptive_research','empty'].includes(data.outcome) ||
      ['currency_conversion_performed','real_data_authorized','database_accessed','network_accessed','files_written'].some(key=>data[key] !== false) ||
      ![data.input_count,data.included_count,data.excluded_count].every(count) || data.input_count !== data.included_count+data.excluded_count || (data.outcome === 'empty') !== (data.included_count === 0)) reject();
  const snapshot=data.snapshot;
  if (!exact(snapshot,['ingestion_run_id','authorization_id','evaluated_at']) || ![snapshot.ingestion_run_id,snapshot.authorization_id].every(v=>typeof v === 'string' && /^synthetic-[A-Za-z0-9_-]+$/.test(v)) ||
      typeof snapshot.evaluated_at !== 'string' || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|\+00:00)$/.test(snapshot.evaluated_at) || !Number.isFinite(Date.parse(snapshot.evaluated_at))) reject();
  const definition=data.index_definition;
  if (!exact(definition,['formula','baseline','city_base','minimum_index_records','minimum_count_is_reporting_guard_not_market_threshold']) ||
      definition.formula !== '100 * district_median_monthly_rent_per_sqm_amd / city_median_monthly_rent_per_sqm_amd' || definition.baseline !== 'all_included_observations_in_selected_snapshot' || definition.city_base !== 100 ||
      !Number.isSafeInteger(definition.minimum_index_records) || definition.minimum_index_records < 2 || definition.minimum_count_is_reporting_guard_not_market_threshold !== true) reject();
  const r=data.reproducibility;
  if (!exact(r,['dataset_sha256','pandas_version','rounding_decimals','standard_deviation_ddof','quality_policy_version']) || typeof r.dataset_sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(r.dataset_sha256) ||
      typeof r.pandas_version !== 'string' || !/^\d+\.\d+\.\d+(?:[A-Za-z0-9.+-]*)$/.test(r.pandas_version) || r.rounding_decimals !== 6 || r.standard_deviation_ddof !== 1 || r.quality_policy_version !== 1) reject();
  if (!Array.isArray(data.limitations) || !data.limitations.includes('synthetic_data_only') || !data.limitations.includes('not_a_fair_rent_or_valuation_estimate') || data.limitations.some(v=>typeof v !== 'string' || !/^[a-z_]{1,120}$/.test(v)) ||
      data.exclusion_reason_counts === null || typeof data.exclusion_reason_counts !== 'object' || Array.isArray(data.exclusion_reason_counts) || Object.entries(data.exclusion_reason_counts).some(([key,value])=>!/^[a-z_]{1,120}$/.test(key) || !count(value))) reject();
  if (!exact(data.city,['count','monthly_rent_amd','monthly_rent_per_sqm_amd'])) reject();
  const city=population(data.city);
  if (city.count !== data.included_count || !Array.isArray(data.districts) || !(data.districts.length === 12 || (data.outcome === 'empty' && data.districts.length === 0))) reject();
  const seen=new Set();
  const rows=data.districts.map(row=>{
    if (!exact(row,['district','count','monthly_rent_amd','monthly_rent_per_sqm_amd','relative_rent_per_sqm_index','reason_codes']) || !districts.some(([id])=>id === row.district) || seen.has(row.district) ||
        !nullablePositive(row.relative_rent_per_sqm_index) || !Array.isArray(row.reason_codes) || new Set(row.reason_codes).size !== row.reason_codes.length || row.reason_codes.some(code=>!reasonCodes.includes(code))) reject();
    seen.add(row.district);const summary=population(row);
    const eligible = row.count >= definition.minimum_index_records && city.count >= definition.minimum_index_records;
    if (eligible !== (row.relative_rent_per_sqm_index !== null)) reject();
    return {id:row.district,...summary,index:row.relative_rent_per_sqm_index,reasons:[...row.reason_codes]};
  });
  if (rows.reduce((sum,row)=>sum+row.count,0) !== city.count) reject();
  // Deliberately omit internal run/authorization IDs and raw backend strings.
  return {kind:'synthetic_statistics',outcome:data.outcome === 'empty' ? 'empty' : 'ready',inputCount:data.input_count,includedCount:data.included_count,excludedCount:data.excluded_count,
    evaluatedAt:snapshot.evaluated_at,city,districts:rows,cityBase:100,minimumIndexRecords:definition.minimum_index_records,standardDeviationDdof:1};
}
