"""Pure deterministic selection; reuses risk/MAD and weekly review contracts."""
from .weekly_contracts import ReviewItem
from .review_lifecycle import price_review_evidence
from ..analytics.synthetic_risk import fixture
from ..analytics.synthetic_rentals import RUN_ID, AUTHORIZATION_ID, EVALUATED_AT
from ..analytics.rental_risk import evaluate_risk
from ..governance.readiness import fingerprint

STATUSES=('pending','under_review','reviewed','dismissed')
TRANSITIONS={'pending':('under_review','dismissed'),'under_review':('reviewed','dismissed'),
             'reviewed':(),'dismissed':()}
ACTOR='synthetic-local-demo-reviewer'


def seed_candidates():
    frame=fixture()
    report=evaluate_risk(frame,ingestion_run_id=RUN_ID,authorization_id=AUTHORIZATION_ID,evaluated_at=EVALUATED_AT)
    originals={r['listing_id']:r for r in frame.to_dict('records')}
    result=[]
    for row in report['results']:
        price=row['price_comparison']
        if row['outcome']!='review_recommended':
            continue
        evidence = price_review_evidence(price, minimum_peers=5, score_threshold=3.5)
        if evidence is None:
            continue
        original=originals[row['listing_id']]
        identity=fingerprint(dict(source='synthetic',listing=row['listing_id']))
        item=ReviewItem(id='synthetic-review-'+identity,case_id='synthetic-case-'+identity,
            source_identity='synthetic-risk-fixture',run_id=RUN_ID,listing_ids=(row['listing_id'],),
            observation_ids=(row['observation_id'],),category='price_anomaly',rule_id='synthetic-district-mad',
            rule_version='1.0.0',reason_codes=tuple(price['reason_codes']),evidence=evidence,
            evidence_sha256=fingerprint(evidence),rule_parameters_sha256=fingerprint(report['rules']),
            dependency_sha256=report['report_sha256'],priority='normal',created_at=EVALUATED_AT)
        result.append(dict(item=item.model_dump(mode='json'),source='synthetic',input_kind='synthetic_only',
            listing_id=row['listing_id'],district=row['district'],monthly_rent_amd=float(original['monthly_rent_amd']),
            area_sqm=float(original['area_sqm']),monthly_rent_per_sqm_amd=price['monthly_rent_per_sqm_amd'],
            currency_provenance=row['currency_provenance'],comparison_scope=price['comparison_scope'],
            explanation_code=price['reason_codes'][0],
            explanation='Synthetic district leave-one-out MAD comparison; statistical review only, not a fraud verdict.',
            detection_method_version='district-mad-1/risk-1'))
    return sorted(result,key=lambda r:r['item']['id'])
