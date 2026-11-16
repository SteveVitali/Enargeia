# D2-P27 independent review

Reviewer: `/root/d2_p27_review`. Date: 2026-11-08. Scope: local P01–P26 work/cost inventory only. Candidate not yet inspected; criteria and independent arithmetic below are frozen before candidate release. No source, billing, private-invoice, held-file or implementation access.

## Frozen acceptance criteria

1. Inventory must be dated, reproducible from actual filtered resource rows, exclude P27, retain both complete and stopped work, preserve original category names/evidence classes, and check duplicate/missing rows. Use decimal arithmetic; do not fabricate precision beyond the recorded values.
2. Keep elapsed sums, allocated agent proxies, actual attention, cash, quotes and invented sensitivities separate. Mixed measurement bases, waits, idle treatment, excluded closure/setup/verification and missing endpoints prevent a full-program labor/duration/accounting claim. A status of complete denotes the batch disposition, not full D2 acceptance.
3. Every blank inference amount remains unknown. A zero known subtotal with no known monetary inputs cannot mean zero incurred cost, complete costs, a zero invoice or savings. USD labels on unknown inference rows do not establish currency/FX for other costs.
4. Prospective research/build/operation, recurring repair, typical/tail/incident workload and cash gaps need evidence class, owner/readout and the missing payer/identity/service-period/payment-month/currency/FX/allocation basis. Unknown future evidence can remain unknown; no actual operation or new invoice collection is required to accept this local inventory.
5. Count each payment/work identity once across source/product/company, keep prepayment cash separate from service allocation, and founder noncash effort separate from cash. Do not reprice F9 or rerun P03. Preserve all outstanding research/OBS/RC/source/acceptance gates and no implementation.

## Independent baseline computation (before candidate)

Read all seven fields of the 78 filtered `resource-log.csv` rows in eight bounded views, then independently used `csv.DictReader`, exact D2/P01–P26 category filtering and `Decimal` sums. Reviewed the selected execution-state fields for all 26 batches in four bounded views. Original filtered records remain in this review session's tool receipts, not an author aggregate. Canonical serialization was `json.dumps(rows, sort_keys=True, separators=(",", ":"))` over CSV order; SHA-256 `7246d09fe06abfb4da2e9b083aaa2e1115309b56a489872154b93b5c856653f1`.

| Recorded category suffix | Rows | Recorded sum | Evidence class |
|---|---:|---:|---|
| `elapsed_wall_minutes` (P01–P03) | 3 | 53.61 minutes | 3 actual |
| `elapsed_minutes` (P04–P26) | 23 | 275.650 minutes | 5 actual, 18 measured |
| `allocated_agent_minutes_proxy` | 26 | 763.467 agent-minutes proxy | 26 estimate |
| `inference_usd` | 26 | Unknown; all 26 amounts blank | 26 unknown, currency USD |

Elapsed-row arithmetic sum: **329.260 minutes**; never add it to the proxy total. No duplicate categories, missing expected categories, unexpected categories or numeric-zero amounts in this selection. All 26 expected batches have three rows. Status coverage is 15 complete and 11 stopped. Resource recording dates span 2026-11-07T12:44:54.876217+00:00 through 2026-11-08T09:51:46.874020+00:00; earliest batch start is 2026-11-07T12:29:19.672798+00:00. P02 has no `completed_at` in selected execution-state fields; its elapsed resource value is still 17.7 minutes and remains included. No inferred endpoint substitutes for the missing field.

Basis examples checked: P01/P03 exclude known reviewer interstage idle; P06/P09 conservatively carry author allocation to reviewer return; P19 includes root gap/setup since P18 close; P25/P26 conservatively carry three roles through root closeout. P22 resource source specifies root+reviewer whereas execution-state basis generically mentions root/reviewer/author; accept the recorded numerical proxy only, not an independently measured or fully reconciled role allocation. Listed sums neither deduplicate all actual attention nor reconstruct a complete program clock.

## Concrete counterexamples to apply at candidate review

- **Unknown cash:** an ordinary sum over the 26 blank inference amounts produces an empty-known subtotal 0. That does not resolve any of the 26 unknown values. One unrecorded positive invoice is compatible with every supplied row, so any zero-total/complete-total claim fails. No actual cash payer/payment month/receipt/FX/allocation is supplied by those rows.
- **Duplicate prepaid cash:** accepted F4's invented $1,080 source payment in M2 covers M3–M14. Adding each $90 service allocation to cash would manufacture $2,160 out of a single $1,080 payment across the full coverage period. This is only a synthetic counterexample, not actual spend. F9's displayed-dollar annual fee equivalents likewise do not establish monthly actual payments or USD identity.
- **Duplicate shared repair:** F4's invented four shared platform repair hours are counted once; multiplying them across products/sources would inflate work. Analogously, a shared current subscription cannot enter source, product and company cash totals independently. No local allocation weights currently establish an actual dollar split.
- **Overlapping role clocks:** P25 elapsed 13.205 minutes already sits within the 39.616 allocated proxy; their sum 52.821 is not measured active work. Carrying earlier stopped P13/P18/P19/P22 rows separately is valid recorded work retention, but does not authorize counting the same payment/attention identity twice.

## Disposition

**Accept the local P27 inventory, subject to coordinator disposition.** Candidate inspected after the criteria/baseline freeze: exact F11 heading through immediately before `## Materiality`, plus the actual duty12 row. Exact section SHA-256: `85e9635b7cdb2780c10a0218c55326ffbcdc1adaaeb8249ceb554223ef1549d2`. Whole primary-file SHA-256 independently verified once: `be7870cccfa5fd8ab2605a02d1373e3c66a32fd3c3a685443ec2ff400f33dd6b`. Whole-file and section hashes have different explicit boundaries; the verdict rests on the actual F11 and duty12 content inspected against independent records and frozen criteria, not on hashes as proof of comprehension.

All aggregate claims reconcile with the independently read 78 resource records and 26 selected execution-state records: suffix counts/classes, 53.61/275.650/329.260 elapsed sums, 763.467 allocated proxy, 26 blank unknown inference amounts, 52 nonblank time amounts, zero explicit numeric-zero amounts, 15 complete/11 stopped dispositions, date bounds and no missing/duplicate/unexpected categories. P02 missing completion and P22 differing role descriptions are explicitly preserved; P19 setup and additional closeout costs remain limitations, not reconciled measured work.

The concrete counterexamples do not produce an unsupported inference: 26 unknown cash values cannot become $0; F4's empty-known subtotal remains incomplete and wholly separate from actual cash; prepayment cash cannot also absorb its monthly allocation; shared repair/payment identities are counted once; and elapsed time cannot be added to an already overlapping allocated proxy. F9's unverified displayed-dollar currency and conditional crossovers supply no current quote, actual invoice or cash conversion. Candidate does not claim a fully reconciled allocation or full-program costs.

Duty12 now points to the delivered inventory while retaining current D2/G6 evidence/completeness obligations. Unknown actual attention, billed inference, subscriptions, allocation and cash remain explicitly owed when evidenced rather than being deferred into an already accepted zero total. The five prospective classes have owners/readouts and common required cost dimensions; typical/tail/incident workloads and ongoing founder repair remain unpriced. These are permitted unknowns for local research design, not permission to claim viability, operate, or accept the whole D2 dossier. Existing duties and gates remain. No content repair requested.

Review completed UTC: 2026-11-08T10:04:37.555074+00:00.
