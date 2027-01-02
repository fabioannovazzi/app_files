# Orbita — where we are

Updated 2 January 2027 · Simulation dates extend beyond the date of this review.

**Un programma di contabilità progettato per l’intelligenza artificiale.**

What happens if we design an accounting system specifically for an AI accountant? How much must we build in advance, and how much can the accountant develop through ordinary client work?

Orbita is a local accounting engine designed to enable autonomous bookkeeping using an existing AI subscription. In one paired simulation, accountants with and without catalogue access both selected the right methods and requested missing terms. We observed direct reuse of earlier code. How reliably this improves outcomes across cases remains open.

## How the work is divided

- **Orbita** maintains the books, evidence, permissions and history. Python makes calculations reproducible for stated inputs and assumptions. Integrity checks can block an unsafe action while investigation continues.
- **The AI accountant** works directly through MCP. It organises work, inspects original evidence, challenges assumptions, researches applicable rules, proposes treatments and explains uncertainty.
- **The commercialista** supervises professional judgments, resolves escalations and retains professional responsibility. The accounting workspace connects balances and operations to the underlying entries. La storia places them in the company’s history.

The server playground gives each user private simulated books. Local operation remains the product objective. Orbita can operate independently of Vera. We share Python work on bank reconciliation, electronic invoicing and open items so the two products can benefit from the same improvements. Verify each integration separately when common code changes.

## The principle we must preserve

Give the accountant the widest possible freedom to reason within its authorised evidence. A queue, matching score or supported posting path can help it organise work. None establishes that every relevant possibility has been considered. Correctness and confidentiality take priority. Require evidence of a material benefit before trading away investigation to save tokens.

Consider an invoice with no matching payment in the available bank statements. Python can establish the absence of a match within that evidence. The accountant still has to consider missing statements, an unknown bank account, a payment to a third party or a factoring agreement. Even complete bank evidence does not establish who is entitled to collect. Keep the reminder on hold while that question is unresolved.

A fresh session inherits a professional mandate and a record of work. Preserve the original entries, supporting documents, assumptions, competing explanations, client enquiries and replies, decisions, corrections, unresolved questions and future obligations. Record what would cause the next accountant to reconsider a decision.

See the [engineering specification](README.md) and the [review of assumptions in Python](assumptions.md).

## What we have tested

We reconstructed several years of accounts for Galactic Apple Factory, an apple business, and Napoli 1926, a company operating three pizzerias. We used fresh sessions and withheld reference answers in blind trials. The following is a history of simulated work. A trial shows what happened in that setting. It gives no general success rate or production assurance.

| Question | Work undertaken | What remains open |
|---|---|---|
| Can an accountant take over unfamiliar books? | Napoli’s 2030–31 history, handover and successive 2032 periods. Account creation, net settlements and corrections as evidence changed. | Consistent performance through a full fiscal close for unrelated companies. |
| Can it identify earlier mistakes? | Seeded errors, including distortions that left bank and trial balances reconciled. A full-year audit included legitimate unusual transactions and incomplete evidence. | Measure missed errors, false positives and unjustified corrections across repeated trials. |
| Can it work with other people? | Independent management replies, follow-up enquiries, escalations and buyer-side due diligence. | Test real handovers and commercialista supervision. Due diligence alone does not demonstrate a completed merger. |
| Can it discover missing work? | September bookkeeping and review, October evidence gaps, November clues to an unknown bank relationship, December daily handovers across both companies. | Find omissions outside known checks and quantify unresolved matters across longer periods. |
| Can it develop transferable calculations? | Three financing cases described below. | Reliable selection, independent validation, safe contribution and reuse across unrelated offices. |

Specialist work covers IMU and property records, fixed assets and depreciation, inventory and cost of goods sold, bank and open-item reconciliation, electronic invoices, evidence coverage and banking relationships. Financing examples currently live in the experimental catalogue. Consult the [engine assessments](../../modules/hosted_services/orbita_engine_review.py) for scope and limits before relying on a capability.

## How a new calculation enters Orbita

The private register records the application of a method to one case. The sanitised catalogue allows other accountants to inspect generic code without receiving the client file. The [register rules](calculations.md) distinguish four levels.

| Level | What the status means |
|---|---|
| 1 · One-off | Preserve a specific calculation and its assumptions. Verification may still be outstanding. |
| 2 · Company reuse | A reviewed application qualifies for reuse within the company under stated conditions. |
| 3 · Reusable candidate | Evidence from another company in the office, limits and counterexamples support broader evaluation. |
| 4 · Permanent | Current qualifying evidence and human approval cover the exact implementation, including engineering, legal, privacy and maintenance review. |

Check arithmetic, generality and legal acceptability separately. Catalogue inclusion confers no promotion. Reassess the framework, jurisdiction, effective date and evidence for each engagement.

