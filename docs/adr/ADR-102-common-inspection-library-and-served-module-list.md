# ADR-102: The common inspection library, its mounted capability inspection, and the served module list

- **Status:** Proposed
- **Date:** 2026-11-27
- **Ticket:** ADMIN01A2 (115b)
- **Requirement ids:** REQ-UX-0500, REQ-UX-0501, REQ-P2-ADMIN-0020; contributes to REQ-P2-EPI-0005, REQ-P2-ELE-0007, REQ-P2-ADMIN-0001/0021; finding APP-18
- **Spec:** docs/tickets/115b_ADMIN01A2__accessible-common-inspection-and-mounted-parity.md; packet docs/build/planning/v09/packets/ADMIN01A/prose.md (E201 §§2, 5, 7; spec §17.7); H6 §§2, 4, 5

## Context

ADMIN01A1 mounted one React tree with one realm-bound read client, the registration poll and
H6 tokens, and left "Common inspection panels are not available yet" in the shell. E201 §7
names the common components (resource header, evidence badge, permission-aware action menu,
version diff, typed expression editor, paged data table, graph-plus-table, progress/ledger,
command preview, durable receipt, conflict resolver, obligation panel) and the display states
every one of them must present. ADMIN01B composes the command preview, durable receipt and
conflict panels from these primitives. Today the only authoritative observation the workbench
can read is the filtered capability registration: no domain handler, receipt, job, budget or
history read is connected, and every listed operation is `unsupported` /
`handler_unavailable`. CODEORG01 finding APP-18 found the module list declared twice (server
`routes.MODULES`, client `modules.ts`).

## Decision

1. **One library, one public module.** `frontend/src/inspection/` holds the library by
   responsibility: `display-state.ts` (the eleven typed display states, `readDisplay` mapping
   the shell's read status to a state with a safe reason and owner, `observationState` /
   `STALE_AFTER_MS` = 90 s, `ageText`), `bounds.ts` (`PAGE_SIZE_DEFAULT` 50, `PAGE_SIZE_MAX`
   200, `pageOf`; `GRAPH_LIMITS` 3 levels / 20 roots / 200 nodes / 500 edges, `neighbourhood`
   which applies the stricter of a producer's limits and these and reports every cut;
   `fieldChanges`), `state-notice.tsx` (`StateNotice`, `ProgressLedger`, `ObligationPanel`),
   `resource.tsx` (`ResourceHeader`, `EvidenceSummary`, `ActionMenu`, `VersionDiff`),
   `paged-table.tsx` (`PagedTable`), `bounded-graph.tsx` (`BoundedGraph`), `draft-form.tsx`
   (`DraftForm`), `capability-inspector.tsx` and `activity-drawer.tsx` (the two mounts).
   Consumers import from `src/workbench-inspection.ts` only, as the client is imported from
   `src/workbench-client.ts`.
2. **Component APIs for ADMIN01B.** `StateNotice({state})` renders any `DisplayState` as text
   with its label (never colour alone, never a live region). `ResourceHeader({kind, id,
   version, status, observedAt, now, headingRef})`. `EvidenceSummary({caption, axes})` with
   `Yes / No / Not recorded`. `ActionMenu({label, actions, onInvoke?, disabledReason?})`: an action becomes a
   control only when its state is `available` **and** the caller supplies `onInvoke`; every
   other action states its reason and owner; `disabledReason` (set while the observation is
   stale) disables every control and says why. `VersionDiff({before, after})` over flat observed
   records. `PagedTable({caption, rows, columns, rowKey, rowLabel, selected?, onSelect?,
   actionText?})`. `BoundedGraph({label, hood, depth, maxDepth, selected, onSelect,
   onExpand})` takes a `Neighbourhood` from `neighbourhood(...)`. `DraftForm({legend, fields,
   base, applyText, onApply, disabledReason?})` keeps its draft in memory, marks a conflict
   when `base` changes after the first edit, validates on submit into a focused error summary
   with links, and does not submit while `disabledReason` is set (stale).
   `ProgressLedger({label, progress: {completed, total|null, unit}})` never guesses a total.
   ADMIN01B passes its own `base` (expected version) and `onInvoke` (its typed command
   transport); the library holds no transport, no cache and no authority.
3. **The mounted inspection reads nothing itself.** `CapabilityInspector` receives the
   shell's current and previous observations of the one registration poll. The shell keys it
   by an authority generation that increments on every `onAuthorityChange`, refusal and page
   exit, so a session, realm or policy-epoch change discards its selection, filter draft and
   held observations (a policy-epoch change is an authority change in the A1 client, so it is
   not an "ordinary conflict"). An ordinary conflict is a changed observation under the same
   authority (`Observed.revision`), and the draft survives it.
