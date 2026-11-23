"""Governed, in-memory synthetic coordinate/category demonstration only."""
from copy import deepcopy
import json
import hashlib
from threading import Lock
import math
import pandas as pd
from ..api.coordinate_contracts import CoordinateValuationRequest,CoordinateValuationResponse
from ..datasets.synthetic_coordinate_valuation import fixture,EVALUATED_AT,MAPPING
from ..datasets.preparation import DatasetPreparer
from ..datasets.coordinate_features import compose,unavailable_context
from ..datasets.synthetic_geometry import boundary_sha256,resolve_district
from ..governance.enforcement import EnforcementBoundary,SyntheticCallback,OPERATIONS
from ..governance.readiness import fingerprint,manifest_sha256
from ..governance.geographic_evidence import integrate_geographic_readiness,bundle_sha256
from ..governance.permission_policy import utc
from .rental_ml import _train,_prepare,predict_rent,MODEL_VERSION,FEATURE_SCHEMA_VERSION
from .synthetic_ml import COLUMNS,GENERATOR_VERSION
from .rental_statistics import summarize_rentals,REQUIRED,OPTIONAL
from .rental_outliers import detect_outliers


class DependencyBlocked(Exception):
    def __init__(self,codes):self.codes=sorted(set(codes))


def result_metadata(inputs):
    return dict(schema_version='1.0.0',input_kind='synthetic_only',id='synthetic-coordinate-operation',operation=inputs.operation,
        input_sha256=inputs.input_sha256,observation_ids=[m.observation_id for m in inputs.members],processed_count=len(inputs.members))


def arguments(context,operation,at):
    value=deepcopy(context);request=value['request']
    request.update(operation=operation,purpose=OPERATIONS[operation],evaluated_at=at,coordinate_based=True)
    return dict(request=request,manifest=value['manifest'],source_binding=value['source_binding'],previous_manifest=value.get('previous_manifest'))


def require(gate):
    if gate.report['outcome'] not in ('executed','reused'):raise DependencyBlocked(gate.report['reason_codes'])


