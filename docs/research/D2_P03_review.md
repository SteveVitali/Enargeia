# D2-P03 independent economic review

Reviewer: `/root/d2_p03_review`; scope: D2-P03 conditional economics only.
No candidate code/output or new economic draft inspected before this freeze. B2 economic method, code and synthetic example inspected read-only; accepted B2 script neither imported nor executed. No external/source/raw/private/held-file action.

## Independent criteria and expectations frozen before candidate exposure

Frozen at 2026-11-07T13:14:18Z. Inputs: AGENTS → RESUME → current EXECUTION_PROTOCOL; synthesize-spec mode=run; current D2-P03 manifest/brief and full D2 contract; accepted D2 three-job cards and limitations; B2 economic method/code/example, dossier and matched-task contracts; original strategy economic/workload/overlap clauses; founder resource/scope decisions. Full D2 remains unaccepted, with primary buyer, five-arm, population, materiality and empirical observation duties intact.

1. **Buyer comparison:** same horizon and task, both arms' setup and all recurring work, failed/already-known/no-action cases, identity/contact rescue and verification. Buyer labor valuation is distinct from Enargeia cash. J1/J2 require incremental net award contribution or demonstrable labor benefit; administrative stage alone supplies neither. J3 can earn time savings on an existing-account monitoring task without any exclusive award.
2. **Independent break-even expectation:** if monthly price premium plus incremental amortized setup is `P`, incremental recurring buyer labor is `h` hours and hourly value `r`, the incremental contribution required is `P + h*r`. If task-quality/outcome parity is established and monthly time saved is `s`, affordable premium is `r*s` net of incremental setup/cash. Zero savings and positive premium cannot yield a favorable pure time-saving claim; negative savings make it worse. Positive J1/J2 value does not establish that award windows exist.
3. **Conditional crowding:** only a stated symmetric mutually exclusive award can use `q=min(q1/(1+gamma*(k-1)),1/k)`. Expected total awards cannot exceed one per opportunity. J3 independent administrative savings are not forced through `1/k`; known/unneeded updates and shared purchasing budgets still constrain demand. A complementary buyer type may use the same case without competing for the same award, but independently paying budgets cannot be presumed.
4. **Denominators and work:** source-case deduplication is independent of customer-case exposure. If 10 source cases reach 5 accounts, 50 exposures do not create 50 source cases. Shared case review occurs once; customer-specific qualification/support scales with applicable exposures/accounts. Fixed source overhead divided by more customers can decline while total customer work rises. Award and contact/identity assumptions remain job-specific.
5. **Company economics:** sum unique payment/invoice/account identities; reconcile source-family and product allocations to company costs, never add allocations twice. Accounts overlapping across jobs/territories require union and shared-budget scenarios. Contribution is net of refunds, payment, delivery/support and attributable source work; cash break-even versus founder-valued economics differ. Nonpositive contribution means no finite simple CAC payback. Zero account/useful-case denominators are undefined; unknown inputs remain null/incomplete, not zero.
6. **Cash/workload:** research, build and initial operations; one-offs and annual prepayment in the paid month; service amortization separately. Ordered outflows-before-receipts can require more cash than month-end deficits. Founder noncash hours and optional value remain separate; correlated platform repair is one incident plus separately identified downstream customer work, not independently diversified events.
7. **Evidence and falsification:** every invented rate/price/population/time/yield is sensitivity with units/period/origin/owner; actual inputs remain unknown. Results must include informative sparse/zero, high-rescue, overlap and adverse-contribution conditions and identify the actual measurement that can reverse them. No achieved threshold, adopted price, forecast, customer cap, source rights or production claim. P02 access/fidelity failure supplies no market counterevidence.

Independent simple arithmetic counterexamples reserved for candidate review: a $120 monthly premium at $60/hour requires two net hours saved before setup differences; 10 shared cases at 4 minutes plus 50 customer exposures at 3 minutes means 190 total minutes, not 40 or 200; paying a $1,200 annual invoice in one month costs $1,200 cash in that month despite $100/month service expense. These are reviewer-invented arithmetic examples only, not candidate inputs or D2 estimates.

## Candidate review

Initial candidate reviewed after root release; first review tool clock 2026-11-07T13:24:20Z. One material correction was required: actual-cost completeness was falsely true. **Final verdict after the affected correction check: accept the corrected D2-P03 conditional arithmetic contribution, subject to root disposition. Full D2 remains unaccepted.**

Initial identities verified: primary SHA256 `78b61b4f0bae8ba9261da9bc65557c146f43bf9596429881c33d467060909459`; script `784de6620542380bca13d016ebb30dee197e3f8711eea75e59bdc2ae8e9b12e5`; JSON `307ae72c7e738f3f652e83fc94bcdd9d727ad9c209ff3a7163b3f16acd087724`. Inspected whole script, affected primary dossier/F4 sections, complete non-ledger result structures and cash payment ledger; checked all129 input rows' metadata/type consistency. `--check` passed21 author checks and exact persisted-result comparison, but did not detect the defect below.

### IR-D2-P03-01 — Exhausted generator falsely marks unknown actual costs complete

Claim/status: VERIFIED local implementation/result defect; material to the null-versus-zero evidence boundary. `total(values)` first exhausts an iterable in `sum`, then applies `all` to the exhausted generator. `main` passes a generator of three null actual cost inputs. The persisted JSON therefore says `actual_cost_status={known_subtotal:0, complete:true}`, contradicting the unknown input record and primary note. The list-only null check passes while the actual output is wrong. Independent isolated helper execution reproduced both all-null generator → `{0,true}` and `[100,None,20]` generator → `{120,true}`. A zero known subtotal may be reported with an incomplete flag; it is not an actual zero total.

