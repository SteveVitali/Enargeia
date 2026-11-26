# REPAIR01D — Atomic account transitions and current registration reads

- **Sequence:** 115d · **Phase:** admin · **Kind:** ticket
- **base_branch:** current checkout
- **Branch:** proposed stevenvitali/enargeia-v09-repair01d. Root resolves the actual predecessor/base per adoption.md.
- **Depends on:** ADMIN01A1, FUND03, FUND01.2, FUND02.1, FUND02, FUND04, AMEND01
- **Run:** `implement-spec spec=docs/tickets/115d_REPAIR01D__atomic-account-transitions-and-current-registration-reads.md`
- **Gate status:** candidate only. B43 allows reviewed inserts. B47/B48 govern the one draft PR through quality closure and override the installed skill’s direct PR-creation instruction.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh noncompacting complete run below the smaller of 700,000 and actual capacity. See the role-specific forecast and actual-release conditions. A resumed run counts cumulative occupancy.

## Goal

Repair six observed defects along one mounted account-to-registration path. FUND03 owns proof, identity, credentials and the account commit. The registration reader consumes its public current-authority port and owns release classification. The shared client owns the response lifetime, and Shell owns its mounted cleanup. The integration witness spans all three.

## Load

Use the current worker-context sequence, the personal rules, original 115 and 115a with all governing amendments, the adopted generic projector and account-flow readings, and the shared verification, role delivery and adoption documents under `docs/build/planning/v09/admin01a1-repair-plan/`. Read the whole ticket again at gap analysis. Use complete original R6 findings at 28c5fdad and their actual diagnostic bodies/results. Those observations concern internal synthetic states, guarded first writes and local transport. No external reachability, partial mutation or protected disclosure was established. Reconfirm anchors at dispatch.

## In scope — deliverables

Each numbered criterion is deterministic at the fixture layer unless qualified below. For each new decision require both proofs and a valid neighbor as specified in verification.md.

1. **Pending activation (R6-01).** In FUND03 `IdentityAuthority._verify_mailbox`, resolve the exact indexed pending proof, authoritative principal object and principal ID, pending mailbox and its reverse owner under the lock immediately before consumption. Recheck after out-of-lock password hashing. Both token-only and restricted redemption must refuse inconsistent/missing ownership before any activation effect. Check both entry points, including change between the restricted precheck and commit. Observe the first-write boundary and compare proof, verifier, principal state/generation, mailbox evidence, tenant, membership, effect and acknowledgement state. Valid ownership yields exactly one activation, with no usable password/session for public token-only activation. Restricted redemption uses the holder’s password. Keep separate cross-browser password setup, no preclaim and one effect across interleaved same-key callers.

2. **Evidence time at commit and reliance (R6-02).** For initial verification and change-email, use the same historical validity condition before the first locked effect and when resolving retained mailbox evidence. The comparable UTC owner times must satisfy issuance ≤ consumption < expiry, with a positive interval no longer than the purpose ceiling (both use the 86,400 s verification limit). Fresh redemption uses the actual event clock. Retained proof uses its recorded event, method, exact original owner, purpose, proof reference and verifier index. Check absent/incomparable clocks, inverted or excessive interval, pre-issue, exact expiry and later events at both transitions and their resolver. Check the lower inclusive and upper exclusive edge with valid controls. Refusal leaves the account effects unapplied, including mailbox changes, challenge consumption, session/generation transitions and effect records. Preserve the existing bookkeeping for an elapsed pending code. A genuinely consumed in-window proof continues to resolve after later wall-clock expiry and password generations, subject to the current owner at disclosure. Ordinary reset has its own 900 s fresh-code limit. Do not impose public acknowledgement fields on a change-email record.

3. **Restricted password replacement (R6-05).** In `apply_account_action/_mutate`, complete all fallible preparation under the owner lock before the first shared write. Prepare password hash, generation plan (including neighbors and former memberships), replacement secret/ID/verifier, session timestamps, final generation bindings, safe return metadata, actor-bound action and replay record. R6’s ordering criterion specifically requires replacement preparation before shared changes. Check failure of late preparation including metadata construction, unchanged credentials/indexes/generations/actions and legitimate retry. On success exactly one replacement authenticates at the committed generations, old sessions fail, eligible keys survive with correct bindings, replay of the same action yields the safe record without a second secret. Preserve ordinary reset with no new session, and existing sign-in, step-up, immediate-key rotation and conflict paths.

