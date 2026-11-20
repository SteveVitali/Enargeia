# Independent technical findings for REPAIR01D

**Disposition — changes required on draft PR 37.** The complete reviewed range is aaeb149160661e0e815d1eaff1ccaa9a53fd5e8e through 405cfd63f584b6ff3e2205afa651eecdf77d898d. The final tree is cbfd6d100808a8d4efde6227af3488100e37cfd5. All reproductions below used the intact final code, the reviewer's locked detached environment and synthetic data.

## 1. Major — registration dependency timeout escapes the release contract

At engine/admin/admin01a1/reader.py line 158, the provider call can raise a dependency timeout. The mounted view translates only ReadFailure, and RegistrationRead._chunks at line 220 likewise stops normally only on ReadFailure. Criterion 5 row 2, canonical §16.4 and E201 §§3–4 require a typed 503 for unavailable current authority before headers and a clean end of iteration after headers.

In test_independent_routes.py, the same authenticated session read a permitted registration with HTTP 200. A provider returning None produced the expected 503 current_authority_unknown. When its lookup timed out, the mounted GET returned text/html 500. A second probe obtained a genuine streaming registration and its first authorized chunk, then timed out the lookup. The next iteration raised TimeoutError. This exposes a different error protocol to the client and loses its terminal authority-failure handling. The test observed no additional payload after the timeout. The ordinary unavailable-provider control and the prior valid chunk distinguish a dependency failure from a bad session or an invalid request. This finding concerns the injected provider boundary. No outage of a deployed service was observed.

The reader should normalize expected dependency-availability failures to its existing typed failure at the owner boundary. Cover the mounted before-header failure, the first and later chunk, and an intact provider. Preserve diagnostic separation for programming errors. Evidence is in diagnostics/reviewer/ordinary-routes.log and test_independent_routes.py.

## 2. Moderate — malformed signup terms can escape the closed account error adapter

At engine/admin/admin01a1/accounts.py line 146, the adapter passes the submitted reference through FUND02.parse and DATA00F0.json_instance. Its exception list misses DATA00F0.InstanceError, which derives from TypeError. The ordinary same-origin synthetic signup form returned 202 for the configured reference. A schema-invalid reference containing a decimal version produced text/html 500 and no actionable form error. The traceback ends at the documented non-exact-number refusal of json_instance. Account-flow.md requires a closed SignupRequest with safe malformed-field errors. The original account OpenAPI assigns HTTP 400 to a malformed request field.

This is an inherited ADMIN01A1 deliverable 2 issue on the supported signup caller. Limit the repair to its form error mapping. Preserve both underlying parser owners and the distinction between malformed input, a valid but mismatching reference and unavailable server configuration. Evidence is in diagnostics/reviewer/ordinary-routes.log, test_form_shape.

## 3. Moderate — the restricted conflict path emits a schema-invalid generation

At engine/foundation/fund03/identity.py lines 831 and 844, apply_account_action copies expected generation values into AccountAction before validating their types. Python permits bool as an int argument. In test_record_shape.py the current owner supplied a deliberately stale tenant generation, so both calls followed the conflict path. The integer neighbor returned a correctly typed conflict. The other response contained a boolean expected_principal_generation. The action store stayed empty and the principal stayed unchanged. The G3 P01 AccountAction definition requires both expected generation members to be nonnegative integers. Criterion 3 preserves this caller's conflict and safe-record behavior. The confirmed consequence is the invalid record returned to the restricted caller. No account mutation or unauthorized transition was demonstrated.

Validate the two expected generation values ahead of record construction and retain ordinary stale-integer conflict semantics. This input-boundary weakness also exists in the predecessor's comparison and record construction. Evidence is in diagnostics/reviewer/conflict-record.log and test_record_shape.py.

## Independence and proof

These three findings were observed before receipt of the author's ledger, PR body, ADR rationale, earlier reviewer reports or probe bodies. An unrestricted whitespace-only git diff --check inadvertently printed documentary filenames, blank-line diagnostics and a few generic Playwright failure-title lines after these probes. They revealed earlier review topics and the existence of failed browser controls. The substantive causes, inputs and outcomes of the three findings came from the independent source walk and the recorded probes. No claim of a blind whole-A1 audit is made. The supplied repair contract itself identifies the six assigned defects.

The positive account and registration flow, PostgreSQL and browser suites, source comparisons, retained child tests and ordinary frontend removal controls are itemized in coverage.md. B51 preserves the outstanding authentication fail-before and removed-guard proof. A passing intact suite does not close an absent receipt. Root retains F036, F037, the whole-repair primitive audit, separate blind whole-A1 audit, final integration and the operator merge boundary.
