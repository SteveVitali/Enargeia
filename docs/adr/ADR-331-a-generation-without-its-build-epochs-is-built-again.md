# ADR-331: A generation without its build epochs is built again, and what the job tells (corrects ADR-330)

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA03B
- **Requirement ids:** REQ-P2-ARCH-0001, REQ-P2-ELE-0008
- **Spec:** canonical v0.9.1 §8; ADR-164 §2, ADR-165 §6, ADR-321 §§2-3, ADR-330; E201 `arch_c11_2`

## Context

A focused re-review of repair round 1. It closed every major finding, and left five small ones in the code and its statements. ADR-330 is kept as written. Where this record differs, it holds.

## Decision

### 1. A build does not find a generation that states no epochs (corrects ADR-330 §7)

ADR-330 §7 says that a generation from before its rule, `build_epoch_unstated`, needs another build. But a build of the same work with the same registry found that generation again and returned it, so nothing changed until a new commit or a registration.

A build now finds a generation again only if its account pins the same registry **and** states the epoch of each scope (`accounts.rests_on`). Otherwise the same work gives another revision at the same commits, with the epochs of its own build. The one without them stays as it is.

### 2. What the job tells, and every command that answers `refused` (completes ADR-330 §6)

These two belong to the table of channels, and to what the operator is asked (D-DATA03B-4):

| channel | what it shows, and to whom |
|---|---|
| `arch_c11_2`, the job of an operation | once the job has succeeded, its result is named `<operation>:<code>` with the exact code. So `stale_head`, `generation_superseded` or `release_rests_on_rows` tells that a release is served which the reader may not be told of. It is told to whoever in the same tenant has the permission `engine.operations.read` and a grant for the purpose `operations execution`. The reads of releases and indexes need the same permission and another purpose |
| `refused` | that something stopped the operation, and not what. A validation (`arch_c04_4`) and a publication (`arch_c04_5`) say it in the state and the history of the generation. A build (`arch_c04_6`), a rebuild (`arch_c10_4`) and a validation of an index (`arch_c10_5`) say it in the state and the history of the index. Among the reasons is a withheld head: one that the generation is behind, one that changed since, or one whose rows a build would take |

### 3. Why every scope is judged before an epoch is refused (explains ADR-330 §2)

ADR-330 §2 says that the order of the landed rule is copied. The set of refusals is the same, and the order differs in one case. The landed rule stops at the first scope without a use at its epoch, and this one judges all scopes first. So a denial in a later scope is told as `use_denied`, and never hidden behind `policy_epoch_changed`, which would tell that an epoch moved to somebody whom a use is denied.

### 4. Two statements in the code

- Two revisions at the same commits need not have the same rows (`heads.py`): a registration in between can change one. What stops the older one is the comparison of the rows, as ADR-330 §1 says.
- `publish` states what its caller must have made sure of in the same transaction: the tenant's lock, the last validation, and the root that pays.

## Consequences

- No generation without epochs exists outside tests, so nothing has to be built again now.
- The reads by tenant scan every tenant's stored records of their kind (D-DATA03B-9).

## Alternatives considered

- **Write the epochs of now into the old account.** They are not those of its build, and an account is sealed.
- **Correct only the sentence.** A generation would then stay unusable until something else changes.

## Revisit trigger

The operator's answer to D-DATA03B-4.
