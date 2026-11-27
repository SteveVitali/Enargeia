# ADR-103: ADMIN01A2 repair round — pressed focus, bounded graph output, read failures, module list and reflow

- **Status:** Proposed
- **Date:** 2026-11-27
- **Ticket:** ADMIN01A2 (115b), repair round after the contract review, the adversarial audit and hosted CI
- **Requirement ids:** REQ-UX-0500, REQ-UX-0501, REQ-P2-ADMIN-0020; finding APP-18
- **Amends:** ADR-102 (pushed, immutable; this record corrects and extends it)

## Context

Two independent passes over ADR-102's head (29946dbf) and hosted CI found: the pressed-button
outline out-specified `:focus-visible` (a focused pressed button lost its 3 px ring); the graph
outline rendered once per simple path (exponential within 200 nodes / 500 edges); invalid
producer limits (NaN, Infinity, negative, fractional) bypassed the graph caps; a reason code
such as `__proto__` read an inherited property; relation identity merged A→B and B→A; the
shell's read-failure behaviour was undecided against the contract; no test proved observed text
renders as text; a malformed served module list silently emptied the navigation (APP-18); the
inspection and shell imported each other's `Status`; the "Remaining duties" panel read duties
the registration does not state; and on Ubuntu Chromium the 320 px reflow test failed
(`scrollWidth > innerWidth`).

## Decision

1. **Pressed cue and focus.** A pressed button's cue is an underline (it survives focus and
   forced colours); its inset 2 px outline applies only `:not(:focus-visible)`, so a focused
   pressed button shows the global 3 px `--focus` ring at 3 px offset (E201 §7, WCAG 2.4.7).
2. **Graph outline renders each node and relation once.** A node's relations are listed under
   its first appearance; a later appearance says "its relations are listed above". The outline
   has at most nodes + relations entries; the node and relation tables still list every node and
   relation. Outline React keys are the collision-free relation key `edgeKey` (JSON of
   from, to, label), exported from `bounds.ts`.
3. **Relation identity.** `neighbourhood`'s adjacency entries are `Adjacent` with an optional
   `incoming` flag (the relation points at the expanded node). A relation is its direction and
   label: A→B and B→A are two relations; one relation reached from both ends (outgoing at A,
   incoming at B) is one. ADR-102 §8's "a relation reached from both ends counts once" keeps its
   intent; the bounds unit test's undirected path input now marks the reverse end `incoming`
   (inputs changed, expectation `a-b`, `b-c` unchanged).
4. **Producer limits are validated.** A requested limit that is not a safe integer ≥ 0 is not
   applied: the default bound applies and the refusal is listed with the graph's omissions. 0 is
   valid (the strictest). `pageOf` keeps its documented rule: size 0 or NaN takes the default 50,
   a negative size is 1 row, a non-finite start is 0.