4. **Purpose-specific exact proof (R6-06).** In `_proof_row`, resolve the exact record and indexed request identity, purpose and correctly typed verifier using the existing purpose-keyed digest and constant-time comparison. Establish presence/type of the deciding fields before dereference at their owning check, including principal/mailbox identity, state, expected generation and required times. Check request_id and purpose against their lookup keys, principal_id and mailbox_ref before owner lookup, exact nonnegative integer generation where compared, and comparable UTC clocks before ordering. Public replies require the original nonsecret public_request_id and exact nonnegative committed generation. Establish the facts needed by the public acknowledgement before its fresh effect. Do not use a missing member’s dataclass default as affirmative evidence. Keep lookup independent of freshness. Preserve accepted terms where supplied, valid absent optionals, genuine pending records without consumption evidence and the optional fields of each purpose. Vary record/field shape independently using a pure lookup or pre-effect/copy sentinel. Use the following normal-caller contract.

   | Entry and decision | Authoritative behavior to preserve |
   |---|---|
   | Public verify/reset, fresh | Wire classifier: malformed secret 400 invalid_request, unresolved exact proof/principal 403 proof_required, expired or elapsed pending 410 expired, stale generation 409 stale_generation, other nonpending/refused proof 403 subject to that ordering. Preserve errors reached by later owner checks. Generic signup/reset initiation remains existence-independent. |
   | Restricted verify/reset, fresh | `verify_mailbox` / `complete_password_reset` use `_redeemable`; malformed, unresolved, elapsed, replaced or stale code refuses with restricted 400 invalid_code. Preserve reset owner/mailbox and membership checks, and recheck after hashing. |
   | Verify/reset, historical effect | Both entry forms share the effect keyed by purpose, code and request key. Before copying an existing result require an exact consumed proof, its valid committed generation and current matching eligible owner/mailbox. The public acknowledgement uses its original public request ID and generation; the restricted caller receives its own safe result. A genuine same-key replay can survive elapsed lifetime or later generations, without accepting old authority for a fresh effect. Public consumed/different key gives 409 already_processed; restricted fresh lookup of consumed proof without a matching effect gives 400 invalid_code. |
   | Restricted change-email | Fresh completion verifies the keyed code through `_redeemable`, the new mailbox and active principal, its distinct change-of-mailbox preconditions and criterion 2. Replaced, expired or stale fresh proofs refuse. Existing same-key replay returns a copy of the original restricted result through its own effect lookup before fresh redemption. Preserve its old-mailbox notice, legitimate consumed proof with no committed_generation and no repeated change. There is no public change-email acknowledgement. |

5. **Registration decision and release (R6-03).** `reader._current`, `require_operation`, `read_registration/recheck` and `RegistrationRead.response/_chunks` own this matrix. On an already prepared read, first check continuity of the installed identity authority, realm and provider. Replacement wins even if the old session has expired: before headers return 503 current_authority_unknown; after headers stop cleanly before further bytes. With continuity established, re-enter the matrix at row 1. Exercise the mixed replacement/expiry case alongside unchanged-installation expired and valid session controls. Re-evaluate live identity/current control and validate both the prepared and newly obtained evidence before comparing scopes. Preserve initial protected lookup, pre-serialization, buffered/stream response construction and each chunk including the first. Test the twelve members separately, mixed winning guards, deciding stored subject members, loss on either operand and intact limited visibility. The fixed mounted view returns the existing status-matching closed no-store Problem before headers. Exclude inventory, names, counts, hashes, cursors and existence signals. After headers terminate the iterator normally before further bytes.

   | Order | Server evidence and purpose | Outcome before release |
   |---|---|---|
   | 1 | Current authenticated identity, including session/account validity | 401 unauthenticated; valid identity proceeds. |
   | 2 | Current witness, provider and exact GrantScope | Absent/unavailable/invalid → 503 current_authority_unknown. |
   | 3 | operations and permissions (each exact frozenset of nonempty strings), expires_at (comparable, aware datetime) | Absence or malformed shape → 503 before binding comparison, even with a foreign realm. Empty well-typed sets proceed to permission decision. |
   | 4 | principal_id, tenant_id, principal_scope_ref equal authenticated values; realm equals installed realm; purpose equals workbench_registration; valid expiry is still future | Existing present but non-string or unequal binding, or well-typed elapsed expiry → uniform 404 absent. For a deleted binding member classify the remaining evidence: an established incompatible binding or elapsed expiry still establishes inaccessibility; otherwise incomplete server binding evidence → 503. This is root’s bounded engineering reading. Known foreign realm with missing policy still gives 404. |
   | 5 | policy_epoch is a valid nonempty bounded scalar wire ID; policy_permits, lineage_complete and retention_permits are each exactly True | Any missing/invalid member or lack of affirmative evidence → 503. |
   | 6 | Exact registered operation and current permission, starting with arch_c01_4 for bootstrap | Known denied disclosable act → 403 forbidden. This includes empty well-typed grants. |
   | 7 | Stored Subject, only facts the actual operation requires | Preserve permission-first lookup. Independent review needs an eligible distinct actor for sem_c07_6. Original-operation lookup and precondition reads require selected_scope and selected_operation with both original and lookup permissions. Authoring needs stored kind and its matching kind/action permission. Missing deciding evidence at these guards is the existing safe denial. Unused optional subject members remain optional. |
   | 8 | Visibility, maturity evidence, release-time equal scope/visibility and the included operations | During initial enumeration a denied individual row is filtered. An invalid whole grant/bootstrap, invalid supplied evidence or failed recheck refuses the whole prepared result. Preserve no-evidence maturity representation. A permitted remainder can be empty. After headers stop before more bytes, even when loss occurs after a valid first chunk. |

   Canonical v0.9.1 §16.4 and E201 §§3–4 reserve 400 for malformed requests and 503 for unknown authority/dependency. A missing server binding alone establishes uncertainty. It grants nothing. Preserve the supported order in reader.py and test_reader.py. Record this interpretation, mixed cases and underlying source/behavior in the new immutable ADR at implementation. Report any discovered source contradiction to root.

