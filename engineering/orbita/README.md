# Orbita engineering specification v1

Orbita is a local accounting engine designed to enable autonomous bookkeeping using an existing AI subscription. The hosted playground offers isolated simulated books. Vera is optional.

Read [Orbita — where we are](PROJECT.md) for the project history, evidence, limits and next experiment.

## Architectural principle — calculations are conditional on their assumptions

Python preserves the certainty of a calculation for specified inputs, dates, units, scope and method. It enforces accounting integrity, access rights and traceability. The accountant may challenge every assumption, examine all authorised evidence, seek missing evidence, propose alternative explanations and decide a method is inapplicable. No score, candidate list, work queue, supported posting path or token budget may limit professional inference. A failed check can stop execution while the investigation continues. An empty check cannot certify that nothing remains to investigate.

For each engine change document the inputs and their provenance, policy owner, omissions, available challenge and consequences for existing decisions. Test both a valid calculation and a plausible case outside its assumptions. A correction preserves prior evidence. Measure tokens separately from correctness, completeness, privacy and professional judgment. Minimise disclosure by retrieving relevant authorised evidence as needed. Preserve the ability to investigate beyond initial suggestions.

See [the engine review and challenge register](assumptions.md) for limitations that remain in the implementation.

## Trust and accounting boundaries

The AI interprets evidence, asks questions and proposes treatment. Python owns validation, integer calculations, ledger changes and read models. The registered workspace, company and source revision identify the books. orbita_grants opens transactional storage. orbita_mcp enforces the workspace identity and exposes the tool catalogue. orbita_play validates calls and builds snapshots. orbita_balances projects the same period for orbita_reports, account queries and the browser. orbita_enquiries keeps shared correspondence separate from private decisions. Seed files and database backups stay outside Git.

| Requirement | Acceptance evidence |
|---|---|
| Money is signed integer cents. Every voucher balances exactly. An invalid draft cannot be posted. | test_orbita_factory and replay. |
| Never reopen a closed year through ordinary posting. Never delete historical journal evidence during a correction. | Year controls, repair suite and exact journal prefix comparison. |
| Respect explicit opening entries, otherwise carry the prior closing exactly once. Never include a future dated entry. | Reports regression and opening/cutoff mutants. |
| Never deduplicate legitimate equal payments by amount and date. Duplicate delivery of a posting command must have exactly one effect. | Receipt multiplicity and replay of each September action twice. |
| One company's activity cannot modify another's ledger. Never accept a stale workspace check or publish a private escalation to a client. | MCP, enquiry tests and second-company readback. |
| Treat attachments as evidence. Ask for missing proof, distinguish proposals and postings, and preserve private decisions after reopening. | Enquiry tests and fresh-session acceptance. |
| An unknown IBAN blocks verified payment coverage until a documented decision. Confirmed bank accounts require statements from opening. | Evidence tests, unknown-IBAN mutation and private november.py replay against both snapshots in OrbitaFactory/november-2032-v1. |
| Never treat an AI recommendation as permission to restore accounting data or deploy. | Approval refusal, rollback rehearsal and manual controls below. |

For each significant change describe the new rule, prohibited outcomes and expected journal effects. Add a focused regression and a fresh scenario using the new capability. Register its script in profile.json under private. Require evidence for both the success path and an ambiguous or failing path. The release operator must reject a changed feature with no corresponding scenario. A passing generic case alone cannot certify a new feature.

## Reproduction

Run from the repository root in a trusted checkout.

```sh
python -m pip install -r engineering/orbita/requirements.txt
python engineering/factory.py orbita verify
python engineering/factory.py orbita candidate
```

CI runs verify for matching changes. Candidate also runs the private corpus and the independent Codex sessions every time, including before deployment. Missing dependencies, absent vault, failed grading or an unavailable model stop the candidate. Preserve output and the SHA with the release record. No rerolling failed model answers to obtain a pass.

