// Version 1 structured codes only. Unknown future signals require explicit review.
export const riskOutcomes=['no_detected_indicators','review_recommended','insufficient_evidence','invalid_input'];
export const comparisonReasons=['within_robust_threshold','above_robust_threshold','below_robust_threshold','insufficient_district_peers','zero_mad_unclassifiable',
  'invalid_area_sqm','invalid_monthly_rent_amd','outside_quality_policy_area_sqm','outside_quality_policy_monthly_rent_amd','outside_quality_policy_rent_per_sqm','duplicate_observation_or_listing'];
export const signalCatalog={};
function add(codes,category,effect,title,explanation){for(const code of codes)signalCatalog[code]={category,effect,title,explanation};}
add(['unusually_high_price'],'statistical_price_anomaly','review','riHigh','riPriceExplanation');
add(['unusually_low_price'],'statistical_price_anomaly','review','riLow','riPriceExplanation');
add(['price_comparison_unavailable'],'evidence_gap','missing','riComparisonMissing','riComparisonExplanation');
add(['invalid_area_sqm','invalid_monthly_rent_amd','invalid_original_price','invalid_fx_rate','invalid_fx_unit','nonpositive_original_price'],'data_quality','invalid','riInvalidValue','riInvalidExplanation');
add(['outside_quality_policy_area_sqm','outside_quality_policy_monthly_rent_amd','outside_quality_policy_rent_per_sqm'],'data_quality','invalid','riQualityBounds','riQualityExplanation');
add(['duplicate_observation_or_listing'],'data_quality','invalid','riDuplicate','riDuplicateExplanation');
add(['future_observation','invalid_observation_timestamp'],'data_quality','invalid','riTimestamp','riTimestampExplanation');
add(['stale_observation'],'data_quality','review','riStale','riStaleExplanation');
add(['unknown_district'],'data_quality','invalid','riDistrictMissing','riDistrictExplanation');
add(['missing_floor_evidence','missing_currency_evidence','missing_original_price','missing_usd_conversion_evidence'],'data_quality','missing','riMissingMetadata','riMetadataExplanation');
add(['inconsistent_floor'],'data_quality','invalid','riFloorConflict','riFloorExplanation');
add(['missing_apartment_coordinates'],'data_quality','missing','riGeographyMissing','riGeographyExplanation');
add(['invalid_apartment_coordinates','apartment_outside_yerevan_envelope'],'data_quality','review','riGeographyIssue','riGeographyExplanation');
add(['unsupported_currency','invalid_fx_date','invalid_fx_source','unexpected_amd_fx_evidence','currency_amount_mismatch','future_fx_date'],'data_quality','invalid','riCurrencyIssue','riCurrencyExplanation');
add(['stale_fx_evidence'],'data_quality','review','riCurrencyStale','riCurrencyStaleExplanation');
export const riskFields=['area_sqm','monthly_rent_amd','original_currency','original_price','fx_rate','fx_unit','fx_date','fx_source','floor','total_floors','observed_at'];
export const evidenceFields=['field','fields','numeric_value','minimum','maximum','score','reference_sample_size','comparison_scope','reason_codes','floor','total_floors','latitude','longitude','age_days','maximum_days','observation_occurrences','listing_occurrences','supported','original_price','currency','tolerance_amd','fx_date'];
