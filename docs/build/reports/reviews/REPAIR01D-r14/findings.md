# REPAIR01D affected recheck

Head `52d1128498cb6748feb27ace747888e1ca0704fd` against `26bddcbc9f731087457c54de1e1451f6e0a708dc`. The corrected lone-surrogate and signup disclosure cases pass. Two residual acknowledgement defects concern synthetic retained values outside the values normally issued by this process. Neither test exercised a malformed proof transaction or established external reachability.

## 1. A retained generation can pass the owner check and fail response construction

**Severity: minor in this isolated milestone.** REPAIR01D criterion 4 requires the facts needed by the public acknowledgement before a fresh effect, and the original committed generation on replay. The 115a account-flow §§3–4 and retry clause require a 200 AccountResult with that generation. The original activation schema defines a nonnegative integer without an upper bound at `docs/design/platform_v0_5/activation.schema.json:1518`.

`engine/foundation/fund03/identity.py:168` accepts every exact nonnegative Python integer. The public historical predicate uses that check at line 522. Fresh verification increments the generation at line 408 and ordinary reset applies the prepared increment at line 945. Both return the integer at line 537. The mounted view calls the owner before rendering at `engine/admin/admin01a1/urls.py:99` and the status element interpolates the decimal integer at `templates/account.html:6`.

On pinned Python, the largest 4,300-digit integer passes the owner predicate and renders exactly. Its successor also passes the predicate. Passing that successor to the actual success template raises ValueError during decimal conversion, before it can construct an HTTP response. Both the predecessor and final templates exhibit this. The order of the fresh writes is established by inspection. The failure itself was observed with data alone. No observed fixture transaction committed in this comparison. A naturally issued account starts at zero, so this concerns internal record validity and the claimed acknowledgement boundary. It is independent of the corrected identifier text check. Preserve the original schema and restricted APIs when deciding how to establish representability before the effect and on replay.

Reproduction and exact neighbors are in `diagnostics/independent/boundaries.py`, `boundaries.log` and `representation.log`.

## 2. Two accepted request-ID characters change in the supported browser representation

**Severity: minor in this isolated milestone.** The same criterion 4, the account-flow original-ID replay clause and manifest invariant 1 require the original identifier through its representation. The account result contains one request ID, exposed in the status element's `data-request` attribute at `engine/admin/admin01a1/templates/account.html:6`. The corrected `identity.py:496–503` check accepts an otherwise valid prefixed ID containing a carriage return or NUL. Both can be encoded in the UTF-8 response.

Chromium 156 read the former as a line feed and the latter as U+FFFD from the actual rendered attribute. The data-only test used the unchanged template response construction and the browser's native HTML parser. An ordinary ID, escaped markup punctuation, a literal line feed and a maximum-length supplementary-scalar ID round-tripped. The authority's normal identifier generator produces hexadecimal suffixes, so the defect does not affect normal generated IDs. The Python HTMLParser in the new test reads decoded markup and cannot establish the browser result for these cases. No receipt lookup, consumer action or security impact was inferred from the attribute difference.

Reproduction and exact neighbors are in `diagnostics/independent/representation.py`, `inspect-dom.cjs` and `dom.log`.

## Additional layout observation

At 320 CSS pixels with the root font separately doubled to 32 px, the real signup page was 375 px wide. Its email and password inputs each measured 342 px. The normal 320 px case and the enlarged 720 px case fit. The disclosure remained visible, the button state was correct, and axe returned zero violations in all four configurations. A matched predecessor/final rendering using the same styles reproduced the same measurements. The input layout predates this correction. H6 §4 distinguishes narrow reflow from its computed-font doubling check, so the combined stress result is reported separately for the whole-A1 review. It makes no claim about actual browser zoom or human use. Evidence is in `signup-layout.log` and `layout-pair.log`.
