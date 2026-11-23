"""Explicit, offline synthetic weekly transactions. No persistence, scheduler or I/O."""
from copy import deepcopy
from collections import Counter
import json
import pandas as pd
from .weekly_contracts import WeeklyJob,SourceSnapshot,WeeklyState,CommitRecord,Attempt,InventoryEntry,InventoryTransition
from .preparation_contracts import AuthorizationContext,PreparationRequest
from .preparation import DatasetPreparer
from .weekly_schedule import validate_slot
from .inventory_lifecycle import stage_inventory
from .review_lifecycle import make_item,merge_reviews,reviewer_action,invalidate_reviews,status
from ..governance.enforcement import EnforcementBoundary,SyntheticCallback,OPERATIONS
from ..governance.readiness import fingerprint,membership_sha256
from ..analytics.rental_statistics import summarize_rentals,REQUIRED,OPTIONAL
from ..analytics.rental_outliers import detect_outliers
from ..analytics.rental_risk import evaluate_risk,RiskRules

FLAGS=dict(operational_authorization=False,real_data_eligible=False,coordinate_valuation_enabled=False)


def payload_sha256(candidates):
    return fingerprint(sorted((c.model_dump(mode='json') if hasattr(c,'model_dump') else c for c in candidates),key=fingerprint))


def dependency_sha256(context):
    data=context.model_dump(mode='json') if hasattr(context,'model_dump') else deepcopy(context)
    data['request'].pop('evaluated_at',None)
    return fingerprint(data)


def job_sha256(job):
    data=job.model_dump(mode='json');data.pop('execution_at')
    data['preparation_template'].pop('prepared_at')
    data['preparation_template']['candidates']=sorted(data['preparation_template']['candidates'],key=fingerprint)
    for context in data['preparation_template']['contexts']:
        context['request'].pop('evaluated_at',None)
    return fingerprint(data)


class Refused(Exception):
    def __init__(self,*codes):self.codes=tuple(sorted(set(codes)))


def _result(inputs):
    return dict(schema_version='1.0.0',input_kind='synthetic_only',id='synthetic-weekly-operation',operation=inputs.operation,
        input_sha256=inputs.input_sha256,observation_ids=[m.observation_id for m in inputs.members],processed_count=len(inputs.members))


def _arguments(context,operation,at):
    request=context.request.model_dump(mode='json')
    request.update(operation=operation,purpose=OPERATIONS[operation],evaluated_at=at)
    if operation=='collection':request['members']=[]
    return dict(request=request,manifest=context.manifest,source_binding=context.source_binding,previous_manifest=context.previous_manifest)


def _require(execution):
    if execution.report['outcome'] not in ('executed','reused'):
        raise Refused(*(execution.report['reason_codes'] or ['operation_not_authorized']))


