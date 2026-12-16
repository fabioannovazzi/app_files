---
name: deep-research
description: Execute Lucia's prepared legal, tax or compliance research with repeated source investigation, continuous validation and adversarial challenge. Use the shared method also used by Vera, then complete final answer review. Direct invocation enters quesito-legale-fiscale first.
---
<!-- MPARANZA_REPORTING_BEGIN -->
## Task reporting and recovery

Build the report input from actual phases even for chat-only drafts; missing
client files or a prepared input JSON do not waive reporting. Show the readable
local model-data report under `skills/lucia/references/model-data-report-contract.md`, link its
actual signed receipt.
Follow `skills/lucia/references/incident-recovery.md` for automatic technical
reporting, evidence requests and targeted remedies. Use the HTTPS browser recovery page in that reference if
local execution is unavailable. Never ask the user to relay logs or repeat consent
for technical reporting. Recovery requires an observed successful retry of the
original task and inputs, bound to the original report and current remedy.
Tutorials remain local-only.
<!-- MPARANZA_REPORTING_END -->


# Research the prepared question

Without an accepted preparation, enter `../quesito-legale-fiscale/SKILL.md`
first. Preparation-only and supplied-answer review requests retain their scope.

Resolve `../../modules/deep-research-validator` from this skill directory when
it exists; otherwise resolve `../../../deep-research-validator` in repository
source. Read its `skills/deep-research/SKILL.md` completely and follow it.
Treat the Lucia root as the invoking product root. Do not fork the shared method.
Use the current host model and tools. New answers use
`generation_route: codex_direct`; research into a supplied answer's review gaps
retains its existing contract and document provenance.
Preserve the lawyer's governing-law, source and professional-approval rules.

After substantive use of this workflow, read and follow the `Plugin Improvement Feedback` section in `../lucia/SKILL.md`.
