"""Offline prospective gate; all real acquisition is disabled.

Existing readiness is the permission authority. No completed run is fabricated.
The only executable collector is the exact built-in in-memory test double.
This is not a sandbox against hostile Python code in the same interpreter.
"""
from hashlib import sha256

from .acquisition_contracts import AcquisitionRequest, AcquisitionContext, AcquisitionOutcome
from .permission_policy import utc
from .readiness import evaluate_readiness, fingerprint


class SyntheticDecisionProvider:
    """Test-only trust root. Never authenticates legal/source evidence."""
    __slots__ = ()

    def verify(self, request, context, at):
        return (request.source == context.source == 'synthetic'
                and request.source_identity == context.source_identity == 'synthetic-source-1'
                and request.scope_id == context.scope_id == 'synthetic-rentals'
                and context.evidence_reference == 'synthetic-acquisition-evidence'
                and context.evidence_verification == 'synthetic_test_verified'
                and any(e.id == context.evidence_reference
                        and e.sha256 == sha256(b'invented-acquisition-test-evidence').hexdigest()
                        for e in context.manifest.evidence))


class InMemoryCollector:
    """Fixed harmless callback; no injected function, factory, path or URL."""
    __slots__ = ('calls',)

    def __init__(self):
        self.calls = 0

    def __call__(self):
        self.calls += 1


def guard_acquisition(request, context=None, *, evaluated_at, provider=None, collector=None):
    """Parse/copy first; never call user code while parsing or evaluating scope.

    Explicit evaluation time is a test clock, not authenticated wall time.
    No decision cache/token is accepted. Every invocation reevaluates evidence.
    """
    info = {}

    def deny(*codes):
        return AcquisitionOutcome(reason_codes=sorted(set(codes)),
            explanation='Acquisition denied; required current trusted evidence and scope were not established.', **info)

    try:
        # Reject arbitrary objects rather than invoking their serialization hooks.
        if type(request) is AcquisitionRequest:
            request = request.model_dump()
        elif type(request) is not dict:
            return deny('invalid_request')
        req = AcquisitionRequest.model_validate(request)
        at = utc(evaluated_at)
        info.update(evaluated_at=at, request_sha256=fingerprint(req))
        if context is None:
            return deny('missing_authorization')
        if type(context) is AcquisitionContext:
            context = context.model_dump()
        elif type(context) is not dict:
            return deny('invalid_authorization_context')
        ctx = AcquisitionContext.model_validate(context)
        info['context_sha256'] = fingerprint(ctx)
    except Exception:
        return deny('malformed_acquisition_context')

    reasons = []
    if req.source != ctx.source or req.source_identity != ctx.source_identity:
        reasons.append('source_mismatch')
    if req.purpose != 'public_api_collection' or ctx.purpose != req.purpose:
        reasons.append('acquisition_purpose_required')
    # Recurring acquisition needs an operational frequency policy and a distinct
    # entitlement, neither supplied here. It cannot inherit a one-off permission.
    if req.operation != 'manual_snapshot':
        reasons.append('recurring_acquisition_not_enabled')
    if req.operation not in ctx.permitted_operations or len(ctx.permitted_operations) != len(set(ctx.permitted_operations)):
        reasons.append('operation_scope_mismatch')
    if req.scope_id != ctx.scope_id:
        reasons.append('dataset_scope_mismatch')
    if ctx.current_decision != 'allow':
        reasons.append('explicit_decision_not_allow')
    if ctx.evidence_valid_until is not None and at >= ctx.evidence_valid_until:
        reasons.append('evidence_expired')
    if ctx.evidence_verification == 'unverified':
        reasons.append('unverified_evidence')
    if req.source != 'synthetic':
        reasons.append('real_source_authority_unavailable')
    if reasons:
        return deny(*reasons)

    # Exact built-in types: no arbitrary provider/factory or wrapped real collector.
    if type(provider) is not SyntheticDecisionProvider:
        return deny('untrusted_decision_provider')
    try:
        if provider.verify(req, ctx, at) is not True:
            return deny('evidence_not_authenticated_for_test')
        report = evaluate_readiness(ctx.manifest, evaluated_at=at,
            purpose='public_api_collection', coordinate_based=False,
            previous_manifest=ctx.previous_manifest)
        permission = next((d for d in report['dependencies']
                           if d['key'] == 'permission:public_api_collection'), None)
        if report['state'] != 'eligible' or permission is None:
            return deny(*(report['reason_codes'] or ['acquisition_permission_ineligible']))
        grant = next((g for g in ctx.manifest.permissions if g.id == ctx.grant_id), None)
        evidence = next((e for e in ctx.manifest.evidence if e.id == ctx.evidence_reference), None)
        if (permission['id'] != ctx.grant_id or grant is None or evidence is None
                or grant.evidence_id != evidence.id):
            return deny('bound_evidence_or_grant_mismatch')
        # Prospective capture must also fall within grant observation coverage.
        if not grant.coverage_start <= at <= grant.coverage_end:
            return deny('outside_acquisition_coverage')
    except Exception:
        return deny('decision_provider_failed')
    if type(collector) is not InMemoryCollector:
        return deny('test_only_in_memory_collector_required')
    try:
        collector()
    except Exception:
        return AcquisitionOutcome(decision='allow', outcome='collector_failed',
            reason_codes=['test_collector_failed'], explanation='Authorized test callback failed; no successful acquisition is reported.',
            callback_executed=True, test_only_positive=True, **info)
    return AcquisitionOutcome(decision='allow', outcome='executed_test_only',
        reason_codes=['synthetic_test_only'], explanation='Invented source and evidence checked; only the fixed in-memory test callback executed.',
        callback_executed=True, test_only_positive=True, **info)
