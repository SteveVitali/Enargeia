# ADR-328: The eleven operations on generations and releases

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA03B
- **Requirement ids:** REQ-P2-ARCH-0001, REQ-P2-ELE-0008
- **Spec:** canonical v0.9.1 §8, §11.3; 10 (admin API); E201 `arch_c04_1` to `arch_c04_6`, `arch_c05_1` to `arch_c05_5`; O207, O208 (BR-PROOF, MP-CLAIM); ADR-104, ADR-238, ADR-320; D-PROOF03A-3

## Decision

### 1. The operations

| operation | says |
|---|---|
| `arch_c04_1`, `_2` | a generation by the candidate of its last validation; `validated` or `published`. One without a candidate is not listed, and asked for by its ID is 404: E201 requires a manifest, and there is none to show |
| `arch_c04_3` | each validation and publication of it: asked, and what became of it |
| `arch_c04_4`, `_5` | 202: recorded, with its job. Never that it was done |
| `arch_c04_6` | 202: the build was recorded |
| `arch_c05_1`, `_2` | a release by its manifest; `serving, head revision N` or `superseded`; whether a later transaction was recorded to see it |
| `arch_c05_3` | its validation, its publication, when it was seen, and what it was compared with |
| `arch_c05_4` | 202 and done: what two releases pin differently |
| `arch_c05_5` | the served releases |

### 2. What a caller sends is compared, never used

`arch_c04_4` names the generation; an old digest is 412. `checkpoint_ref` must be null and `basis_refs` empty.

### 3. Publishing

The sent manifest must be a manifest with its own digests, and then equal the recorded candidate in every member, the attempt included: 409 `candidate_differs`. None of its members is proof. The job writes the attempt again with its own fence.

The review must `approve`, and its `candidate_ref` must be exactly that manifest (422). Its rubric, readouts, impact and obligations are references that no owner here can resolve. They are recorded as the caller's words (ADR-326 §2), and nothing says that a review took place. Whose review suffices is the operator's to say (D-DATA03B-4).

**Complete readiness.** The shared protocol chooses the phase from the stored purpose, and the handler calls `MilestonePhases.admit` first. No record of a generation stores a purpose, so each publication is an `ordinary_constituent` and keeps its original gates. A claim of complete readiness is 503 while nobody judges readiness, and 409 `complete_readiness_unproven` with somebody, since no protocol is stored. Of the eleven O208 `phase_cases`, the two about a claim are run through this handler. The other nine are of phases that the operation catalog does not give `arch_c04_5`.

### 4. Building

| member | compared with |
|---|---|
| `scope` | one scope of the tenant's latest vector, with every reference that the owner finds of it: 412 `scope_changed`, 409 `scope_differs` |
| `component_refs` | components of the current generation, or none: 409 `component_differs` |
| `expected_heads` | exactly one: the release head of the tenant's publication scope: 412 `stale_head` |
| `validation_plan_ref` | the one registered plan, `row-query/1`: 422 |

The name of the plan is this ticket's; E201 lists none (D-DATA03B-4).

### 5. What is told

ADR-326 §3. The question is asked last, in a snapshot of its own; readers lock nothing. A failure that depends on accepted content, a repair or a decision is told as `refused`; the exact code is in the result of the job's attempt (`arch_c11_2`). An operation's plan and outcome are named without their digests: a digest over few possible contents can be guessed. A kept receipt of a comparison is judged again before it is shown.

### 6. Refusals

| case | answer |
|---|---|
| a changed candidate, generation or operation since the admission | 412 |
| another operation is open, or the rows are in use | 409 |
| the same key again; with one member changed | the same receipt; 409 |
| the COMMIT did not answer | 503 `outcome_unknown`, and again for the same key; the history shows what was recorded |
| a changed policy epoch | 412, nothing recorded |
| an exhausted, absent or unknown budget root | 429, 422, 503 |
| no publication scope for the tenant; nothing connected | 503 |
| another tenant's generation or release | 404 |
| a question, or another `temporal_mode` than `as_published`, in a comparison | 503, 422 |
| a body above 16,384 bytes | 400 of the shared transport, before the owner |

The manifest of the design's example is 8,842 bytes, so a publication of a few scopes fits and one of many does not (D-DATA03B-5).

### 7. The views

Generations are in the operations module, releases and serving heads in the knowledge module, both as on-demand record views. The form for a publication is filled with the candidate that is shown. Its review is blank: the view approves nothing.

### 8. What reviews of recent tickets found, and the answer here

| finding | answer |
|---|---|
| the design may have a table for it | the places are quoted in ADR-323 to ADR-326 |
| a recorded thing is judged by its own cut | every row, reference, repair and edge is read by the generation's vector; a later commit and a second tenant are database cases |
| what was asked of a registry is an input | pinned by the generation's account; the module of each predicate is in the manifest |
| no told digest over an untold small number | plans and outcomes are named without digest; a manifest has only what D201 requires |
| an owner that says nothing | raised, absent, truthy or of another type is "unknown", and refuses |
| hostile sizes | bounds in ADR-323, ADR-325 and ADR-326, asked before the work |
| one order of locks | ADR-323 §2, ADR-325 §1; busy is 409 |
| doubles hide the database | every statement was read against the DDL, and the database cases reach publication, telling and building; damage asserts its row count |
| roots of their own | `fresh_root` in each database case |
| names fit a route | digests without a colon (`routes.addressable`) |
| a guard without a test | 84 offline and 31 database mutants are written and **none has run** (D-DATA03B-6) |

## Consequences

- Nothing is connected in the shipped runtime: each route is a typed 503.
- A release named `compare` could not be asked for. Names are digests, so none is.

## Alternatives considered

- **Show a generation without a candidate with an empty manifest.** It would be an invented document.
- **Look up the candidate and let the caller send only its ID.** E201 requires the whole manifest, and the equality shows that the caller saw what is published.

## Revisit trigger

A stored purpose of a publication, an owner of reviews, or a larger body limit.
