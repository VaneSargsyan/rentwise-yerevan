"""Append-only synthetic review history. Review actions never change permission or cohorts."""
from .weekly_contracts import ReviewItem,ReviewEntry,ReviewDecision,ReviewEvidence
from ..governance.readiness import fingerprint
from ..governance.permission_policy import utc,opaque

ACTION_STATUS=dict(acknowledge='acknowledged',resolve='resolved',reopen='reopened',supersede='superseded',invalidate='invalidated')


def price_review_evidence(price, *, minimum_peers, score_threshold):
    if not price or price['classification'] not in ('unusually_high', 'unusually_low'):
        return None
    return ReviewEvidence(classification=price['classification'], score=price['score'],
        reference_count=price['reference_sample_size'], peer_median=price['reference_median_amd_per_sqm'],
        peer_mad=price['reference_mad_amd_per_sqm'], lower_threshold=price['lower_threshold_amd_per_sqm'],
        upper_threshold=price['upper_threshold_amd_per_sqm'], minimum_peers=minimum_peers, score_threshold=score_threshold)


def status(entry):
    return ACTION_STATUS[entry.history[-1].action] if entry.history else 'open'


def _decision(item,action,at,actor,related=None):
    opaque(actor);at=utc(at)
    return ReviewDecision(id='synthetic-review-decision-'+fingerprint(dict(item=item.id,action=action,at=at,actor=actor,related=related)),
        review_id=item.id,action=action,actor_id=actor,decided_at=at,evidence_sha256=item.evidence_sha256,related_review_id=related)


def make_item(job,category,listings,observations,rule,codes,evidence,dependency_sha,priority='normal'):
    evidence=ReviewEvidence.model_validate(evidence)
    listings=tuple(sorted(set(listings)));observations=tuple(sorted(set(observations)));codes=tuple(sorted(set(codes)))
    case='synthetic-review-case-'+fingerprint(dict(source=job.source_identity,listings=listings,category=category,rule=rule))
    parameters=fingerprint(dict(preparation=job.preparation_template.rules,analytics=job.analytics,retirement=job.retirement,review_version=job.review_policy_version))
    evidence_sha=fingerprint(dict(summary=evidence.model_dump(),observations=observations,codes=codes,dependency=dependency_sha,parameters=parameters))
    identifier='synthetic-review-'+fingerprint(dict(case=case,observations=observations,rule=rule,evidence=evidence_sha))
    return ReviewItem(id=identifier,case_id=case,source_identity=job.source_identity,run_id=job.run_id,listing_ids=listings,
        observation_ids=observations,category=category,rule_id=rule,rule_version='1.0.0',reason_codes=codes,evidence=evidence,
        evidence_sha256=evidence_sha,rule_parameters_sha256=parameters,dependency_sha256=dependency_sha,priority=priority,created_at=job.execution_at)


def merge_reviews(previous,items,at):
    entries={e.item.id:e for e in previous}
    for item in sorted(items,key=lambda i:i.id):
        if item.id in entries:continue
        prior=[e for e in entries.values() if e.item.case_id==item.case_id and status(e) not in ('superseded','invalidated')]
        history=()
        for old in sorted(prior,key=lambda e:e.item.id):
            if at<(old.history[-1].decided_at if old.history else old.item.created_at):raise ValueError('New evidence precedes review history')
            entries[old.item.id]=ReviewEntry(item=old.item,history=old.history+(_decision(old.item,'supersede',at,'synthetic-weekly-engine',item.id),))
            history=(_decision(item,'reopen',at,'synthetic-weekly-engine',old.item.id),)
        # Invalidated evidence never becomes valid again; new authorized evidence
        # starts a new item with an explicit reopening link.
        if not history:
            invalid=[e for e in entries.values() if e.item.case_id==item.case_id and status(e)=='invalidated']
            if invalid:history=(_decision(item,'reopen',at,'synthetic-weekly-engine',sorted(invalid,key=lambda e:e.item.id)[-1].item.id),)
        entries[item.id]=ReviewEntry(item=item,history=history)
    return tuple(entries[k] for k in sorted(entries))


def reviewer_action(previous,review_id,action,*,actor_id,decided_at):
    if action not in ('acknowledge','resolve'):raise ValueError('Unsupported manual review action')
    at=utc(decided_at);found=False;result=[]
    for entry in previous:
        if entry.item.id==review_id:
            found=True
            current=status(entry)
            if current not in ('open','reopened','acknowledged') or (action=='acknowledge' and current=='acknowledged'):
                raise ValueError('Invalid review transition')
            last=entry.history[-1].decided_at if entry.history else entry.item.created_at
            if at<last:raise ValueError('Review decision precedes evidence')
            entry=ReviewEntry(item=entry.item,history=entry.history+(_decision(entry.item,action,at,actor_id),))
        result.append(entry)
    if not found:raise ValueError('Unknown review')
    return tuple(result)


def invalidate_reviews(previous,source,*,at):
    at=utc(at);result=[]
    for entry in previous:
        if entry.item.source_identity==source and status(entry) not in ('invalidated','superseded'):
            last=entry.history[-1].decided_at if entry.history else entry.item.created_at
            if at<last:raise ValueError('Invalidation precedes review evidence')
            entry=ReviewEntry(item=entry.item,history=entry.history+(_decision(entry.item,'invalidate',at,'synthetic-permission-control'),))
        result.append(entry)
    return tuple(result)
