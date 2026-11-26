# Independent whole-repair findings

Reviewed aaeb149160661e0e815d1eaff1ccaa9a53fd5e8e through 26bddcbc9f731087457c54de1e1451f6e0a708dc. Tree 936f47a366e5579d75784390d098cc8154e9ca4e. Both findings concern observable account response behavior. The control evidence is under diagnostics/auditor/.

## 1. Major — an unrenderable public request ID passes acknowledgement preparation

REPAIR01D AC4 requires the facts needed for a public acknowledgement before a fresh effect. The ordinary response adapter renders AccountResult.request_id as UTF-8 HTML. In engine/foundation/fund03/identity.py:498 the test for a public ID checks exact string type, prefix and maximum length. A string containing an isolated surrogate after the prefix satisfies all three. The normal ID generator only emits ASCII. This finding is confined to the malformed retained-record case explicitly covered by AC4.

The data-only probe extracted the exact predicate from the pinned source AST. It accepted the ordinary ID and the unencodable ID, and rejected an empty ID. Django rendered the ordinary ID in the actual account success template. Rendering the other accepted ID raised UnicodeEncodeError. See ack_render.py and ack-render.log. No authentication guard was removed or account transaction driven by this probe. The resulting response failure is observed. An account effect preceding that failure is an inference from the order of _verify_mailbox / _complete_password_reset, _acknowledge, and _account's render call. No external path for creating such a record or real account effect was demonstrated.

FUND03 should establish a renderable nonsecret identifier at the existing public pre-effect and historical checks. Keep restricted-only optional fields and the established wire error ordering. Recheck normal returned identifiers and the response-preparation boundary on the same ticket.

## 2. Moderate — signup accepts a configured declaration whose disclosure disappears from the form

H2 W04 specifies visible service/privacy terms and necessary processing disclosure before Create account (docs/design/H2_discovery-purchase-and-activation.md:134). The adopted account-flow contract binds signup to the current server-declared version. In engine/admin/admin01a1/accounts.py:257, form_data emits TERMS_TEXT only for the one exact FIXTURE_TERMS tuple. It still emits a hidden valid reference for other supported declarations. The form has no terms link. Successful signup for a valid nondefault declaration is an explicit corrected-tree test case.

test_terms_display.py used the ordinary mount, kept the original synthetic content digest and changed just the version. The default GET returned 200 with the fixture disclosure. The next GET returned 200 with the new hidden version, an empty disclosure and no terms link. Its ordinary protected POST returned 202 and queued one isolated delivery. The visibility assertion failed at that specific comparison. See terms-display.log. This is a fixture UX and configuration-contract issue. The built-in default renders its text correctly. No legal, commercial, source or external user outcome is claimed.

The form owner should resolve the displayed content or a usable local reference together with the exact configured declaration, and report unavailability when it cannot do so. Preserve the existing safe submission diagnostics. The repair changed this presentation/validation path. The fixture-only visible-text conditional also existed at the predecessor.

## Verdict and independence

Return the two items for same-ticket correction and affected recheck. See coverage.md for the remaining proof obligations. B51 and the parent quality hold remain in force independently of these findings.

This was a fresh range audit. During setup a command showing the tail of the ordinary detached checkout log exposed the pinned head's one-line commit subject about expiry and configured terms. It identified two topics also visible in the assigned tests, and may have directed attention to configured terms. It supplied no probe, rationale or verdict. No earlier reviews, ADR035+ rationale, author run/PR body or prior diagnostic bodies informed these findings. The findings were derived from the original acceptance sources, final implementation and new fixture checks. This is not the separate blind whole-A1 audit.