6. **Physical read lifetime (R6-04).** WorkbenchClient owns the refused Response from fetch completion, through query-to-client handoff, reader attachment and body settlement or disposal. Cancel/release a body stranded before attachment, an attached stalled reader, and an unused unexpected-media-type body. Account for supersession and errors on both sides of the handoff. Retire observations, search/results, pending shared reads and display on authority-loss headers, notify synchronously once. Preserve ordinary status, typed Problem and Retry-After across an idempotent close by a notification subscriber. Provide an unambiguous physical cleanup route to Shell.pagehide/unmount even if invoked during that same notification. A later explicit disposal must settle the pending read and release the underlying connection. A legitimate reset/reentrant replacement cancels only obsolete work; a stale completion cannot publish into or cancel the new session. Preserve registration-vs-resource 404, coalescing, strict decoding, 1 MiB list/2 MiB bootstrap byte limits and polling. Test the three body states and real mounted cleanup, including teardown concurrent with notification. Observe actual reader cancellation/settlement and live loopback peer closure *before* fixture teardown or server completion. Keep ordinary completed typed responses and independently authorized replacement reads as positives.

7. **Integrated evidence.** Complete verification.md on the actual final product/test tree. Drive genuine account setup → sign-in → permitted registration → restricted replacement or ordinary reset → stale session/reads stop → legitimate new read. Compare mounted/direct HTTP with identical actor/scope/version; check unavailable default and injected witness separately. Complete parent 115/115a deliverable, AC, contribution, higher-layer and operating-clause dispositions in adoption.md. Stamp local AC1–7, all six R6 IDs and their existing requirement contributions.

## Tests to write and run

Run the criterion-specific controls above and all checks in verification.md, including the integrated direct and mounted paths.

## Acceptance criteria

- [ ] AC1–AC6 each have independent fixture-layer disposition, fail-before, distinct removal proof and intact positive at its named boundary.
- [ ] AC7 has original-entry integration evidence and exact-head independent dispositions for account, registration and client.
- [ ] **Universal phase-gate AC.** Full implement-spec, self-review, gap and repair, required independent sequence, actual verifications and achieved/required layers, D-rows, immutable ADR/index and operator-only merge. Worker writes exactly one provisional own landing with the parent hold atomically set. Root alone controls final readiness.

## Requirement IDs to satisfy and stamp in the PR

115a retains REQ-P2-EPI-0001/0005, REQ-P2-ELE-0007, REQ-P2-ONT-0008 and REQ-P2-ADMIN-0001/0002/0004/0021. 115b retains REQ-UX-0500/0501 and REQ-P2-ADMIN-0020. Preserve opposite contributions. REQ-SEC-0001/0002 stay with FUND03. No canonical requirement or operation changes owner.

## Cross-cutting invariants

Apply all nine current manifest invariants and the original evidence layers.

## Operating clauses

Read every current manifest Operating rule and include each in the gap table.

## Out of scope

Keep the existing public forms, wire contracts, one in-process authority, structural shell, single shared read client and all owner boundaries. ADMIN02 owns durable identity, FUND05 owns the operational GET, OPS01 the current witness, ADMIN01B the command/receipt path, ADMIN01A2 common inspection. This ticket adds no grant, endpoint, migration, canonical amendment, customer feature or CODEORG move.
