"""Soft retirement based on explicit complete authorized coverage, never elapsed age alone."""
from collections import defaultdict
from .weekly_contracts import InventoryEntry,InventoryTransition
from ..governance.readiness import fingerprint


def stage_inventory(previous,snapshot,preparation,job):
    inventory={(e.source_identity,e.listing_id):e for e in previous}
    seen=defaultdict(list)
    for candidate in snapshot.candidates:seen[candidate.listing_id].append(candidate)
    decisions=defaultdict(list)
    for decision in preparation.decisions:decisions[decision.listing_id].append(decision)
    removals={r.listing_id:r for r in snapshot.removals}
    if len(removals)!=len(snapshot.removals):raise ValueError('Conflicting removal evidence')
    transitions=[];conflicts=[]
    def transition(listing,entry,status,reasons,evidence=None,absences=()):
        old=entry.status if entry else None
        rows=seen.get(listing,[])
        last_seen=job.execution_at if rows else entry.last_seen
        observations=tuple(sorted({c.member.observation_id for c in rows})) if rows else entry.observation_ids
        hashes=tuple(sorted({c.member.material_sha256 for c in rows})) if rows else entry.content_hashes
        updated=InventoryEntry(source_identity=job.source_identity,listing_id=listing,status=status,coverage_id=snapshot.coverage_id,
            coverage_version=snapshot.coverage_version,first_seen=entry.first_seen if entry else job.execution_at,last_seen=last_seen,
            last_run_id=job.run_id,observation_ids=observations,content_hashes=hashes,absence_slots=tuple(absences))
        inventory[(job.source_identity,listing)]=updated
        transitions.append(InventoryTransition(id='synthetic-inventory-'+fingerprint(dict(run=job.run_id,listing=listing,reasons=reasons)),
            source_identity=job.source_identity,listing_id=listing,run_id=job.run_id,at=job.execution_at,old_status=old,new_status=status,
            reason_codes=tuple(reasons),evidence_id=evidence,complete_absences=len(absences),policy_version=job.retirement.version))
    for listing,rows in sorted(seen.items()):
        entry=inventory.get((job.source_identity,listing))
        statuses=decisions[listing]
        codes=sorted({code for d in statuses for code in d.reason_codes})
        bad=any(d.decision=='review_required' or (d.decision=='excluded' and any(code not in ('older_listing_observation','duplicate_physical_property_representative') for code in d.reason_codes)) for d in statuses)
        if listing in removals:
            bad=True;codes.append('source_removal_conflicts_with_presence');conflicts.append((listing,'source_removal_conflicts_with_presence'))
        reason=codes if bad else ['listing_reappeared' if entry and entry.status=='inactive' else 'updated_observation' if entry else 'new_listing']
        transition(listing,entry,'review_required' if bad else 'active',reason,evidence=snapshot.coverage_evidence_id)
    for key,entry in sorted(list(inventory.items())):
        if entry.source_identity!=job.source_identity or entry.listing_id in seen:continue
        listing=entry.listing_id
        if entry.coverage_id!=snapshot.coverage_id or entry.coverage_version!=snapshot.coverage_version:
            conflicts.append((listing,'coverage_scope_changed_no_retirement'));continue
        if listing in removals:
            transition(listing,entry,'inactive',['source_confirmed_removal'],removals[listing].evidence_id,entry.absence_slots);continue
        if entry.status=='inactive':continue
        if entry.absence_slots and job.scheduled_at<=entry.absence_slots[-1]:
            conflicts.append((listing,'repeated_or_older_coverage_slot_no_retirement'));continue
        slots=entry.absence_slots+(job.scheduled_at,)
        status='inactive' if len(slots)>=job.retirement.minimum_complete_absences else 'missing_pending_retirement'
        transition(listing,entry,status,['repeated_complete_authorized_absence' if status=='inactive' else 'first_complete_authorized_absence'],
                   snapshot.coverage_evidence_id,slots)
    for listing in sorted(set(removals)-set(seen)-{e.listing_id for e in previous if e.source_identity==job.source_identity}):
        conflicts.append((listing,'unknown_removal_target'))
    return tuple(sorted(inventory.values(),key=lambda e:(e.source_identity,e.listing_id))),tuple(transitions),tuple(conflicts)
