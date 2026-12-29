# ADR-223: OPS04 repair round 2: serialized store calls, credential pairs, binding failures, sealed classes, the book clock and appointment history

- **Status:** Proposed
- **Date:** 2026-12-29
- **Ticket:** OPS04 (141), repair branch `ops04-fix2` from e9f813fb (PR #86)
- **Requirement ids:** REQ-POL-0010, REQ-JOB-0002, REQ-OPS-0002 (layers unchanged: fixture/engineered only)
- **Spec:** ticket 141 AC1-AC5, AC-UI; G4 `/repair_steps`; G5 §6; B71; ADR-219 to ADR-222; the focused
  re-review of 4cb858d7 (3 MAJOR, 9 MINOR, mutants RR1-RR12)

## Context

The focused re-review found that ADR-222's refresh-first read ran the store's journal head outside the
registry lock on the store's one shared connection (a reader broke every write and could fail the
registry closed), that common credential forms passed as verified and were echoed, and that
re-proposing the same artifact dropped its failing regression result. It also found nine minor gaps
and eight surviving mutants. ADR-219 to ADR-222 are pushed and immutable; this ADR records the
corrections.

## Decision

1. **Store calls are serialized** (`engine.use_policy`). Every store call of `PolicyRegistry`, reads
   included, runs under the registry lock: `snapshot()` and `require_fresh()` hold it across the
   `journal_head` read, any refresh and the snapshot itself (`_fresh_held`, `_refresh_held`), so no
   reader ever opens a transaction while a write's is open. `DatabaseRecordStore` adds its own lock
   around every transaction (`_write`, `journal_head`, `writes_after`, `records`), so a caller that
   uses the store directly from another thread waits too. The lock order is always registry then store.
2. **Credential pairs and wider names** (`engine.release.compatibility`). A value holding a
   `key=value` or `key: value` pair whose key is a secret-like name is secret-like
   (`key_value_pair`): libpq keyword DSNs (`password=`, `sslpassword=`), ADO strings (`Pwd=`), JDBC and
   URL query strings (`&password=`, `&token=`) and any such list, case-insensitively. Names now also
   match `pass`, `pwd`, `private`, `auth`, `cookie` and `session` anywhere in the name (plus the earlier
   rules). The module docstring states the regex exactly. A caught value never reaches `observed`,
   `wire()` or the digest (two caught values with one reason give one digest).
3. **A failing result binds its artifact for good** (`engine.release.repair`). Every later regression
   of an artifact digest with a failing result, in any proposal and any repair of the ledger, must
   carry each failing test (`failing_result_dropped`) and may not pass it (`failing_result_flipped`).
   A pass needs a different artifact digest. ADR-222 §1's "a pass needs a new artifact version" and
   AC2's "failing tests retained" now hold on both attack paths (re-propose, second repair).
4. **The journal reader's role** (`durable_records`). `journal_head` and `writes_after` (so `load`,
   `refresh` and every freshness check) refuse with `JournalReaderRefused` (a `StoreUnavailable`,
   nothing read) unless `current_user` is named by a permissive SELECT policy of the journal or is a
   superuser or `BYPASSRLS` role. The installer generates exactly one such policy, for the binding's
   validated writer (`declared_policies(binding)`), and the verifier pins it, so the check is against
   the binding as installed. The table owner under forced row security, which read an empty journal,
   is refused; no snapshot is served from that read.
5. **Appointment history and causes** (`engine.use_policy`). `PolicyRegistry.load(...,
   appointment_history=((last_epoch, appointments), ...))` judges each replayed row by the appointments
   in force through its epoch; a row after the last entry by the current `appointments`. Removing an
   appointment therefore never makes the history it authorized unloadable, and the removed actor
   writes nothing new. The journal does not record appointments: the nine pinned kinds have no home
   for them (F1 bodies are exact; `record_kind` is a CHECK of the pinned B71 SQL), so recording them
   needs new SQL (D-OPS04-14, owner the operator). `ReplayRefused` carries the epoch, the fact and the
   reason; `PolicyRegistry.unavailable_cause` keeps why the last `snapshot()` answered `None`
   (cleared once it serves again) and `StaleRegistry` chains it as `__cause__`. A lost commit outcome
   that fails the registry closed is kept as the cause too.
