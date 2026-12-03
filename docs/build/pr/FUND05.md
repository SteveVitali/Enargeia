# FUND05 — operational ontology and type registry (ONT-REG, ARCH-C01)

PR-Identity: FUND05
Spec: docs/tickets/119_FUND05__operational-ontology-and-type-registry.md (incl. the 2026-12-01T20:41:34Z dispatch note)
Requirement ids: REQ-P2-ONT-0001, REQ-P2-ONT-0002 (engineered and fixture layers only; staging, runtime, native, autonomy, evaluation and human layers unpassed)
Decision records: ADR-122, ADR-123, ADR-124 (repair round 1)
Base: bc754747 (OPS01 tip 244254aa + dispatch); OPS01 (#62) merged into main (68d025e6) during the run, so this PR targets main

## Summary

The ontology and type registry has one owner, `engine.ontology` (a new layer that depends only on
the codec). Its ONT-REG operations and the ARCH-C01 inventory reads, including the operational
capability GET, run on the shared HTTP command protocol, with mounted views at
`/workbench/meaning` and `/workbench/operations`. Nothing is connected in the shipped runtime: no
command provider, registry owner or component source, so every ONT-REG and ARCH-C01 route is a
typed 503.

- **Families (AC1).** `HORIZONS` is exactly B201 `/horizons` (H1-H8). `APPLICATIONS` maps D1-D7
  to the families the charter's grounding column cites and marks D8 as the cross-domain
  record/change service. A module may declare only H1-H8. H7 and H8 are held: their modules
  register and are reviewed, but activation is refused (`horizon_held`). Registering or
  activating a module never activates a source, profile, schedule or entitlement.
- **Module versions (AC2, AC3).** The decoder accepts exactly the closed E201 `OntologyVersion`;
  the tests derive the member set from the pinned definition. The meaning checks cover type refs
  (`<module>/<type>`: unversioned for this version's own types, exact for a declared dependency's
  types), the grain as the type's identity policy, the clock as a D201 extent shape, and exactly
  one of an object type or a literal type (a D201 literal kind). They also check unique ids,
  acyclic parents and an exact `BreakingMigration`. A version's identity is the sole codec's
  `logical-artifact/1` digest of its document as submitted.
- **Guarded lifecycle (ONT-C01).** create → draft; revise (whose parent must be exactly the head);
  review (only by someone other than the author, citing the published rubric and the exact
  computed impact); activate (only by someone who is neither the author nor any principal who
  approved, rejected or requested changes of that version, citing exactly the approval in force and
  the impact it approved, with every dependency active, no held family and any breaking change
  declared; it supersedes the version last served); suspend and retire (refused while an active
  module depends on the module); retire is final. A compatible successor leaves a superseded
  version serving the active modules that pin it exactly (through their predicates only); a
  breaking successor is refused while any active module pins the version it would supersede.
  Every refusal happens before any change.
- **Compatibility (AC4).** Additions are compatible. Any changed or removed meaning is breaking
  and needs an exact declaration, checked against the parent at registration and against the
  served version at activation. Consumers get a fit (exact, or through a compatible bridge) or a
  typed incompatibility. Counts are pinned to exact versions, predicates and one grain, so adding
  a module never changes an earlier count (B201 §4.1).
- **Conformance (AC2, AC3).** `check_proposal` checks a C202 `AssertionProposalV2`, parsed exactly
  by the codec and checked structurally by the caller (the C202 schema through the one schema
  validator, so nested extension JSON is refused at any depth), against its predicate: endpoints
  at their own type's grain, which must be the endpoint's (a subtype of another grain is never
  canonical), the literal type (decimals stay
  exact strings; a number is never cast), the temporal mode and exact codec refs (native and
  logical stay distinct). Source-record subjects and inherited native values stay native evidence.
  Members outside the closed shape are `unvalidated_extension`. Under a `one` predicate, a single
  extraction cannot assert two values for the same subject (its kind and identifier, whatever
  type it names).
- **Codebook intervals (AC4).** Per resource, epoch and field, bindings move forward only: no
  binding may start before an earlier one or before the moment it is recorded. An observation is
  read under the interval in force at its time, only once it is strictly in the past; the store's
  clock never runs backwards and naive times are refused. An unknown code is `unmapped`.
- **ONT-REG on the shared protocol (AC-UI).** `ont_reg_4`-`9` are installed with `with_handler`,
  declared to run under the `ontology registry` purpose only (another purpose is refused 403
  before any grant is consulted; OPS01's operations owner now declares its purpose the same way),
  and `ont_reg_1`-`3` are served under that purpose. The module's transport
  head feeds admission, so a stale preview is refused with 412. Each lifecycle action publishes
  its exact prerequisites (target version, rubric, impact, approval), and the head's impact
  (classification, base version, each change) is served as links; clients echo them and never
  compute them. History shows another principal only by a pseudonym keyed with a process-local
  secret and scoped to the reader's tenant, and withholds other principals' command identifiers.
- **ARCH-C01.** `GET /v1/engine/capabilities` decides each operation under the caller's grant for
  that operation's own purpose and lists each permitted operation as `available` only when its
  owner is installed in this runtime; `feature_state` (supported, disabled or
  future_unimplemented) is computed over the permitted operations only. Component reads serve a connected source's components (validated against
  the registered D201 `Component` schema) and closed G5 observations; with no source they are a
  typed 503.
- **Views.** The ontology panel shows the family and application tables, the modules, a typed
  version editor, the lifecycle commands, a compatibility diff against the active version and the
  history. Each action carries the caller's actual permission and the reason it is blocked. The
  inventory panel shows capabilities, components, history and health.
- **Shared code.** The E201 read shapes moved to `engine/workbench/resources.py`, the owner routes
  share `views/owned_routes.py` (OPS01's operations view uses it too) and the frontend reads and
  command review moved to `commands/owned-resource.tsx`. Behaviour is unchanged, as the OPS01
  suites show.

## Verification

(final counts in docs/build/runs/FUND05.md#evidence-log)

Repair round 1 (ADR-124; review and audit of bc754747..f39235c8): `make lint` exit 0; Python with
PostgreSQL 4751 passed, 2 failed (the known load-sensitive timing tests, 3 passed standalone);
review checker 356 passed; frontend unit 191 passed; Chromium 104 passed; validator tree and
history clean. Mutants: docs/build/reports/FUND05-proof/repair-round-1-mutants.json, 30 of 32
killed, 2 argued equivalent; the original set re-run with no regression
(repair-round-1-original-rerun.json).

The independent review of repair round 1 (a6729464..a2062ad5) found it ready: no blocker or major;
ontology and workbench suites incl. PostgreSQL 1021 passed in a source copy. Its minors are dated notes
on D-FUND05-6 (two-step breaking change past a pinned version with answers intact; transitive vs
direct pins; the view-side blocker test) and D-OPS01-1 (OPS01's history serves raw principal ids).
CI run 46840525841 green on a3bcc827 (Python 4753, review checker 356, Chromium 104).

## Repair round 1 (ADR-124)

- Pinned dependents: a compatible successor leaves the superseded version serving the active
  modules that pin it (through their predicates only); a breaking successor is refused while any
  active module pins the version it would supersede.
- Every principal who evaluated a version (approve, reject, request changes) is barred from
  activating it; the view does not offer it to them.
- Owners declare their purpose at install (`with_handler(..., purpose=)`): ONT-REG and OPS01's
  operations owner refuse another purpose 403 before any grant (a correction of OPS01's owner).
- A subject is identified at its own type's grain, which must be the endpoint's; the cardinality
  slot is the subject's identity.
- Malformed horizons are 400 shape errors; profile observations must be past; the store clock is
  monotonic; naive times refused.
- History pseudonyms are keyed and tenant-scoped; other principals' command ids are withheld; the
  review ref no longer confirms a reviewer id; ARCH-C01 history pseudonymised.
- The capability GET decides each operation under its own purpose's grant; `feature_state` over
  permitted operations only; non-finite G5 measures refused.

## Acceptance criteria → evidence

| AC | required | achieved | status | evidence |
|---|---|---|---|---|
| AC1 H1-H8 explicit; D1-D8 separate; D8 service; no deferred family activated | engineered+fixture | engineered+fixture | met | `engine/ontology/vocabulary.py`; tests/engine/ontology/test_horizon_families.py; browser "without the registry owner…" |
| AC2 endpoint/value/grain/cardinality/clock/payload signatures; no extension JSON or silent upgrade | engineered+fixture | engineered+fixture | met | `signatures.py`, `conformance.py`, `compatibility.py`; test_module_versions.py, test_assertion_conformance.py, test_compatibility.py |
| AC3 exact decimal and producer identity; native/logical refs distinct; native evidence retained | engineered+fixture | engineered+fixture | met | `version_digest` (codec logical-artifact/1, D201 vectors), conformance decimal/ref/native tests |
| AC4 breaking compatibility declared; codebook intervals never retroactive | engineered+fixture | engineered+fixture | met | registry declaration checks; test_registry_lifecycle.py, test_compatibility.py, test_source_profiles.py |
| AC-UI every operation through the shared handler and the mounted view | staging-verified | engineered+fixture | met-engineered(D-FUND05-2) | tests/engine/workbench/ontology_registry/test_registry_routes.py, tests/engine/workbench/inventory/test_capability_inventory.py, frontend/tests/browser/ontology-registry.spec.ts |
| AC-LAYERS | per layer | engineered/fixture | met-engineered(D-FUND05-5) | REQ-P2-ONT-0001/0002 runtime/native/autonomy/evaluation/human legs owed |

## Not in this PR (OPEN deferrals)

| Deferral | What is missing |
|---|---|
| D-FUND05-1 | Restart-safe ontology registry store (in-process today) |
| D-FUND05-2 | Staging-verified ONT-REG/ARCH-C01 parity against a real provider (PROOF04, H101) |
| D-FUND05-3 | A real ARCH-C01 component source (storage/release owners) |
| D-FUND05-4 | Lifting the H7/H8 activation hold (operator) |
| D-FUND05-5 | REQ-P2-ONT-0001/0002 runtime, native, autonomy, evaluation and human legs |
| D-FUND05-6 | Operator confirmation of the registry readings (REC.2), including ADR-124's |
| D-FUND05-7 | Evidence-requirement enforcement and codebook-change quarantine (evidence and semantic owners) |

Closed: D-FUND02-1 (registry-level B2014.1 and unsupported-consumer/type/grain/codebook cases; mounted ONT-REG parity/history/negative tests).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