5. **A failed read is an authority change (decided against the contract).** The contract keeps
   a draft "through ordinary conflict" and discards it "at session/realm change". A1's client
   drops its policy epoch and signals `onAuthorityChange` on every failed registration read, a
   lost connection included (`api/client.ts` `invalidateRegistration`): after a failure it no
   longer knows the current authority. So every failed read discards the inspection's
   selection, draft and held observations (the shell also calls `forget()` in its failure
   callback, so the rule holds independently of the client's notification), and nothing held is
   shown as current or stale. An ordinary conflict remains only a changed observation under an
   unchanged authority (`Observed.revision`), and the draft survives it. Pinned by the browser test
   "a lost connection is an authority change…"; ADR-102 §3 is read with "and every failed read".
   The decision is revisited with the A1 client's authority semantics (ADR-102 revisit trigger).
6. **Observed text is text.** A unit render suite (`tests/unit/render-components.ts` bundles
   the components with the project's esbuild and server-renders them) feeds markup and
   `javascript:` strings to the resource header, evidence table, version diff, graph labels,
   state notice and action menu and asserts the output carries them escaped.
7. **Reason codes and the module list.** `reasonText` looks codes up in a `Map`; an object
   property name is an unknown code. `servedModules` returns `null` for a missing, unparsable,
   empty or malformed list, including a key that is not a route key (`^[a-z][a-z0-9-]*$`; keys
   become URL path segments) and a repeated key. The shell replaces the server-rendered
   navigation when it mounts, so a `null` list is shown as an `unknown` state in the navigation
   ("The workbench module list this page serves could not be read; reload this page."), never
   as an empty navigation. The unit test's former expectation that `[]` parses to no modules is
   now `null` (same intent: no usable list).
8. **Read status type.** `ReadStatus` and `refusalStatus` move to `src/api/read-status.ts`,
   exported from `src/workbench-client.ts`; `shell/status.ts` keeps only the status-line
   messages (`satisfies Record<ReadStatus, string>`). `readDisplay(status: ReadStatus)`;
   `workbench-inspection.ts` re-exports `type ReadStatus`. The inspection no longer imports
   from `shell/`.
9. **Corrected component APIs (ADR-102 §2).** `ResourceHeader({kind, id, version, status,
   observedAt?, now, authority?, omissions?, headingRef?})`: `authority` names the authority
   the observation was read under, `omissions` states what the observation does not carry.
   `ActionMenu`'s `disabledReason` is linked to each disabled control by `aria-describedby`.
   `DraftForm` re-checks `disabledReason` on submit. `BoundedGraph` marks the selected relation
   row pressed. The inspection's refocus flag is state set with its generation, not a ref read
   during render.
10. **Typed expression editor (E201 §7).** Not built here: no mounted resource carries an
   expression. Deferred to D-ADMIN01A2-3, owned by SEM02A (134, typed rules/transforms and the
   operator registry), with SEM01C (135, mapping review) composing it; it builds on `DraftForm`
   (labelled fields, error summary, base/conflict, stale disabling) and adds its own grammar.
11. **Evidence, not duties.** The mounted obligation panel is titled "Evidence not yet recorded
   as done" and names no owner the registration does not name ("not named by the registration
   (its operations' handler owners: …)"). ADR-102 §6 is read with this title. `ObligationPanel`
   itself is unchanged for owners that record duties.
12. **Reflow on any platform's fonts.** The overflow on Ubuntu was text overflowing its own box:
   the resource header's "Not in this observation" value in a narrow grid column (unbreakable
   words in a `dd` without wrapping). `#inspection` and `#activity` set `overflow-wrap: anywhere`
   (inherited), and below 480 px the header's definition list is one column. The reflow test now
   also runs with a wide font stack (Verdana, else DejaVu Sans, +0.02em letter spacing, applied
   through a constructed stylesheet because the CSP refuses inline styles) and reports every
   element and every text run past the viewport outside the labelled scroll regions; its
   assertions are unchanged or stricter (element edges now `> innerWidth`, no 0.5 px tolerance).
13. **Corrected measurement (ADR-102 §7).** ADR-102 §7's 98.6 kB was measured at 794f0883. At
   the ADMIN01A2 closeout head the shell measured 99,273–99,276 B compressed (3 runs); the
   repair-round figure is in the run ledger's repair round. Both are within the 153,600-byte
   design target and are not production evidence.

## Consequences

- D-ADMIN01A2-1 (REQ-UX-0501 staging/live legs) and D-ADMIN01A2-2 (code splitting for heavy
  modules) stay OPEN as ADR-102 opened them; D-ADMIN01A2-3 (typed expression editor) is new.
  D-ADMIN01A1-1/-2 keep the notes ADMIN01A2 added.
- Changed test expectations, each with its intent kept: the bounds path input (§3), the
  module-list `[]` case (§7), the obligation panel title and owner text (§11), and the reflow
  test's diagnostics and extra wide-font passes (§12).
- A single removal of the shell's failure-callback `forget()` stays unobservable while A1's
  client signals an authority change on every failed read (§5): the two layers cover each other,
  and the combined removal is the decisive control.

## Alternatives

- Keep the selection and draft through a lost connection and show the held observation as
  stale: rejected; after a failed read A1's client no longer holds the authority the observation
  was read under, and the contract forbids a client cache of unauthorised results.
- Cap the outline depth instead of listing each relation once: rejected; the depth cap alone
  stays exponential in fan-out.
- Clamp invalid producer limits to 0 (strictest): rejected; a malformed limit is a producer
  defect to report, and the defaults are the library's own bounds.

## Revisit trigger

Any change to A1's authority-change semantics for failed reads; the first owner that mounts an
expression-bearing operation (D-ADMIN01A2-3); the first producer that supplies graph limits.