class SyntheticCoordinateService:
    """Trusted fixture-only service. Fixed evaluation time is explicit simulation time.

    There is deliberately no external dataset or model argument. Current fixture
    authority is reread on every use. This class is not an operational auth service.
    """
    def __init__(self):
        self._lock=Lock();self.data=fixture();self.evaluated_at=utc(EVALUATED_AT)
        self._boundary=EnforcementBoundary();self._preparer=DatasetPreparer();self._invalid=False
        self._cache={};self.cache_hits=0;self.prediction_count=0
        self.analysis=self.data['batch']['contexts'][0]
        self._geography(self.analysis,'statistical_analysis')
        self.prepared=self._preparer.prepare(self.data['batch'],evaluated_at=self.evaluated_at)
        if self.prepared.report.status!='internally_consistent':raise DependencyBlocked(self.prepared.report.reason_codes)
        self.frame=self._frame()
        self.training=deepcopy(self.analysis);m=self.training['manifest']
        m['id']='synthetic-coordinate-training-authority';self.training['source_binding']['manifest_id']=m['id']
        m['cohorts'][0]['purpose']='ml_training';m['cohorts'][0]['authorization_id']='synthetic-coordinate-training-authorization'
        m['authorizations'][0].update(id='synthetic-coordinate-training-authorization',purpose='ml_training')
        self.training['request'].update(operation='training',purpose='ml_training')
        clean,_=_prepare(self.frame)
        canonical=clean.to_csv(index=False,lineterminator='\n',na_rep='',float_format='%.17g')
        m['cohorts'][0]['dataset_sha256']=hashlib.sha256(canonical.encode()).hexdigest()
        self._geography(self.training,'ml_training')
        held={}
        def train(inputs):
            held['model'],held['report']=_train(self.frame.copy(deep=True),42)
            return result_metadata(inputs)
        require(self._boundary.training(callback=SyntheticCallback(train),**arguments(self.training,'training',self.evaluated_at)))
        self.model=held['model'];self.evaluation=held['report']
        if self.model is None:raise ValueError('research_model_unavailable')
        # Publish only actual completed in-memory training provenance. New root
        # assertions above are synthetic; this append preserves its prior revision.
        previous=deepcopy(m);m['revision']+=1;m['previous_sha256']=manifest_sha256(previous)
        self._register_model(previous)
        self.training['previous_manifest']=previous;self.training['request']['grant_revision']=m['revision']
        self._analysis_receipt=self._gate(self.analysis,'analysis').receipt
        self._serving_receipt=self._gate(self.training,'serving').receipt
        self._initial_dependency=self._dependency_sha()
        self.statistics=summarize_rentals(self.frame.loc[:,REQUIRED+OPTIONAL],**self._stats_args())

    def _frame(self):
        rows=[]
        for row in self.prepared.report.rows:
            rows.append(dict(observation_id=row.member.observation_id,listing_id=row.listing_id,source_id=row.source_id,source='synthetic',is_synthetic=True,
                ingestion_run_id=row.member.run_id,authorization_id=self.analysis['manifest']['cohorts'][0]['authorization_id'],observed_at=row.observed_at,
                district=row.district,area_sqm=row.area_sqm,monthly_rent_amd=row.monthly_rent_amd,rooms=row.rooms,floor=row.floor,total_floors=row.total_floors,
                property_group_id=row.property_group_id,**row.currency_provenance.model_dump()))
        return pd.DataFrame(rows,columns=COLUMNS)

    def _register_model(self,previous):
        m=self.training['manifest'];cohort=m['cohorts'][0]
        if cohort['dataset_sha256']!=self.model.dataset_sha256:
            raise ValueError('pretraining_dataset_binding_mismatch')
        m['models'].append(dict(id='synthetic-model-1',version=MODEL_VERSION,feature_schema_version=FEATURE_SCHEMA_VERSION,cohort_id='synthetic-cohort-1',
            trained_at=self.evaluated_at,valid_until='2026-12-01T00:00:00Z',training_kind='synthetic_only',generator_version=GENERATOR_VERSION,seed=42,
            dataset_sha256=self.model.dataset_sha256,cohort_membership_sha256=cohort['membership_sha256'],geography=deepcopy(cohort['geography'])))
        self.training['request']['model_id']='synthetic-model-1'

    def _gate(self,context,operation,receipt=None):
        args=arguments(context,operation,self.evaluated_at)
        if receipt is None:gate=getattr(self._boundary,operation)(callback=SyntheticCallback(result_metadata),**args)
        else:gate=self._boundary.reuse(receipt,**args)
        require(gate);return gate

    def _geography(self,context,purpose):
        req=deepcopy(self.data['requirements']);req['purpose']=purpose
        checked=integrate_geographic_readiness(self.data['bundle'],req,context['manifest'],evaluated_at=self.evaluated_at,purpose=purpose,
            previous_bundle=self.data['previous_bundle'],previous_readiness_manifest=context.get('previous_manifest'))
        if checked['state']!='eligible':raise DependencyBlocked(checked['reason_codes'])

    def _dependency_sha(self):
        return fingerprint(dict(analysis=self.analysis['manifest'],training=self.training['manifest'],bundle=self.data['bundle'],
            requirements=self.data['requirements'],points=[p for _,p in sorted(self.data['points'].items())],mapping=self.data['mapping'],
            prepared=self.prepared.report.report_sha256,frame=self.frame.to_json(orient='split',double_precision=15),
            model=dict(dataset=self.model.dataset_sha256,seed=self.model.seed,selected=self.model.selected_model),evaluation=self.evaluation))

    def _check(self):
        if self._invalid:raise DependencyBlocked(['cached_dependencies_invalidated'])
        self.evaluated_at=utc(self.evaluated_at)
        self._geography(self.analysis,'statistical_analysis');self._geography(self.training,'public_prediction_serving')
        self._gate(self.analysis,'analysis',self._analysis_receipt);self._gate(self.training,'serving',self._serving_receipt)
        batch=deepcopy(self.data['batch']);batch['contexts']=[deepcopy(self.analysis)]
        batch['contexts'][0]['request']['evaluated_at']=self.evaluated_at
        checked=self._preparer.reuse(self.prepared.lease,batch,evaluated_at=self.evaluated_at)
        if checked['state']!='valid_synthetic_snapshot':raise DependencyBlocked(checked['reason_codes'])
        if self._dependency_sha()!=self._initial_dependency:raise DependencyBlocked(['coordinate_dependency_changed'])
        model_record=self.training['manifest']['models'][0]
        if model_record['dataset_sha256']!=self.model.dataset_sha256 or model_record['version']!=MODEL_VERSION:
            raise DependencyBlocked(['model_training_provenance_mismatch'])

    def _stats_args(self):
        return dict(ingestion_run_id=self.analysis['request']['run_id'],authorization_id=self.analysis['manifest']['cohorts'][0]['authorization_id'],evaluated_at=self.evaluated_at)

    def _metrics(self):
        report=self.evaluation;split=report['split']
        return dict(split='GroupShuffleSplit',selection='training_only_GroupKFold',train_records=split['train_records'],test_records=split['test_records'],
            train_groups=split['train_groups'],test_groups=split['test_groups'],baseline=report['test_metrics']['median_baseline'],selected=report['test_metrics'][report['selected_model']])

    def evaluate(self,value):
        body=CoordinateValuationRequest.model_validate(value.model_dump() if isinstance(value,CoordinateValuationRequest) else value)
        with self._lock:
            try:self._check()
            except DependencyBlocked as error:
                self._invalid=True;self._cache.clear()
                return CoordinateValuationResponse(outcome='blocked_dependency',reason_codes=error.codes,geographic_context=unavailable_context('dependencies_ineligible'))
            except Exception:
                self._invalid=True;self._cache.clear()
                return CoordinateValuationResponse(outcome='blocked_dependency',reason_codes=['dependency_validation_failed_closed'],geographic_context=unavailable_context('dependencies_ineligible'))
            key=fingerprint(body)
            if key in self._cache:
                self.cache_hits+=1
                cached=CoordinateValuationResponse.model_validate_json(self._cache[key])
                data=cached.model_dump()
                if data['dependencies']:data['dependencies']['evaluated_at']=self.evaluated_at
                return CoordinateValuationResponse.model_validate(data)
            point=self.data['points'].get((body.latitude,body.longitude))
            if point is None:return CoordinateValuationResponse(outcome='insufficient_evidence',reason_codes=['missing_server_owned_synthetic_coordinate_provenance'],missing_features=['coordinate_provenance'],geographic_context=unavailable_context('missing_coordinate_provenance'))
            resolution,geo=compose(point,self.data['bundle'])
            if resolution.outcome!='resolved':return CoordinateValuationResponse(outcome=resolution.outcome,reason_codes=resolution.reason_codes,geographic_context=unavailable_context('district_unresolved'))
            category=self.data['mapping'].get(resolution.district_id)
            if category is None:return CoordinateValuationResponse(outcome='insufficient_evidence',reason_codes=['missing_invented_model_category_mapping'])
            features=dict(district=category,**{k:getattr(body,k) for k in ('area_sqm','rooms','floor','total_floors')})
            prediction=predict_rent(self.model,features);amount=prediction['estimated_monthly_rent_amd']
            if amount is None or not math.isfinite(amount) or amount<=0:raise ValueError('research_model_unavailable')
            self.prediction_count+=1
            district=next(d for d in self.statistics['districts'] if d['district']==category)
            summary=dict(sample_size=district['count'],median_monthly_rent_per_sqm_amd=district['monthly_rent_per_sqm_amd']['median'],
                monthly_rent_sample_stddev_amd=district['monthly_rent_amd']['sample_stddev'],rent_per_sqm_sample_stddev_amd=district['monthly_rent_per_sqm_amd']['sample_stddev'],
                relative_rent_per_sqm_index=district['relative_rent_per_sqm_index'],reason_codes=district['reason_codes'])
            comparison=None
            if body.asking_monthly_rent_amd is not None:
                # Target is deliberately outside the reference cohort. Existing
                # leave-one-out removes it from its own threshold automatically.
                peers=self.frame.loc[self.frame.district.eq(category),REQUIRED+OPTIONAL].copy()
                target=dict(observation_id='synthetic-query-target',listing_id='synthetic:999999',source_id='999999',source='synthetic',is_synthetic=True,
                    ingestion_run_id=self.analysis['request']['run_id'],authorization_id=self.analysis['manifest']['cohorts'][0]['authorization_id'],observed_at=self.evaluated_at,
                    district=category,area_sqm=body.area_sqm,monthly_rent_amd=body.asking_monthly_rent_amd,original_currency='AMD',original_price=str(body.asking_monthly_rent_amd),
                    fx_rate=None,fx_unit=None,fx_date=None,fx_source=None)
                out=detect_outliers(pd.concat([peers,pd.DataFrame([target])],ignore_index=True),minimum_peers=5,score_threshold=3.5,**self._stats_args())
                entry=next(r for r in out['results'] if r['observation_id']=='synthetic-query-target')
                from ..api.synthetic_schemas import PriceComparison
                comparison={k:entry[k] for k in PriceComparison.model_fields}
            m=self.training['manifest'];cohort=m['cohorts'][0];binding=cohort['geography']
            deps=dict(dataset_version='synthetic-coordinate-cohort-1.0.0',membership_sha256=cohort['membership_sha256'],
                prepared_membership_sha256=self.prepared.report.membership_sha256,dataset_sha256=self.model.dataset_sha256,dependency_sha256=self._initial_dependency,
                boundary_version=binding['boundary_version'],boundary_geometry_sha256=resolution.geometry_sha256,boundary_approval_sha256=binding['boundary_sha256'],
                reference_version=binding['reference_version'],reference_approval_sha256=binding['reference_sha256'],evaluated_at=self.evaluated_at)
            response=CoordinateValuationResponse(outcome='synthetic_research_estimate' if district['count']>=3 else 'insufficient_data',synthetic_district=resolution.district_id,model_district_category=category,
                geographic_context=geo,estimate=dict(prediction,evaluation=self._metrics()) if district['count']>=3 else None,district_statistics=summary,asking_price_comparison=comparison,
                dependencies=deps,missing_features=prediction['missing_features'],reason_codes=['synthetic_district_resolved','geography_not_used_as_model_predictors']+(['insufficient_district_sample'] if district['count']<3 else []))
            # Check again immediately before returning newly composed/cached data.
            try:self._check()
            except DependencyBlocked as error:
                self._invalid=True;self._cache.clear()
                return CoordinateValuationResponse(outcome='blocked_dependency',reason_codes=error.codes,geographic_context=unavailable_context('dependencies_ineligible'))
            self._cache[key]=response.model_dump_json()
            return response
