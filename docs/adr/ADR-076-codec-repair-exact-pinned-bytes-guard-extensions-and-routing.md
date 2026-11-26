# ADR-076 — CODEORG03A repair: exact pinned bytes, decisive order test, guard extensions and routing

- **Date:** 2026-11-26
- **Status:** Accepted
- **Ticket:** CODEORG03A (115g), B45; repair round after the independent review and the whole-diff audit of PR #40
- **Requirement ids:** B45; CODEORG03A AC2, AC4 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115g_CODEORG03A__engine-codec-package.md
- **Amends:** ADR-075 §2, §6, §7 (ADR-075 is pushed and stays as written)
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

The review found no major issue. It found these gaps:

- The test that claims the stdlib view is read only after the strict parse did not fail when the
  order was reversed.
- The pinned loader hashed whatever buffer it was given. ADR-075 §2 says that once the strict
  parse succeeds, `json.loads` cannot fail. That holds only for exact `bytes`. A `memoryview`
  passes the hash and the strict parse, and then `json.loads` raises `TypeError`. A `bytes`
  subclass hashes as its buffer, but `json.loads` reads it through the subclass's own `decode`,
  so the two views can differ.
- The sole-owner guard listed avoidable evasions as known limits.
- Two data00j0 test names claimed a comparison with a SEM00F helper that no longer exists.
- Some documents still named the old codec path.

## Decision

1. **The parse order is pinned by a spy.** In
   `test_a_strict_parse_failure_stays_a_codec_error_and_no_plain_view_is_read`, `pinned.json` is
   replaced by a recording `loads`. For each strict-parse failure, including `b"not json"`, the
   test requires a `CodecError` and no plain read. It also checks that the spy sees the one
   plain read of good bytes, so the spy cannot be bypassed without the test noticing. If the plain
   read moves before the strict parse, the test fails.
2. **Only exact `bytes` or exact `bytearray` are hashed or parsed, through one snapshot.**
   `require_pinned_bytes` accepts `type(data) is bytes` (used as is) or `type(data) is bytearray`.
   A `bytearray` is copied once with `bytes(data)` *before* the hash. For an exact `bytearray`,
   `bytes()` cannot be overridden. Everything else raises
   `TypeError("<name>: a pinned document is exactly bytes or bytearray, not <type>")` before any
   hash: a subclass of either, a `memoryview`, `str`. `require_pinned_bytes` returns the snapshot.
   `load_pinned_json` and `load_pinned_views` parse that snapshot, and the stdlib view reads the
   same object. So the hash, the strict parse and the plain view read one immutable object, and a
   later change to a caller's array cannot reach them.

   Why `bytearray` stays accepted: a `bytearray` loaded at 5ffdc0c9 (hashlib, the codec's `parse`
   and `json.loads` all take it). Keeping it keeps every consumer's results and exception
   behaviour, as the contract requires. No current caller passes one.

   Why subclasses are refused:
   - A `bytes` subclass hashes as its buffer, but stdlib `json` reads it through the subclass's
     own `decode`.
   - A `bytearray` subclass could copy as another text through `__bytes__`.

   Copying either would not help, so both are refused. That matches data00f1's own `source-type`
   rule (ADR-033), which data00f1 still applies first.

   This corrects ADR-075 §2. `json.loads` cannot fail after the strict parse for the immutable
   snapshot. At 5ffdc0c9, though, a `memoryview` made `json.loads` raise `TypeError`, and a
   `bytes` subclass produced a forged plain view (reproduced). The loader raises `TypeError`, not
   `PinnedSourceError`, because the input has the wrong type and its digest was never compared.
   Every current caller passes `Path.read_bytes()` output, `str.encode()` output or `bytes`
   test data, so the full suite is unchanged.

   Tests:
   - `test_only_exact_bytes_are_hashed_or_parsed`: a `bytes` subclass with a forging `decode`, a
     `bytearray` subclass with a forging `__bytes__`, `memoryview`, `str`. A `hashlib` spy records
     no hash.
   - `test_a_bytearray_loads_as_its_bytes_through_one_snapshot`: the same result as the equal
     `bytes`. The hash, the strict parse and the plain read see one `bytes` object. Mutating the
     array after the call changes no view.
   - `test_both_views_come_from_the_one_accepted_bytes_object`.

   A mismatch still hashes twice, once in the patched seam `sha256_problems` and once for the
   message. That keeps the seam decisive for data00j0's control, and the extra hash is on the
   failure path only.
