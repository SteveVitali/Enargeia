# Independent affected recheck of REPAIR01D

UTC 2026-11-20T04:34:44Z · head c66b90dec9e6d9f553bc34ca52e178f32c2f0ae8 · base 7f826f47ce23c4b9a084702bfe2928aadf963846 · draft PR 37

**Return for a same-ticket repair. Two major timing defects remain in the exported polling interface.** Both reproduced on the intact head and the predecessor. The affected frontend rule is ADMIN01A1 deliverable 4 and original 115 polling acceptance, retained by REPAIR01D criterion 6. E201 §2 requires bounded polling, honoring a larger Retry-After and a fresh authorized read on visibility. These cases use a continuing poll, an unchanged session and ordinary typed responses. Shell currently projects a single registration synchronously. The compound and asynchronous forms are public and exercised by the repository's own callers.

## Major 1. A shorter refusal drops the wait on another resource in the same poll

At `frontend/src/client.ts:912` the client records the successful GET's wait on its delivery. At line 1150 the poll supplies only the error's interval to scheduling. At line 1072 it selects only the error-reporting delivery, even though the next invocation repeats both reads. Line 1027 returns the five-second deadline. The compound caller at `frontend/tests/client.test.ts:2838` uses the same capabilities-then-registration order. The added coverage at line 2965 explicitly gives just one of the two reads a wait.

At clock 100 ms a capability GET returned HTTP 200 with Retry-After 37. Registration then returned a valid typed HTTP 429 with Retry-After 5. The observer correctly received 429, capacity and 5,000 ms. At 5,100 ms the intact poll issued both GETs again. The capability GET was 32 seconds early. There was no manual refresh, visibility event, new epoch, new session or change of query. The projection explicitly accounts for both waits on its success path. It never runs to completion when registration rejects.

The independent test at `independent.test.mjs:21` observes calls to the transport. At line 41 it expected the capability call times to equal [100] and got [100, 5100]. Its three-second capability neighbor passed at the five-second registration deadline. Both comparisons were repeated on the predecessor. Preserve the five-second diagnostic for the reporting consumer while scheduling future requests against each still-applicable server wait.

## Major 2. A visible refresh can repeat a GET before its asynchronous projection delivers

At `frontend/src/client.ts:1036` visibility consults deadlines recorded by presentation. The source GET has already returned, validated and recorded its wait at line 912. The asynchronous project at line 1188 can still be pending. The first scheduling snapshot at line 1069 is reached through line 1219 only after that project resolves. The interface at line 943 explicitly permits an asynchronous project, and the repository exercises deferred projections and callbacks.

The single registration GET returned HTTP 200 with Retry-After 31 at clock 100 ms. The projector read the actual 31,000 ms from the client's observation and waited on an application promise. While it waited, a visibility event immediately caused a second physical GET at the same 100 ms. The resource, token and epoch were unchanged. The producer created a fresh ordinary observation and never mutated it. This is an already received and validated server delay, with no need for the library to clone arbitrary application data or retain settled pages.

The assertion at `independent.test.mjs:63` expected [100] and observed [100, 100]. Its delivered-projection neighbor waited until 31,100 ms and passed. Both comparisons had the same outcomes on the predecessor. A deferred visibility refresh must retain its freshness intent until the resource becomes eligible, including while the application projector is pending.

## Other results and limits

The scheduling change fixes a distinct case. After a manual registration refresh in the same epoch, a poll that had already presented a 23-second capability wait preserved that wait. A single removal of the surviving-deadline decision and the predecessor both issued a second capability GET immediately. The same independent assertion passed intact. See `control-intact.log`, `control-removal.log`, `control-base.log` and `prepare-controls.py`.

Ordinary diagnostic sharing, explicit disposal and mounted/direct registration parity passed the exercised cases. The browser observations, scope boundaries and incomplete supplementary attempt are in coverage.md. No authentication pre-fix or guard-removal proof was obtained. F037 and the parent quality hold remain open.
