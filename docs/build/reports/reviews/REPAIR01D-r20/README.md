# REPAIR01D affected observer and client proof review

Archived 2026-11-20T22:42:57Z by codex-desktop/model-not-exposed/coordinator. Reviewed head `7f3251b325b9a0e4fcf21c1914a9bb2bc5a3bb76`.

Read findings.md, coverage.md and reconciliation.md for the independent disposition; decision-review.md maps individual client proof claims. One major test-helper defect and two narrow proof limitations remain. Exact-head CI success does not close them.

`receipts.tar.gz` preserves all 177 unique frozen/final diagnostic receipts. SHA-256 `eaafa7b63334c68e9dd5c0dd6f4922df0374a72db1bf82bd9f6e7cabca84dd5b`. Member paths and digests are the union of freeze.json/evidence_sha256 and handback.json/evidence_sha256, verified after archive readback. Extract into owned scratch only. Original absolute local paths are provenance; this archive retains the bytes. No disposable environment, full Git objects or recursive author evidence is included. Author proof is linked at ../../REPAIR01D-ac6-proof/.