Correction: materialize the input once or aggregate both properties in one traversal, require the actual unknown-cost output to be incomplete, regenerate the assigned JSON and run a narrow meaningful regression on generator input. This blocks acceptance of the current artifact until fixed; it does not invalidate the synthetic scenario arithmetic or require a general testing framework. Root/author own correction; reviewer rechecks this affected path.

### Independent arithmetic and economic assessment

Independent `Fraction` arithmetic, calculated from declared parameters without calling the candidate economic functions, reproduced H=3 ordinary/Enargeia costs J1 $332/$329.3333, J2 $490/$465, J3 $240/$236.6667. It also reproduced J3's efficient-known-case alternative loss −$116.6667, J1 k=6 advantage −$14.4762, J2 one-useful-package k=6 loss −$9.2857, and continuous conditional equality points5.13636/11.63158. These are invented conditional equations only. The horizon reversal and rescue sensitivity demonstrate a real economic falsifier rather than asserting the three jobs are viable.

Account union independently gives ten units from twelve memberships and $1,320 receipts from eight $120 singles plus two $180 bundles. Product source allocations sum to $180 exactly; company service surplus is $728.40. Four J1×45, three J2×90 and five J3×20 qualification minutes, ten×15 support minutes and four acquisition hours give15.6667 founder hours; optional valuation yields −$211.60. Thirty source cases, three shared paid review hours and294 customer-case exposures remain different quantities. Buyer effort is not supplier cash; marginal account results explicitly exclude new fixed capacity and use a separate founder-value view.

Independent cash arithmetic gives M1 $530 and M2 $1,830 outflows, including the $1,080 prepayment in M2; M3 $501.60 cash outflow excludes a second source payment. Maximum month-end deficit $2,360 versus costs-first ordered deficit $2,861.60 and final cumulative −$1,541.60 are correct. The $90 difference between M3 cash and service surplus is prepaid service expense. Payment identities are unique; allocations reconcile rather than create payments. The correlated incident is4 shared+2 semantic+1 customer-communication hours=7, not multiple platform incidents. Expansion net retained contribution is180−60−150=−$30.

The105-minute J2 qualification-plus-support burden leaves only $5.40 marginal founder-inclusive contribution; the95.4-minute qualification threshold and rescue losses are correct. Cash CAC $80 and founder-inclusive CAC $200 remain distinct. Nonpositive margin/CAC denominators return null/no finite payback; zero useful cases return undefined cost/useful and no award offset. Independently exercised zero/negative/unknown award margin and zero q boundaries produce no favorable result. Those checks do not supply empirical prices, paid conversion or retention.

J1/J2 award dilution is expressly conditional on exclusive symmetric competition; J3 monitoring uses no `1/k` and retains a cheap-filter/prior-awareness falsifier. Other-type rho scenarios and the shared A/E budgets prevent assuming complementary use creates independent customers. The primary preserves full D2 buyer/population/five-arm/materiality work, nine observations, source limits and founder gates. No full-unit, rights, calibrated price, cap, demand, production or empirical closure is claimed.

### Affected correction review and final disposition

Root released the correction frozen13:25:46UTC. Corrected identities independently verified: primary `d6b05413d65d5e147f8e2c6a89a42c9b1bf4854e93078748cebfd01b091c9a69`; script `d9860c7f1110916b188407a95029a9184a5f675e0a1b16642ec507df9786605f`; JSON `94ab0dad01b9b07f90c8c8b8f09f906269d4fb936ac11aea71c94da820c08641`.

The helper now materializes the iterable once. Independent isolated execution confirms all-null generator → `{known_subtotal:0, complete:false}`, mixed generator → `{120,false}`, and wholly known100/0/20 generator → `{120,true}`. The actual persisted output is incomplete, and the primary explains that zero known subtotal is not actual zero cost. Read-only recomputation passes23 checks and persisted-result equality. The two added regressions exercise the failed actual path and mixed-input behavior; no general test family was created. The scenario equations and reviewed economic conclusions remain unchanged.

IR-D2-P03-01 is **resolved** in this corrected candidate; root's canonical finding ID is `IR-D2-P03-NULL`, an alias mapping rather than a second defect. No other material defect identified. Acceptance is bounded to executed conditional D2 buyer/supplier/saturation/cash mechanics and their honest limitations; it supplies neither missing primary evidence nor full-unit acceptance.

Reviewer effort: initial intake/freeze through13:15:12UTC; known idle from then to candidate-review start13:24:20UTC; initial/final candidate review and correction checks thereafter. Root records allocated spans; active labor, tokens and USD remain unknown. One reviewer output, one correction round, zero external/source actions and no B2 writes/imports/execution. No extra artifact family.

Scoped qualifier intake completed after freeze and before candidate exposure: B2/B3 primary method and limitation anchors, complete relevant temporal operating sections, P01 final verdict, P02 stopped outcome, current B2/D2 finding rows and accepted D2 source restrictions, nine observation rows, direct D2 economic/buyer/overlap trace plus OL-A2-0201/0202, and RC1–4. Local long views occasionally truncated; the material omitted intervals were separately read. No source-primary continuity was at issue and no external request occurred. Frozen criteria unchanged. Existing REV-B2-001/002 paid-month funding and counterfactual retained-contribution repairs are especially material to this review.

## Open questions

Actual buyers, prices, time advantages, joint useful recurring yield, procurement deadlines, retention, operating work and independently purchasing-unit overlap remain unknown. Original owners and full-unit gates remain unchanged.

## Spec requirements emitted

None.

Review completed_at: 2026-11-07T13:26:51Z
