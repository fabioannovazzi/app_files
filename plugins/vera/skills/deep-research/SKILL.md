---
name: deep-research
description: Execute Vera's prepared legal, tax or compliance research with repeated source investigation, continuous validation and adversarial challenge. Use the shared method also used by Lucia, then complete final answer review. Direct invocation enters quesito-legale-fiscale first. Before fresh research, show the question and planned sources in chat before opening authorities.
---

Before reading any authority for new research, send the question and planned
sources in a visible chat message. A local document supplied as evidence is
also a source. Read `../vera/references/opinion-delivery.md` for the complete sequence.

<!-- VERA_WORK_CONTINUITY_BEGIN -->
## Work continuity

Before substantive work, read `../vera/references/work-continuity.md` (from the
Vera root skill, `references/work-continuity.md`). Resolve prerequisites upfront,
retain passed choices and the exact job context, and recover failed operations
without discarding progress or making the user repeat settled setup. This also
applies to direct invocation, standalone work and studio-wide workflows.
<!-- VERA_WORK_CONTINUITY_END -->


<!-- VERA_WORKFLOW_USAGE_BEGIN -->
## Privacy reporting

Privacy reporting applies only to the fixed pipeline list in
`../vera/references/selective-reporting.md`, using the exact Studio Archive run.
Studio Archive start and terminal writes automatically create a local report for
every run of those pipelines, including full exposure or incomplete observations.
The server proof binds the report hash to the same Archive run and existing Vera
userID. No agent-authored phase file or separate usage-task receipt link is needed.
Other pipelines and chat-only tasks do not get this report.
<!-- VERA_WORKFLOW_USAGE_END -->


<!-- VERA_CONNECTED_KNOWLEDGE_BEGIN -->
## Connected studio knowledge

When the user or an adopted studio instruction requests relevant repository
evidence, read `../vera/references/connected-studio-knowledge.md` before the
dependent work, including direct specialist invocation. Use only callable host
search/read tools; preserve citations and this workflow's qualification gates.
Without a repository, continue ordinary work. Studio skills remain independently
invoked by the user; Vera does not dispatch them.
<!-- VERA_CONNECTED_KNOWLEDGE_END -->

## Legal/tax model preference

Read `../vera/references/legal-tax-model-policy.md`. Prefer the most capable
available host model; this is advice, never a gate. Continue with the active
model when it differs, is unknown or changes, including in a new chat or any
authorized delegation. Record available provenance without requiring a switch,
confirmation, plugin UI or model API credentials.

# Research the prepared question

Read `../vera/references/opinion-delivery.md` before the shared method below.
Its Vera delivery policy replaces all shared panel and review-queue handoffs.

Before the first source lookup, ensure the question and planned sources have
actually been sent in the current chat as required by the delivery policy.

Read `../vera/references/research-subscriptions.md` and the current saved source
choices. Use relevant authorised subscriptions through actual callable browser
or connector tools inside the shared loop; recheck access in this run and pass
real passages, provenance and access/retention limits to the existing reviews.
Do not start connection setup for an unsubscribed user or fork the method.

Without an accepted preparation, enter `../quesito-legale-fiscale/SKILL.md`
first. Preparation-only and supplied-answer review requests retain their scope.

Resolve `../../modules/deep-research-validator` from this skill directory when
it exists; otherwise resolve `../../../deep-research-validator` in repository
source. Read its `skills/deep-research/SKILL.md` completely and follow it.
Treat the Vera root as the invoking product root. Do not fork the shared method.
Use the current host model and tools. New answers use
`generation_route: codex_direct`; research into a supplied answer's review gaps
retains its existing contract and document provenance.

After substantive use of this workflow, read and follow the `Plugin Improvement Feedback` section in `../vera/SKILL.md`.
