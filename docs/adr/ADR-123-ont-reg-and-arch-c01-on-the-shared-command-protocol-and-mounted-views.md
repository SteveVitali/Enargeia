# ADR-123: ONT-REG and ARCH-C01 on the shared command protocol, with mounted views

- **Status:** Accepted
- **Date:** 2026-12-01
- **Ticket:** FUND05 (119)
- **Requirement ids:** REQ-P2-ONT-0001, REQ-P2-ONT-0002 (AC-UI at the engineered/fixture layer;
  staging-verified parity owed, D-FUND05-2)
- **Spec:** E201 capabilities ONT-REG and ARCH-C01 (`ont_reg_1`-`9`, `arch_c01_1`-`5`), E201 §§3, 7
  (shared HTTP contract, design system), `x-precondition-protocol`; the ticket's dispatch note
  (FUND05 owns the operational capability GET); ADR-104 (command protocol), ADR-112 (OPS01's
  operations owner, the model followed here).

## Context

The ticket requires every assigned operation through the same shared HTTP handler and a mounted
task-specific view, with identical versions, digests and heads across API and UI, and every
unlanded surface denied. ADMIN01B's protocol admits mutations only through installed owners;
OPS01 showed the pattern (an owner installing handlers with `CommandRegistry.with_handler`, a
Django-free read path, a view module, a mounted panel and a browser server op). Three choices
were open: where the owners live and what they depend on, what the operational capability GET
reports, and what the component reads read.

## Decision

1. **Layering.** New production layer `engine.ontology` (depends on the codec only) and a new
   edge `workbench → ontology` (the dependency-rules test, the module map and architecture.md
   updated together). The owners are Django-free workbench packages: `ontology_registry`
   (installs `ont_reg_4`-`9`, serves `ont_reg_1`-`3`, gives the shared admission the module's
   transport head) and `inventory` (the five ARCH-C01 reads). Their routes are `ONTOLOGY_ROUTES`
   and `INVENTORY_ROUTES`; their Django adapters share one transport,
   `views/owned_routes.serve_owned`, which OPS01's operations view now also uses (behaviour
   unchanged). The E201 read shapes the owners share (page, history page, query parameters,
   action availability, wire time, digest) move from `operations/projection.py` to
   `engine/workbench/resources.py`; OPS01's projection keeps its own owner role.
2. **Purposes.** ONT-REG reads and commands run under the grant scope for the purpose
   `ontology registry`; ARCH-C01 reads under `operations inventory`. The shell page serves the
   registry purpose (`data-meaning-purpose`, empty while no owner is connected) and the family
   table as the JSON element `#workbench-ontology-families` (owner `engine.ontology`; the client
   declares no copy).
3. **Prerequisites are served, never computed by a client.** Each lifecycle action of a module's
   `ResourceState` names, as `prerequisite_refs` in order, the exact version it acts on, the review
   rubric, the digest-bound impact and (activation) the approving review; a revision names the
   head. The view and the API client echo them into `ReviewInput`/`parent_ref`. The head's
   activation impact as the server computed it is served as links (`impact_classification`,
   `impact_base`, one `impact_change` per change) with the active modules that depend on it
   (`dependent`); the view renders them and never derives them. History names the reader's own
   actions "you" and another principal by a stable pseudonym (the registry is read across
   tenants, so a principal identifier is never disclosed).
4. **The operational capability GET** (`GET /v1/engine/capabilities`, `arch_c01_4`) lists each
   capability with at least one operation the caller's grant permits; each permitted operation is
   `available` only when its owner is installed in this runtime now (a mutation's handler on the
   registry, and for ONT-REG also its connected registry owner; a read's owner connected, the protocol's own reads once a provider is connected),
   else `unsupported`/`handler_unavailable`; `feature_state` is `supported` (every operation
   installed), `disabled` (some) or `future_unimplemented` (none). `/workbench/registration` stays
   the designed-capability bootstrap.
5. **Components** come from a connected `ComponentSource` (the storage and release owners); none
   exists, so the shipped runtime refuses (typed 503 `components_unavailable`). Each component
   document is validated against the registered D201 `Component` schema with the one schema
   validator before it is served; a health document must be the closed G5 `MetricObservation`
   shape (G5 is not in the schema registry, D-OPS01-5). An invalid or unanswered source is unknown
   current state (503), never a placeholder.
6. **Shipped runtime.** `Runtime.ontology` and `Runtime.components` are `None`, and no command
   provider is connected: every ONT-REG and ARCH-C01 route is a typed 503. Tests and the browser
   server inject a fixture provider, the in-process registry and synthetic components
   (engineered evidence only).

## Consequences

- AC-UI is met at the engineered/fixture layer: Python route tests over the mounted Django stack
  and a Playwright spec driving two principals through the mounted views with direct-HTTP parity
  of lifecycle, digest and transport head. Staging-verified parity is owed (D-FUND05-2).
- The engineering API key alternative stays refused on these routes (D-ADMIN01B-3).
- OPS01's view and projection now import the shared shapes; a seeded difference in either would
  show in the operations suites.

## Alternatives considered

- *A second Django transport per owner*: rejected; `serve_owned` is the same checks once.
- *Reporting capability availability from the design catalog*: rejected; it would claim handlers
  that are not installed.
- *Serving components from a fixture in the shipped runtime*: rejected; it would fabricate state.

## Revisit trigger

A storage/release owner connects a real component source; a durable registry store lands
(D-FUND05-1); the engineering API key is issued (D-ADMIN01B-3); PROOF04 runs the staged parity.
