<!-- docs/design/engine-phase2/09_resolution_maintenance.md complete heading 7.2 source SHA256 5521dbb3dda39ed3f5a3c9830431cbed13e688eecee08df59d8eee07c5f10f91 -->
### 7.2 Trigger classification and exact actions

| Trigger | Immediate containment and durable effect |
|---|---|
| New/repeated observation | Compare same occurrence and compatible semantic signature; repeated value adds observation trace, zero semantic/business event. New supported information creates proposals. |
| Late/backfilled record | Preserve old valid/source date, actual current observation/inference/knowledge time; label historical addition. Recompute affected time queries/aggregates, never backdate knowledge. |
| Publisher correction/retraction | Preserve actual correction evidence; close only affected assertion/decision scopes; recompute descendants and expose before/after. Source withdrawal versus record no longer in a view remains distinct. |
| Partial/failed/view-limited absence | Update exact coverage/health; no disappearance/closure/revocation/repayment. Supported complete-frame absence may assert only the named view-membership fact. |
| Mapping/codebook/operator/model/ontology change | Invalidate relevant assurance/feature/evaluation dependencies; replay under new exact version, stage system-interpretation repair. Changed bytes alone are not a source event. |
| Identity merge/split/reversal | Compute membership, reconciled-value, relation endpoint, aggregate, public-handle, publication/query and any downstream event impact together. No intermediate identity-only visible state. |
| Current permission/retention restriction | Install current authoritative barrier first; fence reads/derive/release, then traverse and disposition all F6 layers. Semantic validity is unchanged unless separately corrected. |
| Body deletion/loss | Preserve only admitted residual metadata, set replay/original/projection availability independently. No reconstruction from a downstream copy unless separately permitted and truthfully labelled as that copy. |
| Permission restoration | New current evaluation/projection and exact semantic-head eligibility; never reopen superseded knowledge intervals or erased content. |
| Conflict/new adverse evidence | Mark affected conclusion disputed; retain contrary evidence and recompute with policy-specific conflict rules. Latest arrival alone cannot win. |