3. **Guard extensions.** These are checked by seeded controls in
   `tests/architecture/test_codec_sole_owner.py`.
   - `StringFolder` now folds `chr(n)` and `str(n)` of an integer literal, or of a name bound to
     one. So `chr(126) + "1"` is the escape `~1`. The fold is exact, and it is shared with
     `codec_violations`, which only gets stricter. Every engine module still passes both scans.
   - `_parses_json` now finds the codec's `parse` through its dotted path
     (`import engine.codec`, then `engine.codec.parse`).
   - It also finds a `json.JSONDecoder` constructed by any import form.

   What remains is recorded as D-CODEORG03A-3 with CODEORG03B as the landing:
   - typed-comparison copies;
   - names computed at run time;
   - a hash and a parse split across modules.

   CODEORG03B owns the codec tests and reads `tests/support/codec_guard.py`. The module map
   names CODEORG02 as the guard's creator, and CODEORG02 has landed.
4. **Test names.** In `tests/engine/data/data00j0/test_e1_repairs.py`, two tests are renamed.
   Their assertions are unchanged.
   - `test_pointer_resolution_agrees_with_the_sem00f_helper` becomes
     `test_the_sem00f_pointer_binding_resolves_as_the_codec_pointer`.
   - `test_value_comparison_agrees_with_the_sem00f_helper` becomes
     `test_the_unsorted_value_report_holds_the_sorted_problems`.

   They check SEM00F's binding and the unsorted report against the codec. The oracle for the
   former copies is `tests/engine/codec/test_json_pointer.py`.
5. **Documents.**
   - `docs/engineering/review/probe_support.py` probes `engine.codec`, with a dated docstring
     note; the codec result equals the baseline's.
   - `tests/engine/codec/test_ownership.py` imports the package as `codec`.
   - AGENTS.md gets a dated correction note for the pre-move codec bullet. The bullet itself is
     not rewritten.
   - In `docs/engineering/architecture.md`, the codec "Today" row and the change exercise now
     describe the landed layout and keep the `df428f29` locations.
6. **Routed, not changed here.** The contract's Out of scope forbids changing pointer behaviour.
   - D-CODEORG03A-1: non-ASCII digit indexes are accepted, and `'/arr/²'` or a >4300-digit
     index raises a bare `ValueError` that escapes `except PointerError`. This is pre-existing in
     every former copy. It goes to a coordinator-routed correctness repair (REPAIR01A dated scope
     note).
   - D-CODEORG03A-2: the pointer walkers outside the codec, in `fund04/schemas.py` (to CODEORG08)
     and `sem00f/journey.py` (to CODEORG10A).

## Consequences

- A caller cannot get two different views of one pinned document by passing a buffer the loader
  did not expect.
- The order claim in ADR-075 §2 is now a test that fails when the order changes.
- The guard flags three more evasion shapes. The scans of the real engine tree are unchanged.

## Alternatives considered

- **Copy any buffer with `bytes(data)`.** For a subclass this calls its `__bytes__`, so the copy
  could differ from the buffer the caller meant. Rejected: only an exact `bytearray` is copied,
  and subclasses are refused (ADR-033 made the same choice).
- **Refuse `bytearray` too.** It was accepted at 5ffdc0c9, so refusing it would change a
  consumer's exception behaviour. Rejected for the one-time snapshot.
- **Raise `PinnedSourceError` for the wrong type.** Its message and fields describe a digest
  mismatch. Rejected.
- **Fold arbitrary constant arithmetic in the guard.** That is close to an evaluator, for no
  shape seen in the tree. Rejected for literal and name-bound integers only.

## Revisit trigger

- A caller needs to load a pinned document from a buffer that is neither `bytes` nor `bytearray`.
- CODEORG03B finds a sound signature for a typed-comparison copy.
- REPAIR01A changes the index grammar (D-CODEORG03A-1).