The pinned v1 archive lives at ~/Library/Application Support/OrbitaFactory/archive-v1.zip on the operator Mac. Verify its internal SHA-256 inventory against replay.py before use. Preserve each version immutably. Add a new version and manifest after independent review when evidence changes. Keep a separate restricted backup. Do not publish answers with blind inputs.

| Record | Provenance and limits |
|---|---|
| galactic.json | Reconstructed from the public Galactic Apple Factory story, 2026–31. Six annual projections and a balanced journal. No claim of parity with private playground entries or later activity. |
| napoli.json | Synthetic August 2032 handover, 23,992 lines. July and August are partial. |
| audit31, auditB | Historical blind exercises with reconstructed schedules, injected faults, separate keys and independent reports. Replay recomputes profits before and after correction. The second key includes the withheld service dates. |
| september | Frozen evidence and independently calculated per-document targets. Replay through native record_document, reopen storage, verify totals and reconcile. |
| exchange | Autonomous client dialogue and attachments. The two identical payments count separately. Distinguish a billed location from evidence of service use. |
| Monthly and specialist directories | Recovered supporting materials and prior agent work. Archived for inspection. Only assertions executed by replay.py are automated reference checks. |

## Operation and recovery

Run `python engineering/factory.py orbita monitor` for an immediate read-only probe. The scheduled workflow samples every 30 minutes, retaining reports for 30 days. Watch failing Actions runs. Public discovery and landing checks cannot certify authenticated posting or a ledger's correctness.

Use `python engineering/orbita/release.py` only for a requested production release. It reruns every gate before a human approves the current and previous SHA. Use the interactive prompt or pass `--mobile /path/to/details.json` with title, scope, passed and risks fields. The mobile page requires the designated Mparanza account. An explicit decision applies to one release for up to 24 hours. A later request supersedes the prior one. Leave the release process running. Receipts and the deployment log are under ~/.local/share/mparanza-release on the server. Agents must never supply that approval. Inspect the complete commit range, successful CI and secret scan, backup readiness, release scope and compatibility before approving. The script permits a fast-forward to the reviewed main SHA under the deployment lock, checks for active review jobs, records the release pair, restarts the service and probes it. Existing direct administrator access is outside this gate. No deploy keys are installed in Actions.

On failure stop releases. Keep the health artifact, UTC time, release pair, failing contract and sanitised logs. Compare with last known good. For a single compatible code commit run `python engineering/rollback.py orbita BAD_FULL_SHA`. Review the output patch including effects on schema and accounting behaviour. Apply only to a development checkout after review, commit a forward revert and run the same candidate and human release gate. For an outage preventing the preflight, stop and escalate to the operator. Never reset the server branch, replace a database or automatically reverse accounting entries.

For possible ledger damage freeze writes through the operator. Preserve the database, associated journal files and seeds consistently. Rehearse on an isolated copy, verify integrity, balances, source and payment links and all subsequent legitimate entries. Obtain separate explicit human approval identifying the affected workspace, snapshot, exact recovery operation and expected changes before touching accounting data. Reconcile again afterwards. The factory has no data-restore command.

Use `python engineering/factory.py orbita incident short_slug` for every escaped defect. Replace the failing placeholder with an anonymised minimal reproduction and verify failure before fixing. Record root cause, missing rule, test, mutation and approved release in the incident record. Example regressions are the carried inventory balance and equal bank settlements in tests/test_orbita_factory.py.

### Local fallback

The optional Mac fallback runs the public probes at login and every 30 minutes while the user is logged in. It uses a standalone copy of the monitor and profile, with no checkout dependency. It retains latency and response category locally under `~/Library/Application Support/OrbitaFactory/monitor/orbita/outputs/factory/orbita/health.jsonl` and requests a desktop notification on persistent failure. It cannot distinguish an offline Mac from an outage without confirmation from another network. Install with `python engineering/mac_monitor.py orbita`. To disable, use `launchctl bootout gui/$(id -u)/com.mparanza.orbita.public-health` and move the corresponding plist out of ~/Library/LaunchAgents. Reinstall to pick up revised probe definitions.