4. **Typed refusal to safe owner, in capability words.** Until the current-control, job/budget
   and receipt services exist, the blocked owners are "the current-control service", "the
   registration service", "your access administrator", "sign-in", "your browser settings"
   and, in the activity drawer, the handler owners the registration itself lists for the
   durable command status capability (`E201-OPS`) or else "the command and job services". No
   receipt, job, budget root or completion is rendered; the drawer is a typed blocked state.
5. **Honest history.** The registration has no connected history read. "Observed changes"
   compares the previous and current observations this page received (field by field); with
   none it shows an `unknown` state naming the missing history handler. It is never presented
   as stored history.
6. **Remaining duties are derived only from recorded evidence.** The obligation panel lists
   each evidence axis not recorded as true (`recorded as not done` / `not recorded`). Its owner
   reads "not recorded; the registration lists the handler owners …": the registration names
   no owner for a maturity duty, so none is inferred. It invents no other duty.
6a. **Announcements.** The shell's status line stays the page's one `role=status`. The
   inspection adds one polite live region that speaks only when the held observation becomes
   stale; paging moves focus to the caption (which carries the row range) instead of a live
   region, so the range is read once. The activity drawer shows the read's own display state
   whenever the registration is not current, never an empty registration.
7. **Heavy views are deferred, not code-split.** The relations graph and the observed changes
   are computed and mounted only when their disclosure is opened; tables render at most one
   page. The bundle stays one `workbench.js`: code splitting would need hashed chunk files
   outside the fixed asset route table (`routes.py` binds exactly three bundle paths), which
   is a transport change for the shell owner. Measured with this library mounted the shell
   transfers 98.6 kB compressed (target 153,600 B). A heavy editor that pushes the shell past
   its budget must bring code splitting with its own asset routes.
8. **Graph presentation.** The graph is a keyboard outline of nodes by depth (no canvas, no
   drag, no animated layout) plus every node and every relation as paged native tables; all
   three select through one handler (relations by their edge object, never by re-parsing a
   key), and a relation reached from both ends counts once against the edge bound, and selecting a capability node opens the same detail the table's
   Inspect action opens. Expansion is an explicit new bounded request (one level at a time).
9. **The module list has one owner (APP-18).** `engine.workbench.routes.MODULES` is served in
   every shell page as `<script id="workbench-modules" type="application/json">`
   (`json_script`); `shell/modules.ts` only parses it (`servedModules`). The server-rendered
   no-JS navigation already used `MODULES`.
10. **Test server.** `tests/support/workbench_server.py` gains two fixture commands mirrored in
   `ServerCommand`: `widen` (the fixture provider grants every catalog operation and shows
   every capability, for paging and graph bounds) and `advance_epoch` (a new policy epoch).

## Consequences

- REQ-UX-0500/0501 and REQ-P2-ADMIN-0020 reach the engineered and fixture-verified layers for
  the registration the workbench can read. Their staging (actual current control, transport,
  device/network, AT matrix), human-completed (H105 representative keyboard/AT tasks) and
  live-executed (REQ-UX-0501 production observation) legs stay owed under D-ADMIN01A1-1 and
  D-ADMIN01A1-2. Injected positive current control is engineered evidence only.
- Domain-specific inspection (catalog sources, mapping editors, query results with the seven
  temporal modes, resolution, jobs, budgets, receipts) arrives with each domain owner, which
  composes these primitives. No interactive grid is mounted, so the WAI-ARIA grid rules apply
  first to the owner that adds an editable grid.
- The 100 ms figure is local feedback only; the recorded samples are activation-to-render
  times in headless Chromium on a loopback fixture server, not backend completion and not a
  production percentile.

## Alternatives

- Code-split heavy views with esbuild `--splitting`: rejected for now (decision 7).
- A second client-side copy of the module list kept equal by a test: rejected; APP-18 asks
  for one owner.
- Polling or fetching per component: rejected; the shell's one client and poll are the only
  reader (A1), and components receive observations.
- ARIA grid for the capability table: rejected; it is read-only, so native tables apply (E201 §7).

## Revisit trigger

The first domain owner that adds a heavy editor or an editable grid; the first connected
history, receipt or job read (ADMIN01B, OPS02, FUND06); any change to the A1 client's
authority-change semantics.
