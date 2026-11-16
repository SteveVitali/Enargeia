# Architecture affected-only recheck

**PASS — bounded design recheck. ARCH-01–04 closed; no remaining actionable finding in this affected scope.**

Final canonical SHA256: `793fdb4a5b642a43ef4eecd884f3a395fa01db021d8b07ed825be1b5bb992fe0`.

Final main hash observed after coordinator-added Appendix E accepted dispositions and §23 corrected companion locators; final packet hash observed. Assigned companions remained at the reviewed exact pins. No algorithm re-review beyond affected original findings.

Read-only semantic/relational design inspection, JSON parsing, exact-file SHA checks, bounded codec byte/hash checks and exact operation-binding/body comparison. No PostgreSQL parser/install/SQL execution, standards schema engine, browser, provider, network, source or runtime proof.

## ARCH-01 — closed

**Locations:** activation.sql:172–180,297–298,614–619; activation-protocol.md / Incarnation history and recovery; main §19.1.3

Immutable current_check now references stable deployment only; recorded incarnation remains immutable and must equal current recovery_incarnation at use. The new evidence no longer prevents I1→I2 rotation. Current mirror, original-primary frontier, pinned recovery lock, fresh direct witness and unknown-refund requirements remain conjunctive; no historical check is rewritten or promoted to current proof.

Actual composed PostgreSQL rotation/restore and stale-check refusal tests remain required.

## ARCH-02 — closed

**Locations:** activation.sql:190–267,474–675; activation.schema.json / ValidationEvidence, VersionLifecycleTransition, ActivationTransition, ReplacementPlan, ReplacementBinding; activation-protocol.md / Separate immutable version evidence; Ordered activation; Outstanding offers; main §§19.1.1–4,19.3,20.1

Per-version lifecycle now independently validates/adopts/retire-terminally while one separate serving pointer remains on v1. Exact own lifecycle revision/adoption, source ref/digest, serving revision/state and target are compared before replacement. Head→version locking serializes retirement versus selection, and purchase creators share sorted head locks. Full retained subscription/tenant/Assent/Offer/PolicyBinding census across target-family versions covers pending/cancelled/expired/uncertain records. Atomic compatible/withdrawn service gates preserve original terms and refund/notice liabilities, and only actual current compatibility or upstream owed-work proof can support their disposition. SQL set equality and controller semantic checks have explicit separate duties.

Actual concurrency, set-census, G5 T3 atomicity, incompatible-service denial and old-assent/refund tests remain required.

## ARCH-03 — closed

**Locations:** browser-security.md / Request classes, HTML bootstrap, Wire-binding amendment; account.openapi.json; discovery.openapi.json; service.openapi.json; browser-permission-bindings.json; main §§15.1.1–3,19.2

HTML navigation no longer requires forbidden/custom headers. Same-origin JSON GET accepts absent Origin only with valid session-bound CSRF plus strict same-origin Referer and Sec-Fetch-Site:same-origin; unsafe requests use the explicit Origin-or-strict-Referer rule plus CSRF. The supported-browser condition and failure case are explicit. Referrer-Policy:same-origin, maintained session-based CSRF middleware/header configuration, preauth cookie, session rotation and no-store bootstrap make the intended path feasible. Verification/recovery codes are body-delivered and manually submitted, not URL secrets. Fixed JSON and form routes prevent caller reclassification. All 33 effective operation rows match OpenAPI method/path/class/security; four service request/response body and status sets equal their inherited authoritative operations. API-key boundaries and current authority remain preserved.

Actual mounted browser/proxy/header/CSRF/CORS/cookie tests remain required; no browser was run.

## ARCH-04 — closed

**Locations:** activation-protocol.md / Exact codecs and fingerprint preimages; Exact byte vectors; activation.sql:550–664 logical_preimage/conflict branches; activation.schema.json / ActivationTransition and VersionLifecycleTransition; main §19.1.5

ProductionProfile selects PPJ-1 and omits only /ref/digest. Pointer and lifecycle fingerprints now have exact closed logical preimages; transient transition/check/time fields are excluded and current proof is independently revalidated. SQL stores and compares actual logical JSON as well as fingerprint before completed-result reuse. The three printed canonical byte strings independently parsed and matched stated UTF-8 lengths/SHA256 under bounded Python serialization/hash checks; no schema/runtime engine claim is made.

