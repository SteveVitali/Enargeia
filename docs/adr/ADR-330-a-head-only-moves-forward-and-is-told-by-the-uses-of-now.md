# ADR-330: A head only moves forward, and a release is told by the uses of now

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA03B
- **Requirement ids:** REQ-P2-ARCH-0001, REQ-P2-EPI-0003, REQ-P2-ELE-0008
- **Spec:** canonical v0.9.1 §8, §11.1, §11.3, §11.4; 08 §5 and its failure table, §9; D201 rules 1, 15, 16, 33 and `release-record/1`; D201-fixtures `current_use_bindings/serve`; ADR-164 §2, ADR-165 §6, ADR-321, ADR-090 §7. Corrects ADR-323 to ADR-328 by section

## Context

An independent review (four major findings, twelve minor), an adversarial audit (seventeen) and the first hosted CI run of this code. ADR-323 to ADR-328 are kept as written. Where this record differs, it holds.

## Decision

### 1. A head only moves forward (corrects ADR-325 §1)

Both reports found this path: generations at commit 1 and commit 2 of a scope exist, the one at 2 is published, and the one at 1 is validated again. Its new candidate names the current head, so the compare-and-set passed and the head went back.

08 §5: "Never overwrite newer release". 08 §9: "never restore old heads". Canonical §11.1: "Lost publish CAS requires full rebase, never overwrite newer truth".

A generation may follow a head only if it has every scope of the head's release, each at the same commit or a later one. Otherwise it is `generation_superseded` (stale). This is asked at the validation, and again in TX-P under the head lock. It is not asked at the admission: what an admission answers would tell of a head that is withheld (§5).

**The same commits are allowed.** That is the ordinary course after a policy change or a new registration. An older revision at the same commits cannot bring older content back. Rows are written in place, both are of the one projection version that the code has (`projection_version_changed`), and the rows are compared with the generation's own digests at the validation and in TX-P. So either its rows are there, and then they are the content that is served, or it is `components_differ`. The references of a candidate are read at its validation and not taken from the older one.

**A deliberate rollback is not built.** It would need a decision of the operator, with an answer to canonical §8: "rollback/restore never revives withdrawn authority, erased bytes or superseded semantic currency".

### 2. Epochs, and who is told (corrects ADR-325 §1 item 4, ADR-326 §3)

**Publishing.** Every use had to be at the epoch of every scope, so two scopes at two epochs could never publish. Now the landed rule for reads of other scopes holds (ADR-164 §2, ADR-165 §6). Each scope needs at least one use at its own stored epoch, and each of those is judged for that scope. A use at an epoch that no scope has is out of date. Uses are judged before an epoch is revealed. The order is copied in `gates.require_served`: the landed function is private to TX-A and takes its change apart.

**Telling.** The uses in a manifest are those of its publication and never change. Judged by them, one epoch move would hide every older release for good. D201 rule 15: "All pages/results/replay/download gates check current actual policy/control independently of stored build/creation vector". The fixture `current_use_bindings/serve` has the epoch "at gate". So a reader is judged by the serve uses that their owner states now. The manifest says only what they have to be of. A release is told while all of this holds:

- each of its scopes has a use at the scope's present epoch that is of a part of the release, and every such use stands there;
- together these uses are of every resource and field policy that the release was published under;
- no scope has a barrier, and no open repair holds anything by its cuts.

That D201 means the uses by this is our reading (D-DATA03B-4).

### 3. The accepted manifest is registered as it is (corrects ADR-325 §1 item 8)

D201, `release-record/1`: "Complete accepted EngineReleaseManifest including manifest_digest,fingerprint and actual successful publish_attempt; no field excluded. Registry digest is outside body."

TX-P stored the manifest inside an envelope under another profile. It now stores the exact body with the digest of `release-record/1`. `canonical_commits.store_exact_record` is the one path for a kind with such a profile (`EXACT_PROFILES`), and `store_artifact` refuses these kinds. A candidate stays inside its `GenerationValidation`; nothing is registered under the accepted kind before it is accepted. A release is named by the digest of its record, and a candidate by its `manifest_digest`.

### 4. The effect has its receipt (adds to ADR-325 §1)

Canonical §11.4: "operation_effect_outcome appends actual receipts". TX-P writes one row, `accepted`, with the reference of the record.

### 5. For a command too, a withheld release is as if it never was (corrects ADR-326 §3, ADR-328 §§4-6)

| command | now |
|---|---|
| `arch_c04_5` | a last candidate that may not be told is `generation_not_validated` |
| `arch_c04_6` | a head that may not be told compares as no head, so what the reads say can be sent |
| `arch_c05_4` | a withheld release, or one named by another digest, is 404 like one that never was |
| `arch_c10_4` | the whole reference is compared; a withheld release is refused `release_changed`, like a name that is no head |

