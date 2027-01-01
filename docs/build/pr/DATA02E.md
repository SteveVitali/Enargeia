PR-Identity: DATA02E

# DATA02E: what a commit accepted, one whole partition of it, and the exact bytes, for who may be told all of it

Mounts three reads over content that is already stored, with one view that is loaded on demand:

- `GET /v1/engine/commits/{id}/content`: the manifest that a commit accepted, its partitions 200 at a time, and how many are missing.
- `GET /v1/engine/content-partitions/{id}`: one whole partition, exactly as stored.
- `GET /v1/engine/artifacts/{id}/content-pages`: the bytes of a manifest, a partition or a support attachment, at most 65,536 in a page.

`engine.content_inspection` is the one reader behind them. It writes nothing, accepts nothing and judges no meaning: decoding and comparing stay with `engine.canonical_content`. Nothing is connected in the shipped runtime, so each
route is a typed 503. There is no worker, grant or migration.

**The rule that decides the design: a commit's content is told whole or not at all.** One manifest holds many assertions, each accepted under a use of its own. Its counts, first and last keys, sizes and digests speak of every one
of them. So every record is asked about: the use of the change, the use of each assertion, and whether an open repair holds it. If one may not be told, all three answers are the 404 of a commit that never was.

## What to review

- `engine/content_inspection/reads.py`: who may be told, the second judgement before release, and how a body is compared with the rows that were judged.
- `engine/content_inspection/stored.py`: the SQL, which has only been read against the DDL.
- `engine/canonical_content/union.py`: `verify_partition` and `kept_partitions`, which share the checks of `assemble`.
- `engine/workbench/content_inspection/`: names, cursors, omissions and refusals.
- ADR-308 (who may be told; a table of what each member would say) and ADR-309 (names, pages, and what E201 has no member for).

## Points worth a second look

- **One ended use takes a whole commit's content away.** E201 foresees a partial projection of an artifact's bytes, which this does not use. The operator decides (D-DATA02E-2 (1)).
- **Two answers together still show that something is withheld**: the commit receipt route names a group whose content is 404 here. That route does not ask open repairs yet either (D-RES04B-1, RES04E).
- **The path name of an artifact is ours**: base64url of its kind, ID and version. E201 does not say what `{id}` is, and it lists no cursor for the commit route although the answer has one (D-DATA02E-1).
- **A page costs the whole body again**, because each page asks everything again. Listing the assertions of one commit has no index (D-DATA02E-6).
- **Damaged content is refused, and nothing contains it** (D-DATA02E-4).
- **The mounted shell has about 216 compressed bytes left** of its 153,600. The on-demand asset is 3,934 bytes, now with a tested budget of 8,192.

## Acceptance layers

- AC1 engineered: met. AC2 fixture-verified: D202 schema examples 10, 11, 15 and 16 are served through the routes and compared member by member; that their meaning is right is schema only here.
- AC3 staging: met-engineered(D-DATA02E-5, D-DATA02E-6). AC4 staging: met-engineered(D-DATA02E-5). AC5: met.
- Contributor only. Consumed: REQ-P2-ARCH-0001, REQ-P2-RES-0001, REQ-P2-RES-0005, REQ-P2-RES-0010.

## Evidence

- `make lint`: passed whole (exit 0).
- Offline, by the shared runner: own suites with the whole-tree scans (architecture, egress boundary, disabled kernel) 522 passed; neighbouring suites 2,333 passed and 1 skipped; all workbench suites with causal lineage 2,406 passed.
- Frontend unit tests: 250 passed. Chromium: the new view and the layout budget 23 passed; with three neighbouring views, before the last change of a test, 37 passed.
- Removal mutants without a database: 67 of 67 killed. In the first run 15 survived; each has a test now and was run again.
- **PostgreSQL: not run here.** All five guarded tries were refused for memory (exit 75). The ten database cases, the landed cases over the changed helpers and 12 mutants of the SQL wait for hosted CI and a guarded run (D-DATA02E-5). The statements were only read against the DDL.
- ci: pending (coordinator records at push)

## Deferrals

Opened D-DATA02E-1 to -6. Closed D-DATA02C-3. D-DATA02A-5 is PARTIAL. Notes on 9 other rows.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
