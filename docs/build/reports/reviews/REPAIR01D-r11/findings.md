# REPAIR01D affected backend recheck

**Changes requested at 4514775beb1dfe29df7263a91812ab7c9a666fd5.** The six-file correction improves three error paths. Two remaining classifications violate the original mounted contracts. A third issue concerns the restricted record returned by FUND03. These behaviors are present at the checked head. The diff does not establish that the correction introduced them.

## 1. Major — registration misreports an unreadable identity snapshot

`engine/admin/admin01a1/reader.py:157` invokes the public FUND03 snapshot read outside the new dependency error handler. It also converts every result from `context_problem` to 401. FUND03 explicitly defines `CurrentAuthority(readable=False)` as unavailable in `authorization.py:66`, with the decision at line 187. Canonical v0.9.1 §16.4, E201 §§3–4 and REPAIR01D criterion 5 require a closed 503 Problem for unknown current authority and clean termination on loss after headers.

Through the mounted registration GET with a real fixture session, a typed unreadable snapshot yielded 401. The shell's 401 branch at `frontend/src/index.tsx:64` tells the user to sign in again. A readable snapshot with a revoked credential correctly gave 401 and the positive gave 200. An unreadable snapshot also gave 401 when a stale credential-state field said revoked. The check never reached capability enumeration on these refusals.

An injected timeout or connection refusal from that same owner read yielded 500 before headers. A connection refusal escaped iteration before the first chunk and after one valid chunk. The typed unreadable result did terminate both streams normally. These are fixture-port observations. The shipped in-memory owner constructs readable snapshots at `identity.py:1036`. No deployed store outage, protected disclosure, or failed real-world authentication was observed. The explicit typed unavailable result independently establishes the classification problem.

Reproduction and exact verdicts are in `diagnostics/independent/test_current_evidence.py`, `test_owner_signal_stream.py` in the same directory, and `diagnostics/locked/current-{evidence,stream}.log`. Preserve FUND03's identity/expiry decision order and the existing 401 for invalid identity when mapping the unavailable case. Keep implementation errors diagnostic.

## 2. Major — malformed signup references get the missing-proof response

At `engine/admin/admin01a1/accounts.py:145`, FUND02 parsing and DATA00F0 conversion establish that the submitted text is convertible JSON. At line 159, comparison with configured terms classifies every remaining mismatch as 403. The original activation schema's `SignupRequest.privacy_terms_ref` requires the closed `ArtifactRef` object. Original `account.openapi.json:68` assigns malformed or unknown request fields to 400. The adopted `admin01a-split/account-flow.md` requires closed SignupRequest validation and distinguishes malformed inputs from absent proof.

With valid configured terms, submit through the same GET-initialized, CSRF-protected POST /signup. A null, an array, missing id, integer version, extra property, malformed digest, empty id, and exactly convertible fractional version each returned 403 `proof_required`. Expected 400 `invalid_request`. The form tells a user with a malformed request to request a code or sign in. No challenge was delivered in these cases. Invalid JSON produced 400, a structurally valid alternate version produced 403, absent configuration produced 503, and the matching reference produced 202 and one delivery. The existing new test's non-exact decimal also produced 400. Reference validity must be established separately from asking whether it matches the current declaration.

See `diagnostics/independent/test_public_contracts.py::test_signup_shape` and `diagnostics/locked/probes.log`. This finding concerns the actual HTML form adapter and the existing source schema. It requires no new JSON route, serializer, validator owner or coercion policy.

## 3. Moderate — a restricted AccountAction can carry values outside its declared record

At `engine/foundation/fund03/identity.py:838` the submitted idempotency key is copied into the record. Line 851 returns it on a normal stale conflict. G3 `P01_contract.json#/design_schema/$defs/AccountAction/properties/idempotency_key` requires 1–256 characters. With an authenticated stepped-up actor, an already stale tenant generation and valid principal generation 0, a key of length 0 or 257 was returned verbatim in a conflict record. The source-constrained consumer cannot accept it. Keys of length 1 and 256 gave conforming conflict keys. All comparisons used the same no-effect path and preserved all eleven captured account stores.

There is also an inherited contract conflict at `identity.py:845`. The original caller in `tests/engine/foundation/fund03/test_identity.py:228` explicitly expects a refused record for the unknown action `grant_admin`. The returned record copies that action, which G3 omits from its closed action enum even for refused records. The supported `change_mfa` neighbor returned a conforming refusal. Both calls had no effect. Preserve the original refusal assertion and route the record-versus-error representation decision to the coordinator. No grant or new operation is implied.

See `diagnostics/independent/test_record_domain.py` and `diagnostics/locked/record-domain.log`. The narrow expected-generation type correction itself passed. The observed key and enum violations predate that check. No public endpoint or unauthorized mutation is asserted.
