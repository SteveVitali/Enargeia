# ADR-045 — Deliver registration results to each current observer

- **Status:** Proposed, pending independent review
- **Date:** 2026-11-20
- **Ticket:** REPAIR01D
- **Requirement ids:** REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0004, REQ-P2-ADMIN-0021
- **Spec:** 115d criteria 6–7, 115a deliverable 4, canonical §16.4, E201 §§2–4, ADR-038 and ADR-041–044

## Context

Two polls can share one registration promise. At `5fc4db6a` its first failure callback could reset the client and obtain a valid new registration. Its second callback still received the previous request’s 503 and stopped polling. A direct caller could also consume a nested entry from the Problem and change the data later observers received. Independently, the mounted test counted a normal 200 that preceded its stalled 503.

## Decision

WorkbenchClient associates a successful decoded page with the session and read generation that published it. It associates the local closed-read error and the initiating HTTP error with the same refusal and bounded diagnostic decode. The associations are private weak keys. Direct callers retain native shared promise identity. The error exposes detached Problem snapshots, including each field diagnostic and recovery action. A caller consuming a list can retain its own snapshot. The initiating HTTP failure and the local 401 for a new direct read on a retired client keep their respective meanings.

Client-backed polls supply a source read and a projection. The poll captures ownership from the original decoded page before invoking the projection. It checks again immediately before presenting the projected result and after the observer returns. This also covers a source or projection that yields, and a projection that returns only scalar state. Standalone polling continues to accept an ordinary observation callback. A callback that discards the original successful page before passing the observation to the poll carries only the poll invocation’s own generation. The Shell uses the source-bound form.

Every poll that receives a client refusal checks the owner at presentation. A current observer gets the actual status, complete typed Problem and Retry-After. A completed observation superseded by a valid replacement yields local 409. A cancelled pending diagnostic retains local 401. Explicit closure stops polling. When a callback has installed a valid replacement, subsequent scheduling uses the existing cadence for that replacement. A terminal decision and retry deadline belong to the scope that produced them.

## Consequences

The mounted request listener keeps each matching request in order. The first genuine mounted 503 identifies the start of the measured interval by its request object. The test requires that object to be present and counts it and every subsequent request through presentation, including requests started before the headers arrived. The original expected count is one. Rendered clearance, OPS01 text, same-session direct 503, open peer, explicit pagehide closure and complete renewed mounted/direct JSON equality retain their original assertions.

The verification covers isolated client and mounted fixture behavior. F037 and D-REPAIR01D-1 retain the original outstanding proof. The fresh affected review, full-ticket review, primitive and whole-A1 audits and integration remain with the coordinator.

## Alternatives considered

A single check when the transport settles cannot account for a reset inside an earlier consumer’s callback. Capturing only the synchronous start of an arbitrary read loses the source when the adapter first awaits. A shallow copy shares the nested recovery-action and field-error arrays. Moving the request listener to after receipt of the 503 headers loses the physical request that produced those headers.

## Revisit trigger

Recheck when a new client-backed polling consumer, shared response type or projection changes the read’s ownership, diagnostic representation or scheduling contract.