Current fresh tests cover the private enquiry lifecycle and rent recognition. The rent agent receives native register data and selects actions. The adapter passes these to Orbita, verifies both sides of each posting and checks the scheduled instalment is paid without inventing an invoice.

## Production accounting checks

The independent Mac agent com.mparanza.orbita.accounting-health uses Codex's registered Orbita connection, with an ephemeral read-only thread and no model turn. It checks the configured workspace identity before reading either company. It verifies the latest voucher against the journal, reads every page of accounts at the latest posting date, checks integer cents and opening plus net movement equals closing, and checks the three trial balance totals separately. Revision changes trigger a retry. No test entries, messages, session credentials, journal contents or customer amounts are written to the monitor log. This checks consistency, not the correctness of individual accounting judgments.

Install from a trusted checkout on a signed-in Mac. Supply the expected workspace email on stdin to `/usr/bin/python3 engineering/orbita/accounting_monitor.py setup`. In `~/Library/Application Support/OrbitaFactory/accounting`, run `/usr/bin/python3 -I accounting_monitor.py worker` and require `ok`. Install agent.plist as ~/Library/LaunchAgents/com.mparanza.orbita.accounting-health.plist with mode 600 and bootstrap it in the current GUI session. Inspect accounting.jsonl in the same Application Support directory. It records UTC time, outcome and duration on each attempt. Three failures, or a workspace mismatch, trigger a local notification. A logged-out, sleeping or offline Mac cannot provide continuous coverage. If the Codex executable moves or the workspace changes intentionally, unload the agent with launchctl bootout, move the plist aside and repeat setup after verification.

## Private archive and restore rehearsal

The backup covers the pinned synthetic archive, never live customer databases. Compile Vault.swift with swiftc to `~/Library/Application Support/OrbitaFactory/orbita-vault` and protect the executable with owner-only permissions. The helper creates a random 256-bit key in the local macOS login Keychain for the first backup and uses authenticated AES-GCM encryption. Keep that Keychain recoverable independently. Losing it can prevent recovery. Do not replace the helper or key as part of a routine restore.

Run `python engineering/orbita/backup.py backup` to validate the manifest, encrypt locally and place a content-addressed, owner-read-only copy under ~/.local/share/orbita-factory-backups on the configured SSH host myserver. The filename is the ciphertext digest. The backup never uploads the key. The script fetches the result, authenticates it, verifies every entry in memory and compares the complete restored bytes before recording backup-receipts.txt in Application Support. For another rehearsal use `python engineering/orbita/backup.py verify DIGEST`. This cannot overwrite the archive or production data. Server account administrators can delete this copy. It is not immutable storage.

## CI queue policy

Full snapshot checks use one concurrency group per workflow for pushes to main. Active checks finish. A newer pending snapshot replaces the previous pending snapshot. Each manual, scheduled or PR run has its own group. Preserve differential release checks, website diffs and secret scans for each commit. A cancelled check does not count as a pass. Confirm the candidate SHA before approving any production deployment.

### Specialist recovery

Run `python engineering/orbita/specialist_replay.py` at the repository root.
Set ORBITA_SPECIALIST_ARCHIVE to the private phase1-private.zip on another
machine. The candidate gate verifies its pinned SHA-256, copies only the
required fixtures into a disposable directory and runs the checked-in tests
against the current accounting modules. The archive includes the independently
pinned original archive-v1.zip. Keep both archives outside Git, product packages
and blind-session workspaces. Replays are deterministic regressions. They do
not establish fresh blind acceptance or authorise production changes.

## Portfolio mandate

Orbita supplies the standing Italian mandate in MCP initialization and get_agenda. It applies when the user assigns bookkeeping. It authorizes supported routine postings in the simulation only. The mandate guides the model. Workspace identity, role checks, revision checks and accounting invariants remain server controls. A standing instruction alone cannot prevent every model error.