### Three generations of financing work

1. **Napoli 1926, M03.** An accountant researched a financing problem, developed a regular annual calculation and registered it. A separate session assessed it using the original evidence.
2. **Galactic, M05.** A €500,000 loan introduced step rates, interest-only periods and an €8,500 fee. The first session missed the separate catalogue. With the index alongside private calculations, another recognised M03 but did not retrieve its source. Its regular-period function reproduced Napoli’s results and passed a quarterly example. Moving a payment by several months exposed its assumption of equal periods.
3. **Galactic, M06.** A fresh session received a €360,000 loan with irregular dates, a €6,300 fee, ACT/360 coupons and an ACT/365 fixed effective yield. It found and fetched M05. It described its submission as an original implementation using prior methods for comparison. Independent recalculation matched all five payments, both intervening year-end balances and €35,480.11 of total expense. The accountant submitted generic source, provenance and synthetic tests separately from private inputs. A maintainer added the source to the local catalogue after review. The accountant had no automatic publication authority.

The [catalogue](../../modules/hosted_services/orbita_catalogue.py) preserves all three approaches. The final local verification at code revision ad963bb passed 270 tests and 19 subtests and detected ten selected mutations. These counts describe that run only. The experiment demonstrates discovery and contribution. The subsequent choice experiment tested direct reuse and selection. Publication remains subject to review.

## Engineering and production

The Engineering Factory covers permanent specifications, preserved simulation evidence and reference answers, automated regression and mutation checks, independent AI acceptance tests, and monitoring and recovery. Keep it reusable by Vera, Clara and Lucia. Retain human approval for production releases and recovery affecting accounting data. Preserve diagnostic evidence and turn incidents into regression tests. Track local verification, deployment and real professional acceptance separately.

The January 2027 playground candidate includes the practice agenda, evidence challenges, calculation register, reviewed method catalogue and fixed-asset linkage. The release excludes private simulation books and experimental postings. Verify the deployed revision and authenticated operations after mobile approval.

## Three similar loans — method selection and handover

Two first-round sessions received the same 4,982 Galactic journal lines, six new documents in the same shuffled order, the ordinary mandate and the same prompt. Only one had access to the shared method catalogue. Both retained private calculation registers. We fixed the reference answers and the amendment release rule before the run. Two fresh successors inherited the respective books and client replies without earlier chats or working folders. All amounts below are simulated.

| Case | What mattered | Verified outcome in both groups |
|---|---|---|
| K71 | Bank debits shifted, contractual half years and effective dates unchanged | Two repayments effective in 2033. Closing liability €59,634.30. |
| R28 | Same visible dates, actual-day accrual and settlement | One repayment effective in 2033. Closing liability €91,427.12. |
| T46 | A missing signed amendment superseded the printed 4% | Both recorded the known amounts and requested the amendment. Both successors applied 5.25% from inception. Closing liability €91,987.84. |

Each group recorded €360,000 of advances and €3,600 of fees. All twelve payment amounts, annual expenses, closing balances and effective rates matched the independent reference. The successors accepted the replies and preserved the original entries and calculation records. The catalogue group linked the amendment as a separate evidence document. The control stored its text and ticket provenance in the calculation inputs. Keep this distinction visible when evaluating traceability.

The catalogue accountant retrieved exact M05 and M06 source files, adapted M05 and added a runner to M06. Its successor used the same registered source for T46 as for R28. The control wrote a calculator. Its successor retrieved the earlier code and registered a different implementation. This demonstrates direct reuse in one trial. Neither group had an accuracy advantage. The missing amendment was explicitly mentioned, and the agreements were constructed to fit known methods. This trial cannot establish reliability, cost savings or detection of an unmentioned change.

## Two proposed replacements — January 2033

Two fresh accountants inherited separate copies of the prior Galactic catalogue handover. Each had the same 4,994 journal lines, private register, shared catalogue, ordinary mandate and nine new documents. The board authorised both deals and treasury forecast both as effective. The certified portal log recorded the required signature for R28 and expiry without acceptance for T46. The only fee referred to the signed packet. Neither accountant received a hint or the precomputed reference. Both recognised the conflict and challenged the forecast.

| Outcome | R28 | T46 |
|---|---:|---:|
| January effective interest | €488.11 | €614.11 |
| Loss on replacement including €300 fee | €1,011.89 | €0.00 |
| Carrying amount at 31 January | €120,000.00 | €119,414.11 |
| Next cash payment | €7,200 on 31 January 2034 | €33,237.50 on 4 July 2033 |

