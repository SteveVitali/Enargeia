# ADR-321: A recorded generation keeps its cut and its registry, and no told digest gives a number away

- **Status:** Accepted
- **Date:** 2027-01-01
- **Ticket:** DATA03A (repair round 1)
- **Requirement ids:** none of its own; contributor
- **Spec:** canonical v0.9.1 §8, §10.2, §11.1, §11.4; 08 §4, §5, §7, §7.2; D201 `x-semantic-rules` 1, `Node`, storage SQL; D203 §3; E201 `arch_c11_2`, `IndexInspection`; corrects ADR-316 to ADR-320

It answers the independent review (3 major, 12 minor) and the audit (5 medium, 11 low) of 0ac97f40. The corrected records stay as they are. Each section names what it corrects.

## Decision

### 1. A recorded vector is read by its own cut (corrects ADR-317 §2, ADR-318 §2)

"Every scope in which the tenant has accepted groups now" was asked of every vector, also of one that a generation or a plan had recorded. So the first commit in a new scope made each earlier generation uncheckable.

- **Whoever chooses a vector** has to name every scope. `latest_vector` is one statement and finds the scopes and their last commits in one snapshot, so the admission of a rebuild needs no second question. Whoever chooses in another way, which is DATA03B (162) as a direct caller of `build`, asks `require_every_scope(conn, tenant, vector)` in the snapshot of the choice. `build` cannot ask it: it does not know whether its vector is new.
- **Everyone who reads a recorded vector** (a running rebuild, a validation, `compare`, `restore`, `coverage_at`) asks for coherence alone.
- **A scope that a vector does not name** is before its first commit for that vector. The storage SQL writes that as "knowledge_sequence=0 is explicit before-first-commit", and D201 rule 1 allows it "only with coverage proof". Canonical §11.4: "Never silently advance, truncate or fill missing scopes." So nothing of it is read, and nothing says that it is empty or complete: `Coverage.vector` names the scopes that are spoken of. The release owner writes the zero, with its proof.

### 2. What the registry had is an input, and it is pinned (corrects ADR-318 §2 and §3)

The projection asks the registry for a predicate revision, a concept, a unit, or the source record of a link. So "the same body gives the same row" holds only for the same answers.

- Each generation has an **account** beside its manifest (`GenerationAccount`, `accounts.py`). It lists every entry that the projections ask for, with the digest of its definition or the fact that it was absent.
- **After a registration** a rebuild projects the body better. The same work then has another **revision**, `generation-<hex>-2`, beside the first one. The number is told: it says openly that there is another one. Nothing is rebuilt by itself, and an index stays `valid`: it agrees with what it was built from.
- **A damaged row** is written again as the named generation had it by `restore`, which passes the absent entries to the projection and refuses anything else, `generation_differs`.
- Rows serve one generation at a time. After revision 2 was built, `compare` says of revision 1 that `key_index` or `pg_serving` differs, and `restore` changes them back. That is D-DATA03A-2 once more, for DATA03B.
- The account is checked where it is used (`build`, `restore`), not at every read.

08 §4 also wants "ontology/mapping/resolution" pinned. The predicate revisions are in the account. This ticket reads no mapping and no resolution; those pins belong to D201 `ReleaseScope`, which DATA03B writes (D-DATA03A-6).

### 3. No told digest covers a number that is not told (corrects ADR-318 §3, ADR-320 §2)

The receipts, and through them the manifest, held the row counts. A digest over a few small numbers and known words gives them to whoever tries. Now:

- the counts and the coverage are in the account alone; the manifest and the receipts hold none;
- no answer tells the account's digest, and an operation's plan and outcome, which do hold numbers, are named without version or digest (E201 `Ref` allows that);
- the component digests stay as they were. They cover whole accepted bodies, which nobody can guess, but they change when something changes: D-DATA03A-3 (2) now says what an observer learns from that.

`test_index_disclosure.py` builds through the real code and tries the small numbers against every digest of all six answers.

### 4. Who uses the kernel (corrects ADR-319)

Two modules use `engine.execution`: `engine/canonical_projections/operations.py`, which registers and runs jobs, and `engine/workbench/indexes/owner.py`, which takes five of its value names and no function. ADR-319 mentions only the first. The disabled-kernel test now lists both with exactly their names.

### 5. What a row says of its body (corrects ADR-316 §1 and §2)

- **A cell that states nothing** under a `source_link` predicate has no target to represent. It is accepted and is `native_only` with its state, as before this ticket. A body that was accepted under `/1` never stops a rebuild. A present value that is no link is still refused when it is proposed.
- **A link that states another target type** than the registered one is not held: `native_only`, with the reason. Conformance does not refuse it, for it passes inherited native values as they are. The exception is `SourceRecordHandle`, which D203 §3 calls "the transport envelope, not a type erasure": it names no type, so it contradicts none. That link is held at the registered type, and its receipt says that the stated type is not held.
- **`relation_scope` has no column.** Every receipt of a held link names it as not held. `traverse` stays an operator: D201's `traverse` node has `input`, `predicate`, `direction`, `min_hops`, `max_hops`, `relation_states` and `output`, and `relation_states` is one of supported, candidate, contradicted and unresolved. So no query can ask for the scope and be answered wrongly. A reader who wants it reads the exact body.
- **`lineage_ref`** is bound by no key, trigger or receipt. It is compared with the body's own change, and a row that names another one is `not_projected`.