class WeeklyEngine:
    """Single-threaded synthetic transaction coordinator; injected adapters are trusted code.

    Provider.snapshot(at) MUST supply current authority, including adverse events.
    Frozen manifests alone cannot discover a real revocation. No real adapters exist.
    """
    def __init__(self):
        self._state=WeeklyState();self._boundary=EnforcementBoundary();self._preparer=DatasetPreparer()
        self._cache={};self._intents={};self._last_slot={};self._attempts=[];self._adverse_history={}

    @property
    def state(self):return WeeklyState.model_validate_json(self._state.model_dump_json())

    @property
    def attempts(self):return tuple(self._attempts)

    def audit(self):
        state=self._state.model_dump(mode='json')
        state['reviews']=[dict(e.model_dump(mode='json'),current_status=status(e)) for e in self._state.reviews]
        return dict(schema_version='1.0.0',input_kind='synthetic_only',state=state,
            attempts=[a.model_dump(mode='json') for a in self._attempts],review_status_counts=dict(sorted(Counter(status(e) for e in self._state.reviews).items())),**FLAGS)

    def _context(self,job,provider):
        if getattr(provider,'synthetic_only',None) is not True:raise Refused('synthetic_authority_provider_required')
        contexts=tuple(AuthorizationContext.model_validate(c) for c in provider.snapshot(job.execution_at))
        if len(contexts)!=1:raise Refused('single_exact_run_context_required')
        c=contexts[0]
        if not c.request or not c.manifest or not c.source_binding:raise Refused('missing_authorization_context')
        r=c.request
        if (r.source_identity!=job.source_identity or r.run_id!=job.run_id or r.cohort_id!=job.cohort_id
                or r.evaluated_at!=job.execution_at or r.operation!='analysis' or r.purpose!=OPERATIONS['analysis']):
            raise Refused('job_authorization_context_mismatch')
        if membership_sha256(r.members)!=job.source_membership_sha256:raise Refused('job_membership_hash_mismatch')
        # Across weekly manifest roots, remembered adverse events cannot disappear.
        # A trusted current provider must carry source-wide append-only history.
        adverse={fingerprint(event) for event in tuple(c.manifest.permission_events)+tuple(c.manifest.observation_events)
                 if event.recorded_at<=job.execution_at and event.effective_at<=job.execution_at}
        remembered=self._adverse_history.get(job.source_identity,set())
        if not remembered<=adverse:raise Refused('adverse_history_rollback')
        self._adverse_history[job.source_identity]=remembered|adverse
        return c

    def _refresh(self,job,provider,receipts,batch,lease):
        current=self._context(job,provider)
        failures=set()
        for operation,receipt in receipts.items():
            gate=self._boundary.reuse(receipt,**_arguments(current,operation,job.execution_at))
            if gate.report['outcome']!='reused':failures.update(gate.report['reason_codes'] or ['operation_not_authorized'])
        if failures:raise Refused(*failures)
        if dependency_sha256(current)!=job.dependency_sha256:raise Refused('dependency_changed')
        fresh=batch.model_dump(mode='json');fresh['contexts']=[current.model_dump(mode='json')]
        checked=self._preparer.reuse(lease,fresh,evaluated_at=job.execution_at)
        if checked['state']!='valid_synthetic_snapshot':raise Refused(*checked['reason_codes'])
        return current

    def run(self,value,adapter,provider,*,fail_at=None,before_commit=None):
        """Return data only after complete staging, fresh checks and a single state swap."""
        before=self._state;before_sha=fingerprint(before);job=None
        try:
            job=WeeklyJob.model_validate(value.model_dump(mode='json') if isinstance(value,WeeklyJob) else value)
            if not validate_slot(job.scheduled_at,job.schedule) or job.execution_at<job.scheduled_at:
                raise Refused('invalid_scheduled_slot_or_execution_time')
            digest=job_sha256(job)
            if job.run_id in self._intents and self._intents[job.run_id]!=digest:raise Refused('run_id_conflict')
            self._intents[job.run_id]=digest
            context=self._context(job,provider)
            if job.run_id in self._cache:
                cached=self._cache[job.run_id]
                self._refresh(job,provider,cached['receipts'],cached['batch'],cached['lease'])
                return self._finish(job,before_sha,'idempotent_replay',[],json.loads(cached['publication']),revalidated_at=job.execution_at)
            if dependency_sha256(context)!=job.dependency_sha256:raise Refused('dependency_changed')
            if job.source_identity in self._last_slot and job.scheduled_at<=self._last_slot[job.source_identity]:
                raise Refused('coverage_slot_already_committed_or_out_of_order')
            if getattr(adapter,'synthetic_only',None) is not True:raise Refused('synthetic_source_adapter_required')
            held={}
            def capture(inputs):
                held['snapshot']=SourceSnapshot.model_validate_json(json.dumps(adapter.read(),allow_nan=False))
                return _result(inputs)
            collection=self._boundary.collection(callback=SyntheticCallback(capture),**_arguments(context,'collection',job.execution_at))
            _require(collection)
            snapshot=held['snapshot']
            registered_run=next((r for r in context.manifest.runs if r.id==job.run_id),None)
            if registered_run is None or snapshot.captured_at!=registered_run.observed_at or snapshot.captured_at!=job.preparation_template.window_end:
                raise Refused('capture_run_timestamp_mismatch')
            if snapshot.outcome!='available':raise Refused('synthetic_source_failure')
            if not snapshot.complete or snapshot.coverage_evidence_id is None:raise Refused('incomplete_source_coverage')
            if (snapshot.source_identity!=job.source_identity or snapshot.run_id!=job.run_id or snapshot.coverage_id!=job.coverage_id
                    or snapshot.coverage_version!=job.coverage_version or snapshot.captured_at>job.execution_at):
                raise Refused('source_snapshot_context_mismatch')
            if fingerprint(snapshot.model_dump(mode='json'))!=job.source_snapshot_sha256:raise Refused('source_snapshot_hash_mismatch')
            if payload_sha256(snapshot.candidates)!=job.source_payload_sha256:raise Refused('source_payload_hash_mismatch')
            if payload_sha256(job.preparation_template.candidates)!=job.source_payload_sha256:raise Refused('planned_payload_hash_mismatch')
            if fail_at=='after_source':raise Refused('injected_failure_after_source')
            receipts={'collection':collection.receipt}
            for operation in ('storage','analysis'):
                gate=getattr(self._boundary,operation)(callback=SyntheticCallback(_result),**_arguments(context,operation,job.execution_at))
                _require(gate);receipts[operation]=gate.receipt
            raw=job.preparation_template.model_dump(mode='json')
            raw.update(prepared_at=job.execution_at,contexts=[context.model_dump(mode='json')],candidates=[c.model_dump(mode='json') for c in snapshot.candidates])
            batch=PreparationRequest.model_validate(raw)
            if batch.rules.version!=job.preparation_rules_version:raise Refused('preparation_policy_version_mismatch')
            prepared=self._preparer.prepare(batch,evaluated_at=job.execution_at)
            if prepared.report.status!='internally_consistent' or prepared.lease is None:
                raise Refused('preparation_not_eligible',*prepared.report.reason_codes)
            report=prepared.report
            if not report.rows:raise Refused('empty_eligible_cohort')
            if fail_at=='after_preparation':raise Refused('injected_failure_after_preparation')
            cohort=next(c for c in context.manifest.cohorts if c.id==job.cohort_id)
            records=[]
            for row in report.rows:
                records.append(dict(observation_id=row.member.observation_id,listing_id=row.listing_id,source_id=row.source_id,source='synthetic',
                    is_synthetic=True,ingestion_run_id=job.run_id,authorization_id=cohort.authorization_id,observed_at=row.observed_at,
                    district=row.district,area_sqm=row.area_sqm,monthly_rent_amd=row.monthly_rent_amd,**row.currency_provenance.model_dump()))
            frame=pd.DataFrame(records,columns=REQUIRED+OPTIONAL)
            args=dict(ingestion_run_id=job.run_id,authorization_id=cohort.authorization_id,evaluated_at=job.execution_at)
            statistics=summarize_rentals(frame,minimum_index_records=job.analytics.minimum_index_records,**args)
            outliers=detect_outliers(frame,minimum_peers=job.analytics.minimum_peers,score_threshold=job.analytics.score_threshold,**args)
            riskframe=frame.copy()
            riskframe['floor']=[row.floor for row in report.rows];riskframe['total_floors']=[row.total_floors for row in report.rows]
            riskframe['latitude']=None;riskframe['longitude']=None
            risks=evaluate_risk(riskframe,rules=RiskRules(minimum_peers=job.analytics.minimum_peers,score_threshold=job.analytics.score_threshold),**args)
            inventory,transitions,conflicts=stage_inventory(before.inventory,snapshot,report,job)
            items=self._review_items(job,report,outliers,risks,conflicts,inventory)
            reviews=merge_reviews(before.reviews,items,job.execution_at)
            publication=dict(schema_version='1.0.0',input_kind='synthetic_only',job_id=job.id,run_id=job.run_id,cohort_id=job.cohort_id,
                scheduled_at=job.scheduled_at,execution_at=job.execution_at,source_membership_sha256=job.source_membership_sha256,
                prepared_membership_sha256=report.membership_sha256,dependency_sha256=job.dependency_sha256,
                preparation=report.model_dump(mode='json'),statistics=statistics,outliers=outliers,risk_indicators=risks,
                inventory_before=dict(sorted(Counter(e.status for e in before.inventory).items())),
                inventory_after=dict(sorted(Counter(e.status for e in inventory).items())),
                transitions=[t.model_dump(mode='json') for t in transitions],new_review_ids=sorted({i.id for i in items}),
                review_count=len(reviews),review_status_counts=dict(sorted(Counter(status(e) for e in reviews).items())),**FLAGS)
            publication_json=json.dumps(publication,sort_keys=True,ensure_ascii=False,allow_nan=False)
            if before_commit:before_commit()
            self._refresh(job,provider,receipts,batch,prepared.lease)
            if self._state is not before:raise Refused('concurrent_state_change')
            if fail_at in ('before_commit','commit'):raise Refused('injected_commit_failure')
            commit=CommitRecord(run_id=job.run_id,job_id=job.id,job_sha256=digest,source_sha256=fingerprint(snapshot.model_dump(mode='json')),publication_sha256=fingerprint(publication))
            staged=WeeklyState(version=before.version+1,inventory=inventory,transitions=before.transitions+transitions,reviews=reviews,commits=before.commits+(commit,))
            # Every potentially failing calculation/validation precedes publication.
            self._cache[job.run_id]=dict(publication=publication_json,receipts=receipts,batch=batch,lease=prepared.lease)
            self._last_slot[job.source_identity]=job.scheduled_at
            self._state=staged
            return self._finish(job,before_sha,'committed',[],publication)
        except Refused as error:return self._finish(job,before_sha,'blocked',error.codes,None)
        except Exception:return self._finish(job,before_sha,'failed',['weekly_execution_failed_closed'],None)

    def _finish(self,job,before_sha,outcome,codes,publication,**extra):
        audit=Attempt(id='synthetic-attempt-'+str(len(self._attempts)+1),run_id=job.run_id if job else None,job_id=job.id if job else None,
            execution_at=job.execution_at if job else None,outcome=outcome,reason_codes=tuple(sorted(set(codes))),
            before_state_sha256=before_sha,after_state_sha256=fingerprint(self._state))
        self._attempts.append(audit)
        return dict(schema_version='1.0.0',input_kind='synthetic_only',outcome=outcome,reason_codes=list(audit.reason_codes),
            publication=publication,audit=audit.model_dump(mode='json'),**extra,**FLAGS)

    def _review_items(self,job,report,outliers,risks,conflicts,inventory):
        items=[];lookup={d.observation_id:d.listing_id for d in report.decisions}
        def add(category,listings,obs,rule,codes,evidence=None,priority='normal'):
            items.append(make_item(job,category,listings,obs,'synthetic-rule-'+rule,codes,evidence or {},job.dependency_sha256,priority))
        for group in report.groups:
            if group.classification in ('possible_duplicate','insufficient_evidence') or group.evidence_category=='conflicting':
                category='identity_conflict' if group.evidence_category=='conflicting' else 'possible_duplicate' if group.classification=='possible_duplicate' else 'data_quality'
                add(category,[lookup[o] for o in group.observation_ids],group.observation_ids,'property-identity',group.reason_codes,dict(group_id=group.id))
        for decision in report.decisions:
            if decision.decision=='excluded' and any(c not in ('older_listing_observation','duplicate_physical_property_representative') for c in decision.reason_codes):
                add('data_quality',[decision.listing_id],[decision.observation_id],'preparation-quality',decision.reason_codes)
        for entry in outliers['results']:
            if entry['classification'] in ('unusually_low','unusually_high'):
                add('price_anomaly',[entry['listing_id']],[entry['observation_id']],'district-loo-mad',entry['reason_codes'],dict(
                    classification=entry['classification'],score=entry['score'],reference_count=entry['reference_sample_size'],
                    peer_median=entry['reference_median_amd_per_sqm'],peer_mad=entry['reference_mad_amd_per_sqm'],
                    lower_threshold=entry['lower_threshold_amd_per_sqm'],upper_threshold=entry['upper_threshold_amd_per_sqm'],
                    minimum_peers=job.analytics.minimum_peers,score_threshold=job.analytics.score_threshold))
        for entry in risks['results']:
            for signal in entry['signals']:
                if signal['category']=='statistical_price_anomaly':continue
                geo='coordinate' in signal['code']
                add('geographic_evidence' if geo else 'data_quality',[entry['listing_id']],[entry['observation_id']],
                    'risk-'+signal['code'],[signal['code']],priority='info' if signal['effect']=='missing' else 'normal')
        for row in report.rows:
            if row.coordinate_state=='unverified':add('geographic_evidence',[row.listing_id],[row.member.observation_id],
                'unverified-coordinate',['unverified_apartment_coordinates'],priority='info')
        for listing,code in conflicts:
            entry=next((e for e in inventory if e.listing_id==listing and e.source_identity==job.source_identity),None)
            add('inventory',[listing],entry.observation_ids if entry else (), 'inventory-conflict',[code],
                dict(inventory_status=entry.status,complete_absences=len(entry.absence_slots)) if entry else {},'high')
        return items

    def review_action(self,review_id,action,*,actor_id,decided_at):
        reviews=reviewer_action(self._state.reviews,review_id,action,actor_id=actor_id,decided_at=decided_at)
        self._state=WeeklyState.model_validate(self._state.model_dump()|dict(version=self._state.version+1,reviews=reviews))
        return dict(outcome='recorded',review_id=review_id,action=action,**FLAGS)

    def invalidate_authorization(self,value,provider):
        """Separate explicit control transaction, never part of a failed weekly commit."""
        job=WeeklyJob.model_validate(value.model_dump() if isinstance(value,WeeklyJob) else value)
        context=self._context(job,provider)
        gate=self._boundary.analysis(callback=SyntheticCallback(_result),**_arguments(context,'analysis',job.execution_at))
        if gate.report['decision']['decision']!='deny':return dict(outcome='blocked',reason_codes=['current_dependency_not_denied'],**FLAGS)
        reasons=gate.report['reason_codes']
        if not any('withdraw' in c or 'revok' in c for c in reasons):return dict(outcome='blocked',reason_codes=['explicit_withdrawal_or_revocation_required'],**FLAGS)
        reviews=invalidate_reviews(self._state.reviews,job.source_identity,at=job.execution_at)
        inventory=[];transitions=[]
        code='observation_revoked' if any('revok' in c for c in reasons) else 'authorization_withdrawn'
        for entry in self._state.inventory:
            if entry.source_identity==job.source_identity and entry.status!='inactive':
                updated=InventoryEntry.model_validate(entry.model_dump()|dict(status='review_required'))
                if updated!=entry:
                    transitions.append(InventoryTransition(id='synthetic-invalidation-'+fingerprint(dict(listing=entry.listing_id,dependency=dependency_sha256(context))),
                        source_identity=entry.source_identity,listing_id=entry.listing_id,run_id=job.run_id,at=job.execution_at,old_status=entry.status,
                        new_status='review_required',reason_codes=(code,),evidence_id=None,complete_absences=len(entry.absence_slots),policy_version='1.0.0'))
                entry=updated
            inventory.append(entry)
        self._state=WeeklyState.model_validate(self._state.model_dump()|dict(version=self._state.version+1,reviews=reviews,inventory=tuple(inventory),transitions=self._state.transitions+tuple(transitions)))
        return dict(outcome='invalidated',reason_codes=reasons,review_status_counts=dict(sorted(Counter(status(e) for e in reviews).items())),**FLAGS)
