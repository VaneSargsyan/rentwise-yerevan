# Remaining gaps and priorities before December 1, 2026

Current planning date November 20. **December 1 is the hard project-completion target**
specified in Step 12, replacing the earlier December 28 engineering horizon. No date
promises third-party permission, human verification, market accuracy or autonomous
work. Full plan: [december_1_completion_plan.md](december_1_completion_plan.md).
All exact requirement IDs/statuses: [assignment_traceability.md](assignment_traceability.md).
Baseline-to-work mapping: [gap_closure_matrix.md](gap_closure_matrix.md).

## What changed in the single Step 12 slice

**R34 Calibrated prediction uncertainty** now has a working synthetic experiment:
disjoint assigned-property groups for development/calibration/untouched holdout,
finite-sample split-conformal intervals, baseline/district evaluation, deterministic
CLI report, additive strict API and an optional localized view within the existing
estimate card. Only R34 moves **MISSING → SYNTHETIC DEMO ONLY**. It is not an interval
around another model's existing estimate, not district sample SD, not a mean-rent
confidence interval and not verified real-market coverage. The nominal level was
fixed before holdout evaluation. Report: [synthetic_prediction_intervals.md](synthetic_prediction_intervals.md).

Current counts: **COMPLETE 4; PARTIAL 8; SYNTHETIC DEMO ONLY 15; MISSING 2;
BLOCKED 4; NOT VERIFIED 4** = 37. They are scoped subrequirement counts, not a
completion percentage. Instructor acceptance of a synthetic-only hand-in remains
unestablished. Existing eight research panels and governance/recovery behavior remain.

## Exact remaining MISSING requirements

- **R19 Autonomous scheduling**: deliberately not enabled. The weekly runner is
  manual/offline with durable attempts and recovery. Current instructions prohibit
  installing any automatic trigger; an inert configuration example would not close
  operational scheduling. Do not activate it to improve the status count.
- **R36 Final release/submission package**: no reviewed, source-only reproducible
  hand-in exists. The large pre-existing untracked tree and installed-only dependency
  environment still prevent a proven clean-checkout handoff. R27 remains PARTIAL.

## Exact BLOCKED requirements and dependencies

- **R02 Purpose-specific collection/storage/train/serve rights**: authenticated current
  source/use-specific evidence and explicit operational approval remain unavailable.
  Synthetic identifiers, local metadata and historical email are not sufficient.
- **R20 Real source completeness/removal evidence**: verified coverage, pagination,
  failed/partial/run semantics and permitted retention/removal policy are missing.
- **R24 Real coordinate-based REST valuation**: needs approved real boundaries and
  coordinates, authorized observations, real model validation and appropriate uncertainty.
- **R26 Verified real geographic references/boundaries**: all 34 reference coordinates
  remain unverified; no approved real administrative boundary dataset exists.

No real database state was inspected or inferred from these contract-level conclusions.
Operational acquisition stays DENY. Do not ingest, train, deploy or schedule first
and try to establish rights/evidence afterward.

## Other critical quality gaps

R22 real accuracy/representativeness, R07 predatory-pricing validity, R32 actual
responsive/keyboard usability and R33 screen-reader accessibility remain NOT VERIFIED.
R03 property grouping, R14 real RDF integration, R30 mounted language switching and
R31 the legacy map remain PARTIAL. The new interval's empirical synthetic holdout
coverage does not resolve these. Source parsing/FX/provenance tests remain offline;
legacy CSV/model/map responses were not treated as validated real market evidence.

Browser reconnection again reported no browser available. No browser/dependency was
installed. Use [the manual protocol](browser_accessibility_checklist.md), adding the
new interval control; SSR/controller tests cannot establish actual focus/layout or
screen-reader output. Actual permission/geographic/model evidence cannot be promised
by December 1. Present those gaps explicitly if still unavailable.

## Priority order through December 1

1. Nov 21–24: approve/review a source-only handoff/bootstrap slice and its dependency
   manifest; arrange a human scope decision on whether a synthetic demonstration is
   accepted. Do not auto-stage unrelated data or credentials.
2. Nov 24–27: complete actual browser/manual checks if tools/tester exist; retain NOT
   VERIFIED otherwise. Review rights and geography dependencies without live acquisition.
3. Nov 28–29: rehearse existing temporary-store review, inventory, denial, weekly
   recovery, ontology and estimate/interval behavior. Explain independent cohorts,
   model selection, nominal coverage and sample SD honestly.
4. Nov 30: freeze the approved source/evidence package, rerun checks after actual
   changes and verify exclusions. Dec 1: hand in the approved scope with unresolved
   external/operational gates stated; do not invent completion or accuracy.

## Exactly one recommended next implementation step

**A reviewed source-only reproducible university demo/handoff/bootstrap package**
(R27/R36), using explicit isolated storage, deterministic fixture initialization and
a smoke test, excluding runtime DBs, real datasets, serialized models and credentials.
This needs separate approval. No second vertical slice, Step 13, real acquisition,
autonomous scheduling or deployment was started in Step 12.