- SQLite records new activity in the transaction that accepts each change. Rollbacks leave no event. The event stream starts on installation. The agenda also finds earlier outstanding source documents and client questions.
- get_agenda returns each company’s grouped outstanding documents, policies, correspondence and prioritised work. A reply or a due date brings a waiting item back unless prerequisites remain open. Acknowledgement advances a per-company cursor and leaves unfinished items visible.
- save_work_item records a complete version. Start with version zero and supply the last returned version on edits. Completion requires references, whose substance the accountant must verify. get_work_history retains outcomes. A recurring review or deadline advances one occurrence after completion. Use relative periods in recurring instructions because the original note is reused.
- Work is computed on request. Without an active session no AI runs, sends correspondence or performs a review. The default date is today unless overridden by a simulation clock or explicit agenda date.

For a trusted offline test run engineering/orbita/local_mcp.py with the path of a disposable simulation snapshot and its test member email as positional arguments over stdio. The operator selects the identity locally. Never expose this adapter as a network service. Use the authenticated endpoint for shared installations. Keep the agent in an empty directory with only the general mandate and the MCP connection. Keep expected results, fixtures and the verifier outside its workspace. Compare posted lines, unanswered enquiries, next dates and blocked tasks after reopening storage.

## Advisory priorities for the accountant

Run `python engineering/orbita/check_attention.py ROOT MEMBER` against a trusted local simulation after intake and on calendar changes. The legacy `needs_ai` field means a known trigger fired. Never use it as an exclusive dispatch gate. Continue regular professional reviews even with zero triggers. Treat errors as failed checks. The command does not launch Codex or consume events. Use the same root and member for the session. Online clients can read get_attention over authenticated MCP. No scheduler is installed by these commands.

Python evaluates each company independently. Unprocessed dated sources, client replies, open work ready to start, due follow-ups, blocked deadlines and unseen changes such as bank imports trigger attention. Acknowledging events cannot clear an undecided source. Internal posting and work events alone do not trigger another session. Escalations, previously questioned documents and waiting tasks remain in get_agenda. They provide context when other changes trigger attention. A waiting task needs a due date or a linked client enquiry for automatic resumption. The filter does not infer semantic connections or classify transactions.

get_attention returns the first six pending documents, up to 50 events per active company, relevant work, policies and a sample of outstanding questions. Fetch long sources with get_documents. Process subsequent pages and acknowledge only events examined. Use get_agenda for the full portfolio even when get_attention is empty. Recurring deadlines and reviews cannot be completed before the actual work date. Preview dates never change the server clock.

## Calculation maturity

Follow the [calculation register and verification procedure](calculations.md). A matching number cannot establish suitability or legal admissibility. Keep the scoped legal conclusion separate from maturity and re-evaluate it for each use. The retrospective engine assessment is available through get_engine_assessments.

## Fixed assets already in the journal

The acquisition and the creation of a card can occur at different times. The journal remains authoritative for booked amounts. A projection in a depreciation schedule does not establish that an expense has been posted.

- Use `fa_buy` only for a new purchase. Its line key identifies an external source. Supplying an existing journal serial is rejected.
- Use `fa_attach` for an existing acquisition. Read serials from `get_journal`. Supply the asset specification, date, evidence, rationale, allocations to purchase debits and allocations to both sides of every existing monthly depreciation charge through that date. Supply financing voucher references where applicable. Omit the optional command document ID for documents whose accounting decisions already exist. Each allocation is a positive amount in cents. Several purchase debits can form one asset and several cards can divide a debit.
- The engine validates the posted lines, account, sign, dates, available amount, absence of reversal and agreement with the specified monthly schedule. A mismatch requires investigation. A voucher consumed by the register is protected from ordinary reversal. Financing references describe historical evidence and do not create a funding schedule or establish eligibility.
- Use `fa_open` once for a fiscal opening supported by a prior closing voucher and existing cumulative depreciation vouchers by site and fund. It can follow current-year additions. Supply the last reconciled charge month and the remaining life at the beginning of that fiscal year. The register must preserve cards already created during the year.
- Neither attachment nor opening may append a journal line. Both change register metadata and advance the revision. A retry with the same event ID must have only one effect. Later `fa_charge` starts after the last accounted month. The current asset statement compares the accounts represented by active cards with signed ledger balances through the latest journal month. A zero difference alone cannot establish completeness of unrepresented accounts or timely depreciation.

