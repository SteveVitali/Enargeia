# ADR-124: FUND05 repair: pinned dependents, independent evaluators, owner purposes, grain and disclosure

- **Status:** Accepted
- **Date:** 2026-12-02
- **Ticket:** FUND05 (119), repair round 1 after the review and audit of bc754747..f39235c8
- **Requirement ids:** REQ-P2-ONT-0001, REQ-P2-ONT-0002 (engineered and fixture layers only; the
  staging, runtime, native, autonomy and human layers stay at their gates)
- **Amends:** ADR-122 §4 (activation independence; "only an active version types anything"),
  §6 (grain of a descendant subject; the cardinality slot) and §7 (observation times and the
  store's clock); ADR-123 §3 (history pseudonyms and command identifiers) and §4 (which grant
  decides an operation in the capability read); ADR-104 §§2, 5 (an owner may declare its
  operation's purpose; a new refusal in the order of checks); OPS01's operations owner (ADR-112)
  now declares its purpose. ADR-104, ADR-112, ADR-122 and ADR-123 stay as written; this record
  states the corrections.
- **Spec:** B201 §7 ONT-C01 ("New compatible module leaves existing answers intact; incompatible
  change cannot silently activate"), charter §4.1 (rows 2-4); E201 `x-semantic-guards`
  ("independent author/evaluator/approver and current authority checked at effect boundary"),
  E201 `HistoryEntry`, `OntologyVersion.compatibility_plan_ref` (a bare `Ref`); AC2 ("no silent
  type/grain/cast upgrade"); G5 `MetricObservation`.

## Context

The review and the audit found four majors and a set of minors in FUND05 as integrated:

- **A.** Activating a successor superseded a version that active dependents pin exactly, and only
  active versions resolved, so a dependent's canonical answers became refused (`grain_mismatch`)
  under a merely compatible change, bypassing the `dependents_active` guard that suspension and
  retirement honour.
- **B.** Only the reviewer of the approval in force was barred from activating; a reviewer whose
  approval was superseded by a later one, or who rejected, could activate.
- **C.** No ONT-REG handler checked the invocation's purpose: a grant under another purpose (for
  example "operations inventory") that named the operation got past a denied registry permission.
  OPS01's operations owner had the same gap.
- **D.** A subject typed by a descendant was checked at the endpoint type's grain, not its own, so
  a subtype of another grain passed as canonical at the parent's grain.

Minors: a list or object horizon ID raised `TypeError` (503 `outcome_unknown` and a burnt key); the
`one` cardinality slot keyed on the whole subject, type included; a future observation could be
remapped by a later binding, a naive time raised `TypeError`, and `bind` trusted any clock; the
history pseudonym was an unsalted SHA-256 of the principal ID, other principals' command IDs were
served, and the review reference's digest confirmed a guessed reviewer; the capability read decided
every operation under the inventory grant and derived `feature_state` from unpermitted operations;
`_metric` accepted `inf`; a `BreakingMigration` declaration is checked for form only.

## Decision

1. **Pinned dependents (A).** The coordinator's decision matches the packet (ONT-C01's
   compatibility column and charter §4.1 row 3: "existing queries unchanged"; row 4: a meaning
   change is a breaking version that cannot silently activate), so it is followed:
   - A version is *pinned* when another module's active version names it exactly in
     `dependency_refs`, directly or through the exact versions those pin
     (`OntologyRegistry.is_pinned`).
   - A **compatible** successor (classification `compatible` against the version it supersedes)
     activates and supersedes the old version; a pinned superseded version keeps serving its
     dependents: `resolve_predicate` returns, with the predicate, the types of the exact versions
     its module pins (`ResolvedPredicate.pinned_types`), and `check_proposal` resolves the
     predicate's endpoint types through them. Only through them: `resolve_type` still answers
     active versions only, a superseded version's own predicates stay `module_not_active`, and once
     no active module pins it, it is neither pinned nor served (`is_served`). ADR-122 §4's "Only an
     active version types anything" reads with this exception.
   - A **breaking** successor is refused (`conflict`, `dependents_active`) while the version it
     would supersede is pinned, like suspension and retirement. `activation_blockers` takes the
     pinned predicate, so the view shows the same blocker the command refuses with.
   - A new activation still needs every dependency *active* (a superseded, pinned version serves
     existing dependents; it gains no new ones). The module state's omissions use `is_served`.
2. **Independent evaluators (B).** Every principal who evaluated the candidate version (approved,
   rejected or requested changes of that exact version; `ModuleState.evaluators`) is barred from
   activating it (`forbidden`, `independent_approval_required`), and the view does not offer
   `ont_reg_7` to them. An abstention evaluates nothing. This corrects ADR-122 §4 ("neither its
   author nor the reviewer whose approval is in force").
3. **Owner purposes (C).** The documented extension point of ADR-104 is the install call, so the
   check lives there once: `CommandRegistry.with_handler(op, handler, purpose=...)` records the one
   purpose the owner runs the operation under, and `require_purpose` refuses another purpose with
   403 `forbidden`/`purpose_differs` at the precondition read, the command submission and the
   outcome lookup (`denied`), after the installed-owner check and before any grant scope or
   permission is consulted. The ONT-REG owner declares `ontology registry` and OPS01's operations
   owner `operations control` (a correction of OPS01's owner; PR #62 is merged, so it lands here
   with a regression test). An operation installed without a declaration keeps ADR-104 §2's
   reading (any purpose the caller's grant names): no other owner's semantics change. ADR-104 §5's
   order becomes: body (400) → installed owner and phase (503) → declared purpose (403) → current
   scope and permission → namespace → admission. The reads already fix their purpose server-side
   (`scope_for(context, MEANING_PURPOSE | INVENTORY_PURPOSE | OPERATIONS_PURPOSE, ...)`).
4. **The capability read decides each operation under its own purpose (ADR-123 §4 corrected).**
   An operation's purpose is its installed handler's declared purpose, else its workbench owner's
   (`Runtime.purpose_of`, from the owners' constants); the caller's current grant for that purpose
   decides it (`scope_for`: 403/404 not permitted; 503 unknown, so that operation is omitted and the
   page is `partial` with `purpose_grant_unknown`). An operation no owner declares a purpose for is
   decided under the inventory grant (no owner, so nothing narrower exists). `feature_state` is
   computed over the permitted operations only, so an unpermitted operation's installation is never
   disclosed. **Flagged fixture:** `MeaningProvider` (tests/support/ontology.py) granted the
   inventory purpose every ONT-REG operation, which hid the bug; each purpose now grants its own
   operations only (and the protocol reads), and any other purpose an empty grant instead of `None`
   (no grant, not unknown current state). Tests that need an overlapping provider say so.
5. **Profile intervals and the clock (ADR-122 §7 extended).** `interpret` takes `now` and refuses an
   observation not strictly before it (`observation_not_past`); every `bind` and `interpret` states
   its `now`, and the store refuses a `now` earlier than one it already used (`clock_regressed`).
   With bindings starting no earlier than they are recorded, no later binding can start at or
   before an answered observation. **Who supplies `now`:** the binding store's single owner (the
   semantic profile producer, through its own clock, as `CommandService.clock` is the command
   protocol's); the store does not trust it beyond monotonicity, which it enforces. A naive time is
   a `ProfileRefusal` (`naive_time`).
6. **Disclosure (ADR-123 §3 corrected).** Another principal in a history is
   `"principal " + HMAC(key, [reader tenant, reader realm, actor])[:12]` (`resources.actor_display`,
   through the security owner's `DigestKey`). The key is **process-local**, generated at
   construction (the ontology owner's and the runtime's own), never committed and never a runtime
   input: the registry and the inventory reads it describes are process-local too, so no runtime
   secret is needed and there is nothing to fail closed on. The pseudonym is stable for a tenant's
   readers while the process lives, differs across tenants, and cannot confirm a guessed ID. When a
   durable store lands (D-FUND05-1) the key must come from a documented runtime secret and the read
   must fail closed without it. Another principal's command identifier is withheld (`withheld`;
   the reader's own retained receipt is still served). The review reference's digest binds the
   review's command identifier (served only in the reviewer's own receipt) instead of the
   reviewer's principal ID. The ARCH-C01 component history names its actor the same way.
7. **Grain and cardinality (D, ADR-122 §6 corrected).** An entity subject or object is at its own
   type's grain (`identity_scope`), and that grain must be the endpoint type's: a descendant of
   another grain is a grain change, refused (`grain_mismatch`) at either claimed grain; a
   same-grain descendant stays canonical. The `one` cardinality slot is the subject's kind and
   identifier, whatever type it names.
8. **Shapes and measures.** A horizon that is not a string is a `ShapeError` (`enum`) before
   submission (the only non-hashable membership test in the decoders; the other enum checks use
   tuples). `_metric` refuses non-finite percentiles. **`BreakingMigration`:** the packet defines
   `compatibility_plan_ref` as a bare E201 `Ref` and gives no migration declaration content, so the
   declaration stays checked for exactness (form) only; migration execution is D202's (charter
   §4.1). A dated note on D-FUND05-6 records it.

### Flagged test changes

- `tests/support/ontology.py`: per-purpose grants (§4 above).
- `tests/engine/ontology/test_source_profiles.py`: every `interpret` call passes a `now` after its
  observation (`LATER`); assertions unchanged.
- `tests/engine/workbench/ontology_registry/test_registry_routes.py`: another principal's history
  `operation_id` was asserted to be its `cmd` identifier; it is now `withheld`.
- Ported probes, each attack kept and its assertion inverted: audit P01 keeps its last assertion
  (`resolve_type` of the superseded version, context-free, is `None`) for the compatible case and
  adds the dependent's canonical answer and `pinned_types`; R03 and R06 now widen the provider
  explicitly (the fixture no longer overlaps); R01's retry uses the poisoned key with a corrected
  body (202) instead of asserting the poison. The audit's OPS01 transport differential test is
  shipped unchanged except its docstring and an unused import. The review's `test_probe_wire.py`
  is not shipped: it validates through `jsonschema` directly, which AGENTS.md forbids outside the
  one validator, and E201 is not in the schema registry.

### Mutation receipts

`docs/build/reports/FUND05-proof/repair-round-1-mutants.json` (runner beside it; isolated copy of
ff549037, the copy's `engine/__init__.py` imported, baseline exit 0): 32 rows, 30 killed. Every fix
has a `revert` row (its fail-before proof) or a `removal` row, and each new check a removal row;
the review and audit survivors are re-run. Two survive, argued equivalent:
`subject-own-grain` (comparing `identity_scope` with the endpoint's grain instead of the subject's
own: with `own.grain == declared.grain` required just before, the two ids are equal; the
`subtype-grain-equal` removal is killed) and `etag-counts-reviews` (every review appends a
lifecycle event, so the event count already changes with each review). `approval-cancelled-by-
reject` and `reject-clears-approval`, argued equivalent before this round, are now killed (the
cancelled approval is no longer named in force), as are `value-on-relation`, `object-required`,
`retired-not-dependable`, `metric-closed-members` and `dependency-set-breaking`.

## Consequences

- An existing dependent's answers survive a compatible dependency upgrade; a breaking one waits
  until no active module pins the old version (its dependents migrate or are suspended first).
- ONT-REG and OPS01 commands can no longer be reached through a grant of another purpose; owners
  that declare nothing are unchanged.
- History pseudonyms change on restart (like the registry they describe).
- Readings of this round join D-FUND05-6 for REC.2.

## Alternatives considered

- *Keeping superseded versions resolvable globally while pinned*: rejected; a dependent's pin
  would let any proposal type itself by the old version. The pins travel with the predicate.
- *A purpose check inside each handler*: rejected; it runs after admission, the reservation and
  the budget check, and a second copy per owner is what the shared protocol exists to avoid.
- *A committed or derived pseudonym salt*: rejected; it is a confirmation oracle again.

## Revisit trigger

The durable registry store (D-FUND05-1: pseudonym key from a runtime secret); REC.2 on the
registry readings (D-FUND05-6); a consumer that needs a superseded version for new dependents; an
E201 migration declaration with content.