`stale_head` and `generation_superseded` are told as `refused` unless the reader may be told of the head. The exact code is in the result of the job's attempt (`arch_c11_2`). While nobody can say, a name that is there and one that is not are both 503: everybody is asked about the whole tenant, whatever was asked for.

A publication under another root than its validation's is refused at the admission (`budget_root_differs`). A digest of nothing (all zeros) is refused in every reference, those of the review included.

### 6. What can still be computed about a withheld release (completes ADR-326 §3)

The manifest is immutable and has digests, so none of its members is blanked. These channels stay, and the operator is asked about them (D-DATA03B-4):

| channel | what it shows |
|---|---|
| `expected_prior_release` in a manifest that is told (list, inspection, and the same manifest as a candidate of its generation) | the ID of a withheld release, and that it was served before |
| the revision of the head | how many releases were served; with the list, how many are withheld |
| the history of a generation | that a validation completed while its candidate is 404; `publish completed` without naming a release |
| `arch_c04_6` after a withheld head | the build is asked and recorded; its validation can succeed, and then the candidate names the head |
| the same key again | the kept receipt, whatever may be told since. This is the shared protocol (ADR-104); a lookup of the receipt is judged again |
| `partial` in a list | that the tenant has more than 1,000 releases or candidates, withheld ones included. Below that, what is withheld never decides the word |
| a rebuild refused `refused` | that something stops it; among the reasons is a head whose rows it would take |

### 7. What a generation says of its build and of its last validation (corrects ADR-324 §3, adds to ADR-328 §1)

`policy_epoch_at_build` was the epoch at the validation. The build now keeps the epoch of each scope in its account, which is never told and changes no digest of a manifest. The validation takes it from there. A generation that was built before this is `build_epoch_unstated`, and another build is needed.

A generation whose last validation failed keeps its last candidate, since a release may rest on it. It says that the last validation failed, and its publication is not offered. TX-P would refuse it: it compares the rows again. An operation whose job ended without an outcome is told as ended (ADR-321 §7).

### 8. The corpus: both open reads are typed (corrects ADR-327 item 2, changes ADR-090 §7)

ADR-090 §7 left two reads that could raise `CorpusSourceError` from `prepare_generation_inputs`: an unreadable binding, and an unreadable C202 document in the resolver. It gave the decision to DATA03B. Both are `GenerationInputsError` now (`binding-altered`, `wrapper`), and so is the reading of the other pinned documents. Two landed tests expected the old error and expect this one.

### 9. Order, bounds and words

- **Locks** (ADR-323 §2). A validation reads first, then takes the control rows in their order, and only then writes. The clock is read after the wait for each row.
- **Lists** (corrects the consequences of ADR-326). The newest 1,000 are asked about by what the question needs of them, and only the manifests of one page are read whole. Comparisons are told newest first, at most 200, and the page says when there are more. A repeat finds its own record by its key. The seal of a comparison is checked.
- **The last validation and its root** are asked at the admission and by the attempt (`_require_named`), no longer inside TX-P.
- **The explicit zero** (ADR-324 §4). What is missing is narrower than it says. The high-water mark of a known scope can show an empty prefix. Missing are the coverage proof of D201 rule 1, and whose a scope is before its first commit.
- **The one schema validator** refuses a container that stands in two places of a document, and cannot follow a relative reference from a URN. So an attempt writes its uses twice as two copies. Without that no candidate could be recorded, which the first CI run found.

## Consequences

- **A repair that is opened while TX-P runs can lose the race.** TX-P asks about repairs under its locks. A request for a repair holds only the scope in which it acts, which need not be one of the release. So it can commit between that question and the COMMIT of TX-P. The head is then withheld from the first reading on, and no reader is told of it. To close it, a request would have to take the publication scope, or TX-P every control row of the tenant to write, which would stop every acceptance meanwhile (note on D-RES04A-3).
- A first build, or one after a new commit, cannot be asked through `arch_c04_6` from what the reads tell (D-DATA03B-8). `arch_c10_4` builds.
- Validation evidence of this record is hosted CI only.

## Alternatives considered

- **Ask the order of heads at the admission too.** It would tell of a withheld head.
- **Judge a reader by the stored uses.** One epoch move would hide every release until each is published again, and the older ones for good.
- **Leave out a release whose manifest names a withheld one.** One restriction would then hide every later release.
- **Call the epoch at the validation the epoch at the build, with a remark.** The manifest is immutable, and the build can keep the true one.

## Revisit trigger

The operator's answer to D-DATA03B-4, a wish for a rollback, or an owner of repairs who takes a lock that a publication can wait for.
