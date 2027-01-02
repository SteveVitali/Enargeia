# ADR-326: Release operations, what is told, and what two releases differ in

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA03B
- **Requirement ids:** REQ-P2-EPI-0003, REQ-P2-ELE-0008
- **Spec:** canonical v0.9.1 §8, §11.1, §11.3; 08 §5, §6; D201 rule 15; ADR-106, ADR-125, ADR-294, ADR-301, ADR-320, ADR-321 §3

## Decision

### 1. One attempt

What an operation did is recorded in the transaction that did it. A refusal undoes everything, and then only the refusal is recorded. Whatever is raised before the COMMIT had no effect. When current control ended, not even the refusal is recorded, and the kernel tries again. A new key is never the way out of an unknown outcome: the same operation is settled by `recorded`.

### 2. A review is kept and proves nothing

The operation's plan keeps the sent review word for word, its remaining obligations included. No gate relies on it. What it must say to be admitted is in ADR-328 §3.

### 3. A release is told whole or as what never was

A manifest names every cut, the references and the component digests. So it is told only while each of its serve uses stands in each of its scopes, no scope has a barrier, and no open repair holds anything by its cuts. Otherwise it is in no list, head, comparison or history, and its ID answers 404 like one that never was. If nobody can say, the answer is 503.

Canonical §8: "restricted results must not leak existence/count through history, aggregates, degree or cache". The same sentence also asks that "every partial/budget-truncated/unavailable result exposes its limitation". This follows ADR-320 and ADR-321 §3: every answer says the same constant words, and none says that something was left out.

Two answers together can show it: the history of a generation keeps that its validation completed, while its candidate answers 404. So a holder of `engine.operations.read` can learn that something restricts the release now, and not what. This is for the operator to confirm (D-DATA03B-4).

An open repair holds every release that an affected assertion is in, also an older one.

### 4. A comparison

`differences` compares what two manifests pin, member by member, each scope, component and reference by its own name. The result is sealed with at most 500 rows and the number of all. It answers no question from the rows; that needs the compiler. It is found again under its command, so a repeat makes no second one.

### 5. The consumer domain `publications`

Every published release rests on each assertion accepted by its cuts, closed ones too (D-RES04A-3). 08 §6: "publication/projection→membership for content and control for release". An assertion is content, so its edges have the role `membership`; the uses and barriers of a release are no nodes that this domain is asked about. With more than were asked for, the answer is "unknown" and never a part. Nothing connects the domain in the shipped runtime.

## Consequences

- One list costs: at most 200 manifests, one question for each serve use, scope and manifest, and one reading of at most 100,000 accepted assertions against the open repairs. Above that it is 503 `release_exceeds_bound`.
- What is restricted after the reader's last snapshot is withheld from the next answer, and not from that one.

## Alternatives considered

- **Tell a withheld release by its ID alone.** Its existence, its order and its time would then tell of the restriction.

## Revisit trigger

The operator's answer to D-DATA03B-4, with D-RES01C-5, D-RES04A-4 and D-DATA02E-2.