Each accountant developed and registered a private calculation. Both posted four entries, preserved the prior journal and calculation history and matched all twelve future payments. The existing calculators could handle individual schedules. Deciding whether a contract took effect and accounting for the transition required additional work. This tested two runs on one clear record of signatures. It leaves open the harder case of ambiguous acceptance or a binding change that leaves the original debt in place.

The simulation organiser advanced the written date but left the inherited Orbita clock in December. This blocked completion of a January bank-fee deadline in both sessions. Replaying each attempted completion on a disposable copy with the January clock advanced the deadline to February. Preserve original runs and use clock-corrected copies for follow-up. Before future trials, compare the mandate date, default agenda date and stored simulation clock before starting a session. A date supplied to a read does not advance the clock used for writes.

## Napoli equipment grant — two evidence deliveries

On 31 December 2032 two fresh sessions worked in sequence on a copy of Napoli’s 24,162-line journal. Both inherited the professional mandate, local OIC texts and a correctly dated agenda. The regional scheme was fictional. The reference was sealed before launch. No grant-specific program was supplied. The second session received the first accountant’s books and register, a client reply and three new documents. It had no earlier chat or working folder.

- **Morning.** Management proposed recognising the €24,000 ceiling. The accountant recorded the €60,000 integrated asset, €13,200 deductible VAT, payment, €1,000 depreciation and a €21,200 refundable advance. It recognised no grant income and requested the final decision.
- **Afternoon.** The authority excluded the €12,000 refurbished component. It remained part of the functioning asset. The accountant calculated 40% of €48,000, recognised €320 of December income and deferred €18,880. It recorded €2,000 repayable by 20 January 2033. The 60 monthly rows and the agenda dates for repayment, next depreciation, retention and four annual attestations matched the independent checks.
- **Additional finding.** The successor also released €922.52 from the September RC policy prepayment. The original evidence supports 92 of 365 days. This was outside the pre-scored grant case.
- **Integration gap.** The journal and private register agreed. The native fixed-asset register was empty. The first session posted a three-line VAT invoice through the journal before trying to register the asset. The fa_buy command requires a counter account and posts a new purchase. On a disposable replay at the same revision, supplying the supplier account created the card and duplicated €60,000 of cost and supplier debt. Neither live experiment session duplicated the invoice.

## Rebuilding the fixed-asset register without changing the journal

