# REPAIR01D affected recheck

Frozen 2026-11-20T05:55:38Z UTC at `0dd9d7b58f67c7d97b6b4c6a4d4dada7428a5d96`. Base `be1034e3d4b8abfd248e106b39a8ada2aa72c423`.

- `frontend/src/client.ts` SHA-256 `3f3d5f71e26562cd2318e2b672be4704adfc527a381c3a29ac0e3cb1dc307264`
- `frontend/tests/client.test.ts` SHA-256 `39d921d83791a47850bcdb90c386e9f389161ed320aff76a37dc54e47573c1fe`

## Major — equivalent capability queries can deliver an obsolete page after a visible refresh

In `frontend/src/client.ts:739–742`, the caller's insertion order determines the fetch path. Only the retry resource key uses the sorted parameters. At lines 788–802 and 641–654, the shared-read lookup, replacement and supersession notification all use the unsorted path. A valid query with unique named parameters can therefore have two independent freshness identities.

The public poll source/project form allows a projection to complete asynchronously. In `recheck.test.mjs` the first projection holds the validated page for cursor “record” and limit 2. A second observer receives a visibility event and reads the same named parameters as limit 2 then cursor “record”. With unchanged policy epoch, it presents page-3. Releasing the first projection then presents page-2. The same-order neighbor correctly reports supersession (409). A changed cursor correctly permits the older independent observation. The identical reverse-order test against the actual prior client suppresses the old projection (409). See `intact.log` and `base-1.log`.

115a deliverable 4 and E201 §2 require a fresh authorized visible read. Repair criterion 6 preserves coalescing and stale-result suppression. The shipped same-epoch same-query test at `frontend/tests/client.test.ts:2215` and equivalent-order resource deadline case at line 3261 establish both sides of this contract. The consequence is presentation of an older resource observation as current after the replacement has completed. The defect affects the exported typed page client and poll composition. The mounted Shell currently requests only registration, which has a fixed path. This finding establishes a same-session freshness failure with fixture metadata. It makes no claim of unauthorized access or a backend defect.

Keep the requested fetch URL compatible with the existing transport assertion. Use one identity for ownership, sharing and invalidation of equivalent named queries. Verify ordered and reordered same-query neighbors, and preserve independent cursors and the retained newer-GET positive. Return to root for repair and a fresh affected recheck on this ticket.