Tests in `tests/test_orbita_asset_links.py` cover split and combined costs, a VAT invoice, limits, retries, reversals, partial register restoration and the next charge. The private `asset_replay.py` gate uses a disposable copy of the equipment grant checkpoint.

## Original document archive

In the company workspace choose **Archivio documenti**. Select or drop one or more files, verify the filing date and click **Carica**. The date defaults to the workspace clock. It does not establish invoice date or competence. A batch reports each file separately. Repeating the same bytes in one company returns the first original. Identical files in different companies remain separate.

For an existing local company run
```
python engineering/orbita/inbox.py ROOT OWNER_EMAIL COMPANY --watch
```
Omit `--watch` for a single sync. The first pass creates and prints the incoming folder. Put complete files there. The command checks every 30 seconds and leaves input files untouched. Year folders under the adjacent Archivio hold verified copies. Changed exports stop synchronisation. Keep the database and originals together in backups.

Both paths retain up to 10 MiB per file in workspace SQLite with an owner and company key, original filename, byte digest, source text and extraction state. The source text digest remains separate. Browser downloads use attachment mode and the ZIP includes all registered sources, with text copies for older text-only sources. Historical simulation fixtures outside the source table stay in their existing package.

Use search_archive across periods, get_documents by ID for extracted text and get_original for original bytes in chunks. Entries from record_document and execute_accounting carry links. Use link_document for other evidence. Neither import nor linking posts anything. PDF text extraction, UTF-8 text, XML and XLSX are supported. Images, scans, incomplete extraction and mail attachments can require manual inspection. No OCR or statutory preservation service is included. Before public rollout validate storage budgets, parser resource isolation and backup capacity with representative file sizes.

## Shared document readers

The canonical package is `plugins/_shared/vendor/modules/vera_documents`. Vera packages it through `scripts/plugin_vendor_modules.json`. Orbita uses the same source directly in development. Build a standalone copy with `python scripts/build_orbita_documents.py RUNTIME` and verify byte identity with the same command plus `--check`. Install the Orbita requirements in the selected environment. Neither product requires the other application.

Set `ORBITA_DOCUMENT_PYTHON` to an absolute Python executable to use a separate document environment. By default the worker uses the current Python and skips OCR. For the tested local scan path install `engineering/orbita/requirements-rapidocr.txt` alongside the document dependencies. Set `ORBITA_OCR=1` and `MP_DOCUMENT_OCR_BACKEND=rapidocr`. Vera's default OCR setup remains PaddleOCR. Its managed installation still belongs to Vera. OCR quality depends on the scan and language. Check the original before relying on uncertain values.

Parsing runs outside the write transaction. The worker uses a separate interpreter, temporary input directory, limited environment and a timeout. It is not a full OS sandbox. Before public deployment isolate file parsing, restrict outbound access and set CPU, memory and storage limits. Unsupported or unreadable files stay available for review. The single-file reader processes at most 25 PDF pages. Mixed PDFs with partial native text can require review. XLSX formulas and cached values are evidence, with no automatic recalculation. No mail attachment recursion. Existing archives are not reprocessed.

Use get_documents with document_ids for extraction_report. FatturaPA fields, duplicate candidates, confidence, fiscal fields and page coverage describe the evidence. Byte identity controls idempotent delivery. A matching invoice key or similar file name and size links candidates for inspection. The AI decides whether the transactions coincide. Ledger validation and posting remain in Orbita.

For Linux playground operation stage the Python 3.12 environment under the service user's `~/.local/share/OrbitaFactory/reader-1/env`. Install defusedxml, pdfplumber, PyMuPDF, Pillow and the RapidOCR requirements. Check dependencies and run a scan against the release worker before creating the adjacent `reader-1/ready` file. Its presence opts the service into this interpreter and RapidOCR unless overridden by explicit environment settings. Removing the marker restores interpreter selection for subsequent requests. The worker runs with Linux CPU, address-space and output-file ceilings. Recheck uploaded evidence after any extraction failure.