Independent runtime codec and same-key fresh-proof replay/adverse-input tests remain required.

## Cold extraction follow-through

**Scenario 4:** Historical I1 CurrentAuthorityCheck stays as immutable evidence with stable deployment FK. Actual I2 gate compares current incarnation and fresh nonce/witness before effect/status reuse. RB1/RB6 retain original-primary deployment-exclusive pinned session, complete current frontier, denied candidate, current control/retention/auth/effect reconciliation. Provider unknown refund keeps exact original business key/invoice/policy/root/full reservation; replacement cannot settle or discard it. With ARCH-01 fixed no new physical incarnation obstruction remains in the reviewed delta.

**Scenario 5:** Register target and own version_lifecycle candidate0 plus one stable inactive head if absent. advance_lifecycle validates exact evidence then adopts actual digest-bound decision under own revision. Existing v1 remains active. For v2 pointer effect acquire G5 deployment/control then sorted stable heads/version rows; compare expected source ref/digest/head and target lifecycle; resolve current prerequisites, finite budgets, actual installation and mode decisions; verify complete retained binding census and exact compatibility/withdrawal evidence. G5 T1→pending→T2→ready then T3 advance applies service gates and head CAS with intent/mirror finalization. Retired target cannot reactivate; old Offer/Assent/invoice/remedy remains original. Actual first source schema and buyer/commercial values remain appropriate external factual choices.

## Exact reviewed identities

- `docs/2_canonical_design_spec_v0.5_draft.md`: `793fdb4a5b642a43ef4eecd884f3a395fa01db021d8b07ed825be1b5bb992fe0` (matches freeze).
- `docs/design/platform_v0_5/packet-index.json`: `a10c1299cec860a1c23074d2bf4619c6308f2018ecb067b5d61a5e9c1be83730` (matches freeze).
- `docs/design/platform_v0_5/product-policy.schema.json`: `b44a96f0573210cba68fb8db82cc7a81c04573c46c3994b3b2d76ae876b097e9` (matches freeze).
- `docs/design/platform_v0_5/policy-validation.md`: `ddeeaf7cf295191d0ca359141d7f4f9f8dd9526dcb536c2bdd13058d120906be` (matches freeze).
- `docs/design/platform_v0_5/activation.schema.json`: `37aefb39eda8beb6bcb956d41fc69f83e312255f1a0f81f6a8e0558a88b11737` (matches freeze).
- `docs/design/platform_v0_5/activation.sql`: `86eb5104bbcc6abef3b210907db3ab23e2ad7196cee58f05163743a6ed4be769` (matches freeze).
- `docs/design/platform_v0_5/account.openapi.json`: `a2805b84ccaf455d3ab96194441b306a559a16d96e3d28b39f7827b9f2e314d1` (matches freeze).
- `docs/design/platform_v0_5/activation-protocol.md`: `3555ae4e2b04fe710fa4b65ded3e5a426a90f8a569449c7f4c1d66a6db239523` (matches freeze).
- `docs/design/platform_v0_5/browser-security.md`: `01b2fabfb26559c3d74d24cb1af99d721c7ebd5855dff7631a59130b3bf3b497` (matches freeze).
- `docs/design/platform_v0_5/discovery.openapi.json`: `d9c8ff9448da521d46e8ae38fd07ef87845d1811aceb7a85de7a506f98df59d7` (matches freeze).
- `docs/design/platform_v0_5/browser-permission-bindings.json`: `247c4e715dab7b17035920805d5cec73c1aacde7b451d0deaf74c82c9da650e5` (matches freeze).
- `docs/design/platform_v0_5/service.openapi.json`: `8fd8fae8b4a5ad0cd0c5cb7c0e96f5ba288b41c3dea677d73bb0c02b101be62f` (matches freeze).

Reuse prior bounded sound paths for original-root budgets, retries/completed checks, source/native identity, synthetic isolation, credential dispatch and J1 provider/refund authority. No broad v0.4/original re-audit or claims about unperformed evidence layers.

Only the two assigned /tmp recheck reports were written. Root remains the canonical writer.
