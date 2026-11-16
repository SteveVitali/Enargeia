# OPS01 reviewed landing boundary

Single owner of full T1/T2/T3 current-control mutation, read gate, independent witness CAS, incarnation fencing, selective recovery/reset/readmission. Never split protocol phases across owners.

ARCH-C15 recovery and ARCH-C16 barriers actual handlers/views; ADMIN01 owns shared shell only.

ARCH-C16 barrier reads/actions are owned here; its semantic impact operation arch_c16_4 is RES04A. Before that provider lands, show impact unavailable and deny dependent positive reliance; emergency deny/containment still follows whole G5 protocol. Do not claim complete ARCH-C16 parity until the impact contribution passes.

Integrate earlier FUND06 sole G4 reservation kernel with this whole G5 current-control protocol in the original same-session transaction/lock order. Prove actual current job/root/budget/remaining reserved capacity at every required before_write/live_continuation/retry shortcut; no duplicate reservation authority or cached callback.

Acceptance and later contributions:

- T1 denied+intent; pending witnessCAS; T2 applies controls still denied; readyCAS; T3 fresh finalize under same live pinned context. Unknown outcome remains denied and serialized.
- No durable intended snapshot, positive-cache grant or old ready head authority. Fresh nonce/current guard and ≤64KiB chunks/2-second freshness per adopted protocol.
- Selective recovery requires trustworthy still-live original-primary exclusive frontier session and candidate own locks; reconnect/lost context means reset-only/offline.
- UI/API exposes exact phases/current floor/barrier/history/errors/recovery with actual scoped permission; no hidden headless operational completion.
