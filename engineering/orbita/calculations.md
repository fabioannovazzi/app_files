# Calculation register and independent verification

## A calculation, a policy and a legal conclusion are different records of judgment

A result can be arithmetically correct while the chosen method is unsuitable or its use is legally unsupported. Every application has its own jurisdiction, reporting or tax framework, effective date and evidence. Ask separately about financial reporting and tax use where the answer can differ. The method's maturity never transfers an opinion to a new company, period or purpose.

For example, consider an oven costing €60,000 with residual value €6,000 and estimated lifetime production of 600,000 units. A units-of-production script calculates €900 for 10,000 units. Another reviewer can reproduce €900, question the reliability of the counter and leave the legal basis unresolved. The register preserves all three findings. No conclusion about legal admissibility follows from that example.

## Workflow available locally and through MCP

1. Use register_calculation for an externally calculated result. Preserve the actual script, environment, method identifier and version, inputs, tests, problem, evidence IDs and assumptions. The register stores reported code as inert text. Execution of arbitrary Python is outside this service. For IMU, straight-line depreciation and inventory, run_calculation executes an installed Python calculator with the same inputs as calculate and records the module source, Python version and actual output. The original calculate remains a read-only preview. Registration is explicit. There is no automatic migration of old calculations.
2. Leave reviewer empty until authorised. For a blind review select an active, distinct reviewer identity by email in the record or assign it once using update_calculation. The reviewer receives the company and run identifiers from the operator and uses get_blind_calculation with the author's office email. Only the problem, facts supplied as inputs, assumptions, scoped legal context, selected documents, identifier and digest are included. Selected documents are shared in full. Check authorisation, remove identifying details where possible and check the submitted evidence for accidental answers. The tool cannot remove answers embedded in an attachment. Do not send unrelated client files. The service does not send invitations.
3. The reviewer independently derives the expected output, evaluates the company policy and records a dated, reasoned legal assessment with verify_calculation. Use a fresh session with the reviewer's own connection if using AI. The system requires distinct member identities and one sealed submission. It does not prove that two identities are two different people or that an analyst has the necessary qualifications. Trusted local callers supply identity directly. Use authenticated MCP for separation between users.
4. Results use exact JSON comparison, with integer units or decimal strings. Native expected output is wrapped in a result field. A discrepancy persists in the register. Correct it with a new run and a new method version for a changed implementation. Every comparison failure on a version blocks further promotion of that version. Check later negative evidence even after approval. Historical levels remain historical. Withdraw affected applications explicitly.
5. Use get_calculations for the register or a specific run's history, code and aggregate version evidence. update_calculation links existing vouchers by date and voucher ID. It checks existence only. The accountant must verify economic correspondence. A link may document a historical posting even during investigation. The register neither posts nor vetoes unrelated ledger entries.
6. get_engine_assessments lists the engineering review in orbita_engine_review.py. Estimates reflect observed breadth, tests and limits. They are separate from the maturity assigned to a specific registered application. No prior run has been given retrospective approval.

## Legal review

Record the relevant jurisdiction and framework, identify the exact authority and applicable edition or provision, the interval it covers, the facts that satisfy its conditions, contrary authorities and the basis for the conclusion. Use supported, prohibited, uncertain or not_applicable with reasons. A claim of non-applicability also requires explanation. Where no effective authority has been established, identify the period being assessed and use uncertain. Only supported or reasoned non-applicability, along with exact agreement and an appropriate method, pass the case check. A reviewer may still be wrong. Orbita checks dates and records the citation. It does not authenticate its contents, resolve competing interpretations or give legal advice. Professional review remains necessary.

## Maturity and limits

| Level | Minimum controls in this implementation |
|---|---|
| 1 · One-off | Immutable application with sources and assumptions. Can remain unverified. |
| 2 · Company reuse | Reviewed eligible application, two distinct reviewed input sets for that exact method version in one company, boundary evidence and a reasoned promotion. |
| 3 · Reusable candidate | Level 2, eligible use in a second company in the same office, documented counterexamples and explanation of generality. Reuse is a hypothesis until independently tested across different contexts. |
| 4 · Permanent | Level 3, current qualifying evidence, digest-specific human approval with engineering, privacy, legal and maintenance records through the trusted local approve_permanent function. No AI promotion tool can assign level 4. |

These minimum counts are provisional engineering choices. Distinct input sets alone do not demonstrate real diversity. The register records evidence statements and references. It cannot prove that a test was well designed or that a review was genuinely independent. The offline approval function trusts the local administrator. It does not sign approvals or publish code. Separate code review, sanitisation, regression testing and the ordinary human release gate still apply. No evidence or source is copied automatically between clients. Aggregate counts are confined to one office.

## Test evidence

See tests/test_orbita_calculations.py and test_mathematical_agreement_cannot_replace_legal_review in tests/test_orbita_factory.py. The opinions in automated tests are fictional. The examples demonstrate role separation and mechanical checks. They are not an independent professional certification or a live AI field trial.

## Discovery across companies

The public examples in orbita_catalogue.py are manually selected extracts. The method index accompanies the private list returned by get_calculations and is available via get_engine_assessments. get_method_catalogue returns the index or the selected source with a content digest. No catalogue call reads another company's register. Inspect new extracts for embedded client facts, identifiers, executable side effects, imports and test data before release. A catalogue listing does not grant maturity or legal approval.

In the FR91 simulation a fresh session with a separate catalogue wrote its own semiannual calculator. A second session received the same books, documents and instructions with the index alongside its empty register. It identified the annual method's restrictions and independently wrote an equal-period engine. Neither session fetched the example source. The second version reproduced the original annual case and a quarterly bullet, but also accepted irregularly spaced dates. Preserve this distinction between finding an idea, using actual code and demonstrating suitability. Neither implementation has been added to the permanent library.

## Irregular dates and catalogue contributions

M05 preserves the regular-period function without its private example. M06 is a separate experimental proposal for actual-day contracts. The author retrieved M05 through get_method_catalogue and identified it as a comparison. The author described M06 as original work. The two methods have different inputs and time conventions. Do not substitute one for the other solely on the basis of payment frequency.

In the isolated simulation the accountant could submit general methods, provenance and synthetic tests in a proposals folder. The catalogue remains read-only to accountants. A maintainer inspected the proposal, compared it with independently computed cash flows and balances, checked the registered source digest and included only the generic source in the local catalogue. No automated publication, professional endorsement or production release follows. Private inputs, supporting documents and case-specific tests stay outside the catalogue.