6. **Sealed evidence class** (`engine.release.compatibility`). `CompatibilityMatrix.__post_init__`
   refuses a class this package may not mint (`evidence_owner_unconnected`), and `require_verified`
   refuses anything but an exact `CompatibilityMatrix` (`matrix_not_minted`) and re-checks the class,
   so a directly built or forced matrix never claims `staging`, `live` or `human`.
7. **The operational book's clock** (`engine.release.operational`). `OperationalBook(clock)` (UTC now by
   default) stamps every record (`recorded_at`) and every incident transition; `detect` and `advance`
   take no caller time. A record's `at` after the book's clock is refused (`time_in_future`).
   Resolution counts only a canary recorded after the detection and a review recorded after that
   canary, by record sequence (never `at`). Transition times strictly increase
   (`transition_time_not_after`); a clock that answers no aware instant is `clock_invalid`.
8. **Data files by extension** (`engine.release.licenses`). `path_category` reads every suffix of the
   file name (`a.csv.gz`), wherever the file sits: any suffix in `DATA_EXTENSIONS` is data; a final
   suffix in `SOFTWARE_EXTENSIONS` or a name in `SOFTWARE_NAMES` is software; anything else is `None`
   and refused (`category_unknown`), never software by default. `NO_PUBLICATION` still refuses all.
9. **ARCH-C17 capacity per author** (`engine.workbench.qualification`). The 429
   `qualification_records_full` counts only the caller's own records (`RECORDS_PER_AUTHOR`), the same
   namespace as reads, history, list and the compare-and-set; it reveals nothing of other members'.
   Chosen over a tenant-wide limit, which would let one member exhaust the tenant and disclose that
   others' records exist. The per-author reading itself is routed to the operator (D-OPS04-12 (e)).
10. **The suite's rebuild comparison** (`tests/support/policy_store.py`). `rebuild_problems` and
    `mirror_problems` skip only a registry that failed closed (`_failed`) and never call `snapshot()` on
    the registry under comparison (it would refresh it): its own state is compared with a fresh `load`.
11. **Untested guards pinned.** Tests kill the re-review's surviving mutants RR1 (plan swap alone), RR4
    (now: future-dated review refused), RR5 (later failure by sequence), RR6 (agent deployer), RR8 (NUL
    in `expected_previous`), RR9 (one of two failing tests passing), RR10 (each pair of the three
    principals) and RR12 (revocation without `supersedes`).

Changed existing assertions (intent kept): the operational tests inject a `BookClock` and no longer pass
times to `detect`/`advance`; in `test_a_canary_and_review_from_before_the_detection_never_resolve_it` the
"review not after the canary" case is now a review *recorded* before the canary (the book's order, not
the caller's `at`, decides).

## Consequences

Concurrent evaluations and writes on one registry are serialized, at the cost of reads waiting for a
write's transaction. Loading a history written under other appointments needs their history from the
operator until D-OPS04-14. A software artifact holding `.json` or other data-extension files needs a
data rights entry for them. Nothing ships a grant.

## Alternatives considered

A separate read connection for the head (rejected: a second connection per store, and the head would
still race the registry's own epoch). Recording appointments as payload of the registry kinds (rejected:
F1 rows have no payload, so history would be partial). An allowlist of non-secret configuration keys
(rejected for this round: no owner of that list exists; the pair rule covers the reported forms).

## Revisit trigger

A multi-process mount of the registry (D-FUND04-2), an appointment fact kind in the journal
(D-OPS04-14), a connected evidence owner seam (D-OPS04-11), or the operator's reading of D-OPS04-12.
