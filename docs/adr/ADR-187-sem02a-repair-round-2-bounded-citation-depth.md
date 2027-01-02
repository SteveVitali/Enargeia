# ADR-187: SEM02A repair round 2: bounded citation depth

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** SEM02A (134), repair round 2, branch `sem02a-fix2` from the PR #79 head ded97844
- **Requirement ids:** the SEM02A contract's AC1 (bounded rules) as amended by ADR-186
- **Spec:** C202 "All recursive IR evaluation is depth/node/record bounded"; C202 `SemanticRule`
  (`case.condition_rule_ref`), `TransformRule`, `OperatorRegistryVersion`; ADR-185 §4, ADR-186 §1
- **Inputs:** the focused re-review of PR #79 at ded97844 (READY WITH MINORS: MINOR-1, NIT-1..5), the round-2
  repair brief, the SEM02A DEFERRALS rows.

## Context

ADR-186 §1 made a create re-judge every record of this owner it cites, and `_currentness` recursed once per cited
record. Each rule's own expression is bounded (32 deep, 1024 nodes), but nothing bounded the chain of records a
rule rests on through `case` citations. The re-review built such a chain: create #987 raised a raw
`RecursionError`, which the shared command protocol answered 503 `outcome_unknown` although nothing was recorded,
and a read of a deeper tail (deeper Django stack) was a 500. Chain building was also quadratic.

## Decision

1. **A record's citation depth is fixed at create.** It is 1 for a record citing no record of this owner, else one
   more than the deepest record it cites. A transform counts its binding registry versions (ADR-186 §1): a
   registry version cites only pinned artifacts, so it is 1 deep and a transform 2. The depth is computed from the
   cited records' stored depths (no walk) and kept beside the record; `SemanticRules.citation_depth(realm, record)`
   reads it.
2. **`MAX_CITATION_DEPTH = 32`** (`engine.semantic_rules`, beside the expression bounds). A record deeper than it is
   refused `RuleRefusal("invalid", "citation_too_deep", <citing pointer>)`, which the SEM-C05 owner answers 422
   with that pointer under `/input`. Nothing is recorded. The depth is judged before anything the record cites is
   re-judged, so a create never walks a chain past the bound.
3. **Reads are bounded by the same rule.** Every recorded record is at most 32 deep, rule citations are immutable
   exact references, and a transform's binding registry versions are always 1 deep, so a read's re-judgement walks
   at most 32 records (a few frames each). `_currentness` stays recursive; no iterative rewrite is needed.
4. **The bound is a reading for the operator** (D-SEM02A-4 dated note). The contracts name no number; 32 matches
   the expression depth bound. It is independent of `MAX_EXPRESSION_DEPTH`: the reviewer's alternative, counting
   composed depth into the expression bound, would make a chain's limit depend on each link's expression shape.
5. **Nits.** NIT-3 (the D-DATA00F1-1 note said SEM02B owns activation; activation is SEM04A, 168) is corrected by a
   further dated note; the trigger, SEM02B (138), is unchanged. NIT-1, NIT-2, NIT-4 and NIT-5 are listed in the run
   ledger, unchanged.

## Consequences

- A chain of 33 records is refused with a typed 422, never 503 `outcome_unknown`; the tail of a 32-record chain
  reads 200. Building a chain is bounded too (at most 32 re-judgements per create).
- A rule citing a transform is 3 deep, so a `case` chain rooted on one reaches the bound two links sooner.
- Tests: `tests/engine/semantic_rules/test_citation_depth.py` (depth per link, refusal one past the bound and
  nothing recorded, the citing pointer, judged before re-judgement, a bounded read under a lowered recursion limit,
  the transform and its binding registry) and
  `tests/engine/workbench/semantic_rules/test_citation_depth_routes.py` (direct HTTP: 422 at the pointer, nothing
  recorded, the tail reads 200). Five removal mutants on an isolated `git archive` copy are killed (run ledger).
- Public behaviour changes: the new refusal code, `MAX_CITATION_DEPTH` and `SemanticRules.citation_depth`
  (AGENTS dated note).

## Alternatives considered

- **An iterative `_currentness` alone.** It removes the stack failure but leaves chains unbounded: create and read
  cost still grow with the chain (quadratic to build), against C202's record bound.
- **Counting citation depth into `MAX_EXPRESSION_DEPTH`.** Rejected in §4.
- **Walking the chain at create to measure it.** That is the unbounded walk being removed; the stored depth makes
  the check O(citations).

## Revisit trigger

The operator's review of SEM02A (D-SEM02A-4) sets another bound or another depth rule, or the durable store
(D-SEM02A-1) needs the depth persisted with each record.
