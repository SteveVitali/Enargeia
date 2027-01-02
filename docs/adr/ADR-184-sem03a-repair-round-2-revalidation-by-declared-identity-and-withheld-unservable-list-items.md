# ADR-184: SEM03A repair round 2 — revalidation by declared identity, withheld unservable list items

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** SEM03A (133) repair round 2, branch `sem03a-fix2` from the PR #78 head 2c71b95d
- **Requirement ids:** REQ-P2-ADMIN-0012 (unchanged layer: MET-ENGINEERED / fixture-verified at the library and
  direct-HTTP layers)
- **Inputs:** the focused re-review of PR #78 at 2c71b95d (CHANGES REQUIRED: MAJOR-A, MINOR-B, MINOR-C) and its
  probes (`test_r1_revalidation.py`, `test_r9_decimals_pages.py`), the round-2 repair brief, ADR-182, ADR-183 and
  the SEM03A DEFERRALS rows (D-SEM03A-4, -5, -6)

## Context

ADR-183 §1 kept a required revalidation with the record through a record-wide `answered` set: once one version
answered every outstanding requiring receipt, those receipts were never judged again. A program could therefore
answer a receipt (v2 declares what was observed) and then revert (v3 byte-identical to the blocked v1) and be
released with no evidence matching v1's identity (MAJOR-A). Blocking was also written only for the receipt's own
version and for versions recorded after it, so a sibling recorded before the receipt with the same declared
identity stayed adoptable (MINOR-B). On the read side, one record whose exact decimal had no equal JSON float made
every list page holding it 503, and paging could not pass it (MINOR-C).

## Decision

1. **Revalidation follows each version's declared identity (MAJOR-A).** There is no record-wide `answered` set. A
   receipt *matches* a declared identity when it was observed from the same provider and `observe` judges it
   `same_observable_identity` against that identity. A version awaits revalidation while some requiring receipt
   (one recorded `required` against its own version) contradicts its declared identity and no receipt observed
   later matches it. Receipts are taken in observation order (`observed_at`, recording order among equal
   instants). A challenger that declares what was observed is released; a revert to a contradicted identity stays
   blocked until a later receipt (for example, a call of the original version under an existing policy) observes
   that identity again. The blocking receipt named in `revalidation[<version>]` is the earliest outstanding one,
   as before, and a revision's event lists every outstanding receipt that blocks it.
2. **Every version is judged, whatever the order (MINOR-B).** After each receipt the registry judges every version
   of the record, those recorded before the receipt included; a late receipt (observed before one already
   recorded) re-judges every version in observation order, so it never supersedes a newer contradiction. A policy
   that already cites a now-blocked sibling reports `model_program_revalidation_required:<id>` at read.
3. **List pages withhold an unservable record (MINOR-C).** A list page (task policies, model programs, prompts,
   models) withholds a record that holds an exact decimal no JSON float equals and names it
   `exact_number_unservable:<record id>` (the page is `partial`). The record ID is the caller's own tenant's.
   Withheld records do not count toward `limit`, and the cursor moves past them, so a page that only withholds
   still pages on. The record's item and model reads stay 503 `exact_number_unservable` (ADR-183 §9).

## Changed existing assertion (flagged to the coordinator)

`tests/engine/task_configuration/test_revalidation_carried_to_challengers.py::test_a_challenger_answering_the_receipt_is_released`
asserted that once answered, a receipt is no longer carried, so a later revision to `m-3` was released. That is
the defect MAJOR-A names: `m-3` contradicts the only evidence on record. The assertion now says v3 is blocked and
v2 stays released. Its intent (a version is judged on its own declared identity) is kept. No expected value,
fixture or digest changed.

## Consequences

- **Stricter, order-free blocking.** Any version, old or new, whose identity a receipt contradicts is blocked, and
  policies citing it show the omission. Before this round such a sibling stayed available.
- **Evidence releases.** A later receipt matching an identity releases every version declaring it, the version a
  receipt first blocked included. ADR-183 kept a blocked version blocked for good. This is the "own matching
  evidence" the brief names, and it amends the D-SEM03A-4 and -6 readings (dated notes).
- **Other-provider versions.** A requiring receipt still never matches a version of another provider. Such a
  version is released only by a later receipt observed from its own provider (named in D-SEM03A-4).
- **Cost.** Each receipt re-judges every version (incrementally when it arrives in observation order, in full when
  late). The store is in process (D-SEM03A-1).

## Alternatives considered

- **Never supersede a requiring receipt.** Rejected: a contradicted identity would stay blocked forever even after
  the provider serves it again, and the brief asks for a release by its own matching evidence.
- **Supersede in recording order.** Rejected: a stale observation delivered late would clear a newer
  contradiction.
- **Refuse non-binary decimals in the library until F-056 lands.** Rejected: the library deliberately stores exact
  decimals (ADR-183 §9). Withholding keeps lists working without serving a different number.

## Revisit trigger

SEM03B's executor and evaluator evidence (D-SEM03A-6), or the durable store (D-SEM03A-1).