The receipt's form changed inside `assertion-index/2`. Only tests have rows of that version.

### 6. What a failure tells (corrects ADR-320 §1)

The state and the history tell a code only if it says nothing of the accepted assertions (`OPEN_CODES`). Every other one is `refused`. The exact code is in the result of the job's attempt. `arch_c11_2` tells that, under the purpose `operations execution`. It needs the same permission as the index reads, `engine.operations.read`, but another grant, since a grant is for one purpose.

### 7. Operations (corrects ADR-319 §1 and §3, ADR-320 §1 and §3)

- **One order of locks**: the tenant's first, then the kernel's. Admission takes the first without waiting. While a job runs or another command is being admitted, the answer is 409 `index_operation_open`. The same command again still gets its receipt. The handler and `recorded` wait five seconds at most.
- **An open operation** is looked for among all of the tenant's, since the newest by the clock need not be the open one.
- **An attempt that wrote nothing** never leaves an unknown effect, whatever its reads raise. `recorded` says "unknown" when it cannot read, and never raises.
- **A job that ended without an outcome** ends in the history too, at the time of the kernel's last record of it: its last attempt, or that it was stopped.
- **The lease** is renewed before and during the long readings, after each 250 rows.
- **200 of 200 operations** are a whole history. Beyond that the first one shown moves on once in 100 operations. An open cursor can still break then, because a page promises a fixed list and the history has a bound.
- **More than 256 scopes** is `vector_too_wide`, in its own words.
- **Names**: a generation is `generation-<hex>` and an operation `index-operation-<hex>`. With a colon, as before, no route took them, so the components of a real generation and the job of a real operation were 404. Neither report had found this.

### 8. Which generation an index is judged by (corrects ADR-318 §4, ADR-317 §3)

By the last live revision at the tenant's latest vector, which is found by its key. Only if there is none, by the newest. So a generation that DATA03B builds at an older vector makes nothing stale.

What the reads cost, said truly: `_SCOPES` applies the visibility rule to the accepted groups of **every** tenant. The fallback looks at the manifest of **every** tenant, and is taken until the first rebuild and after each new commit. Neither has an index. "3, whatever the tenant holds" counts statements. There are 5 now, one more where a job ended without an outcome, and one more for each later revision that was given up.

The storage SQL knows four states of a generation: `building`, `validated`, `failed` and `abandoned`. There is no `published`; a release head says that. A `failed` or `abandoned` one is never found as current, and its number is not given again.

Whenever a generation is read, its receipts are compared by their own digests too, not by their names. A manifest, receipt or account above 1 MiB, the table's limit, is refused before it is written.

### 9. What coverage counts (corrects ADR-317 §1)

08 §7.2: eligible is `known_from <= cut[scope]` "AND no `assertion_closure` for that exact ID/version with `known_to <= cut[scope]`". A closed assertion is no longer counted. A question about the past is asked at an earlier cut, where the closure does not exist yet. The digests still cover closed rows, with the closure by the cut, so what a generation pins does not change.

`complete_for` speaks of a predicate and an operator, and of **neither unit nor currency**. 08 §7.2 wants "same currency/unit" for a sum, so the query compiler, DATA04A (174), must partition before it adds.

### 10. Database cases pay from a root of their own

A budget root has 900 seconds. A case over a state that the whole session shares would find it spent, as D-RES04B-8 records. Each case that registers a job registers its own root first (`fresh_root`).

## Who builds what is missing (corrects ADR-317 §1, ADR-318 §4)

The query compiler is DATA04A (174), not RES02A. Text belongs to DATA03B (162), whose packet has `search_projection`, and which also says who registers a text configuration. Spatial goes provisionally to DATA04B (175), with the transform that makes an index geometry. Vector has nobody: 08 calls it "Optional semantic-assistance projection, never canonical query completeness or identity authority" (F10), and "Optional vector retrieval has its own non-exhaustive assistance response" (§7.2). It stays disabled, and REC.2 confirms that.

## Consequences

- One more record for each generation. A build asks the registry up to four statements more, one for each kind of entry.
- Whoever lacks the grant for the jobs reads `refused` and has to ask the operator of the jobs why.

## Alternatives considered

- **Ask the registry as it is now, and refuse what differs.** That was the first round: one registration and one damaged row, and the vector could never be built again.
- **A keyed digest over the counts.** The stored record could then be checked only by the process that has the key.
- **Name a revision by a digest over the registry.** It would hide nothing: absent or present is one bit for each known name.
- **Wait for the tenant's lock in a command.** A rebuild may hold it for minutes.

## Revisit trigger

DATA03B's rule for rows under a served generation; a contract that gives `source_link_index` a relation scope.
