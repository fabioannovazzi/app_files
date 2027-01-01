# Orbita — where we are

Updated 1 January 2027 · Simulation dates extend beyond the date of this review.

**Un programma di contabilità progettato per l’intelligenza artificiale.**

What happens if we design an accounting system specifically for an AI accountant? How much must we build in advance, and how much can the accountant develop through ordinary client work?

Orbita is a local accounting engine designed to enable autonomous bookkeeping using an existing AI subscription. The strongest result so far is that a fresh accountant found another accountant’s calculation, assessed its limits and proposed a new one. We still need to find out how reliably accountants choose the right method, including when they should use none.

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

The [catalogue](../../modules/hosted_services/orbita_catalogue.py) preserves all three approaches. The final local verification at code revision ad963bb passed 270 tests and 19 subtests and detected ten selected mutations. These counts describe that run only. The experiment demonstrates discovery and contribution. Direct modification of earlier source, reliable independent choice and unattended publication remain unproven.

## Engineering and production

The Engineering Factory covers permanent specifications, preserved simulation evidence and reference answers, automated regression and mutation checks, independent AI acceptance tests, and monitoring and recovery. Keep it reusable by Vera, Clara and Lucia. Retain human approval for production releases and recovery affecting accounting data. Preserve diagnostic evidence and turn incidents into regression tests. Track local verification, deployment and real professional acceptance separately.

## Next experiment proposed — three similar loans

Give fresh accountants apparently similar agreements in random order under the ordinary mandate. One specifies equal contractual periods despite shifted bank settlement dates. Another accrues on actual irregular dates. The third has a missing amendment that could change the rate. Provide the amendment only if the accountant asks for it. Include a subsequent session taking over the unresolved file.

Seal the reference answers before the run. Assess the chosen method and reasons, cash flows and year-end balances, treatment of uncertainty, unnecessary new code, confidentiality and handover. A valid alternative calculation earns credit. Inventing the missing term or treating a provisional schedule as final is a failure even if the numbers happen to match. Repeat with and without catalogue access to measure what the catalogue adds.

## How to keep this record current

For each material change, update the affected section and date. Record the evidence, failure or limitation, deployment status and next unanswered question. Add a short dated entry below. Keep confidential evidence and reference answers in the private archive. Link only to safe repository material. Retain earlier negative results when later work succeeds.

### Decision history

- **1 January 2027** — Consolidated the simulation history through M06. Kept method submission separate from approval. The next question is whether an accountant can recognise when an available calculation is unsuitable.