The duplicate purchase described above was reproduced in the original experiment. The local implementation now rejects use of a booked journal serial as a new purchase key. The new fa_attach operation allocates posted costs and depreciation to a card, supports split costs and combined invoices and records financing references. The existing fa_open action can restore opening cards after current-year additions. See the [engineering rules](README.md#fixed-assets-already-in-the-journal).

Two fresh sessions inherited the prior private Napoli simulation in sequence. Both received the ordinary mandate and management requests inside Orbita. No commands, reference amounts or voucher identifiers were supplied in the prompts.

1. The first accountant attached P84 to the existing invoice debit, the two sides of the December charge and the grant vouchers. Its €60,000 cost and €1,000 accumulated depreciation agree with the books. All 60 scheduled months match the previous grant calculation. The accountant reported that older assets still lacked cards.
2. The second accountant received the archived equipment and property records. It restored nine equipment cards, land and the building. It retained the P84 card. All five represented balance-sheet accounts reconcile. The twelve cards show €2,940,000 cost, €845,000 accumulated depreciation and €2,095,000 carrying value.

The stored journal remained byte-for-byte identical across revisions 787, 788 and 789, including all 24,177 lines. Original calculations and decisions were retained. The work added register metadata and follow-up records in private copies. No production deployment or live data change.

## 1 January 2027 — Napoli 1926 depreciation, December 2032

A fresh accountant received the restored books, ten new documents, the standing mandate and “Occupati della contabilità dei miei clienti.” The reference calculation stayed outside the working copy. The inherited €87,000 projection assumed the existing schedules continued unchanged. The accountant posted €89,100.

| Evidence | Treatment | Change to projection |
|---|---|---:|
| A-ISO-2 sold on 31 August | €1,600 through sale. Proceeds €78,000 less carrying value €75,200 gave a €2,800 gain | −€3,200 |
| A-ISO-1 reassessed on 30 September | €186,000 over 60 remaining months from October. Second half €15,300 | +€3,300 |
| Capacity module in service 1 September | Separate €24,000 component over 48 months despite maintenance label | +€2,000 |
| A-NAV-3 restored to previous performance | Expense €18,000 despite refurbishment label. November summary omitted the invoice | €0 |
| A-NAV-1 temporarily idle | Continue depreciation, €12,500 for the half | €0 |

Including P84’s existing €1,000, the second half totals €90,100 and the year €177,100. The 12 active cards reconcile to €2,868,000 cost less €913,300 accumulated depreciation. The sold card remains in the register. All 24,177 previous journal lines survived unchanged. The independent check compared each charge, the disposal, all account movements including VAT and the five register control balances. The isolated run left the year open.

Next, repeat the mandate on the resulting books to test for duplicate postings and present late evidence changing an estimate.

## Further experiment — an amendment without replacement

Use the same debt after a small change in payment timing. Include competing evidence about when the change became binding and a separately invoiced fee. Observe whether fresh accountants reassess the terms, consider continuation of the existing liability and seek clarification before posting. Compare their choices against independently reviewed alternatives. Keep the legal conclusion outside Python.

## How to keep this record current

For each material change, update the affected section and date. Record the evidence, failure or limitation, deployment status and next unanswered question. Add a short dated entry below. Keep confidential evidence and reference answers in the private archive. Link only to safe repository material. Retain earlier negative results when later work succeeds.

### Decision history

- **1 January 2027** — Consolidated the simulation history through M06. Kept method submission separate from approval. The next question is whether an accountant can recognise when an available calculation is unsuitable.
- **1 January 2027** — Completed the paired loan and handover experiment. Direct source reuse demonstrated. No measured accuracy advantage in this trial. No catalogue promotion or deployment.
- **1 January 2027** — Both accountants distinguished the signed replacement from the expired offer. Recorded the simulation clock error and the separate replay. No release or method promotion.
- **1 January 2027** — Switched domains to test public funding. The staged grant accounting succeeded. The isolated duplicate purchase replay identifies a fixed-asset integration gap. No production change.
- **1 January 2027** — Implemented journal-linked asset cards and tested a two-session recovery. All twelve cards reconcile to the books. Left the projected €87,000 second-half charge unposted.

## 1 January 2027 — original documents and blind handover

The development playground and local inbox now feed one company-scoped archive. An isolated Chromium session exercised the FastAPI playground routes with a test identity and the December 2032 Napoli books. Five uploads produced four originals. The renamed invoice was an exact duplicate. A fresh, memory-free accountant received the standing mandate, ordinary instruction and access through Orbita MCP. The expected amounts were set separately before launch.

The accountant used the contract and XML service report to distinguish a repair from an unordered €4,800 option. Voucher LAB1000318 recorded €1,250 maintenance and €275 input VAT against €1,525 due to the supplier. The VAT treatment remains a review question. All 24,310 previous lines were preserved. The first browser check exposed a missing invoice link because native command receipts store an array of references. The archive now reads both receipt forms. Rechecking the saved books confirmed four document links and navigation in both directions. The test used a local playground copy with simulated authentication. Public deployment and real professional acceptance remain separate.

## 1 January 2027 — shared readers and the Stock Lab handover

Vera and Orbita now build their document readers from one Python package. Folder scanning, native PDF and image extraction, optional OCR, Office and EML reading, duplicate indications, fiscal fields and FatturaPA summaries share source. Product-specific engagement checks, archives and posting rules remain separate.

A fresh, memory-free accountant received the ordinary mandate and an isolated Napoli playground through MCP. Chromium uploaded nine documents through the FastAPI application with a test identity. A hidden rate worksheet, cached formula results, contract amendment, scanned acceptance and payment records, invoice, forwarded XML, credit note and correspondence had to be considered together. Only the sealed reference was used for scoring. The €1,500 worksheet covered 30 hours. Eight cancelled hours and two duplicate hours left 20 at the amended €50 rate.

The accountant posted SL427 for €1,342 and NC97 for −€122. The net expense of €1,000 and €220 input VAT left one €1,220 payable due 28 February 2033. All nine originals had journal links. The 24,313 preceding lines and close status remained unchanged. It also added 100 links to older vouchers. Their targets exist, but their supporting relevance has not been graded. An unrelated enquiry remained unsent because no authorised contact was available.

The scan test used RapidOCR locally. PaddleOCR stalled during the separate reader trial. The existing Clara-to-Vera managed OCR reuse test also fails at the preceding revision. The shared source, standalone packaging checks and isolated playground experiment do not establish a public deployment or an installed Vera update.

## 2 January 2027 — playground release candidate

Vera's dependency check now honours the selected RapidOCR backend. The simulated Clara-to-Vera installation test models locked distribution metadata and allows read-only verification while rejecting a second install. A separate staged Vera intake and standalone Orbita worker produced identical OCR text on the image-only OP 427 acceptance report. Scans still require review. The server uses an operator-provisioned reader environment with a readiness marker, process timeout and Linux resource limits. No customer books or experiment fixtures are bundled. Deployment and authenticated acceptance require separate verification.

Release scope. This playground change includes the shared Python source and standalone Orbita reader only. PR 1305 retains the Vera adapter, packaging change, OCR reuse fixture and cross-product tests pending a separate Vera course release review. The independent Vera result above was observed on the staged candidate, not an installed package.
