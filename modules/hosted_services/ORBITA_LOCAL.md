# Orbita local simulator

Use synthetic copies only. No filing, SDI, fiscal certification or automated correction of pre-existing records is provided.

## State and recovery

Before opening an old copy, call `snapshot(root, destination)` from `modules.hosted_services.orbita_local` with a new private destination. The folder includes the SQLite backup, the exact galactic.json and a manifest of both SHA-256 values. Keep the backup immutable. Verify both hashes and make a fresh copy for use. To roll back, use the pre-upgrade snapshot with the old application. This discards subsequent work in that copy, so preserve newer events separately. Never combine snapshots or replace a live database.

The first connection adds workspace_events, xml_registry and xml_reviews. Older balances and ownership remain unchanged. The first successful write binds the seed hash, including mappings. Earlier identities, approvals and discarded IDs cannot be reconstructed. Inspect legacy source exceptions and confirm the seed before use. If the seed changes, restore its matching version. No automatic migration is provided.

## Commands

Use the project Python environment and a trusted local caller with file access. The caller supplies the actor's existing member email. This adapter does not authenticate a remote user. Keep it off the network.

```python
from modules.hosted_services.orbita_local import execute
result = execute(root, actor, {
    "workspace": 1, "revision": 3, "event_id": "bank-2023-item-14",
    "action": "pay",
    "data": {"invoice": "900000", "date": "2032-03-02", "value": 12200},
})
```

Reuse the same key and intent after an uncertain response. Workspace, membership and seed checks precede receipt lookup. Lookup precedes the stale revision check. Identical replay returns current state without applying another write. HTTP adds X-Orbita-Applied-Revision on replay. Object key order is ignored. Reuse with changed intent and stale unrelated writes yield 409. The browser retains revision checks. Automated callers must supply stable event IDs.

The original six-element seed defines a disposable simulator. A new synthetic seed can append a seventh object such as `{"retained":true,"company":"IT003","suppliers":{"1":"IT001"},"customers":{"1":"IT002"}}`. Do not edit a bound seed in place. Retained workspaces reject reset and exercise overrides, record commands locally and require matched tax identifiers for XML and explicit remittance instructions for splits. Lab state uses separate negative workspace IDs. Treat event records, source details and backups as private.

Use the authenticated GET /orbita/reconciliation/2032 for a read-only report or call `reconcile(seed[0], rows, metadata, 2032)`. Differences are signed cents. Close recomputes the report under the write lock. Ordinary unpaid invoices alone do not block. An exercise override requires exercise=true and a reason. Resolve inconsistent links before closing. Retained books require the underlying exceptions to be resolved. Reopening requires a reason. The 10,000-row ordinary cap remains, with room for correcting reversals.

## Supported inputs

- Bank import uses one account, 3205001. CSV accepts date, description, signed amount and an optional fourth transaction ID separated by semicolons. In the API pass parallel ids with lines. Unidentified identical rows require review. Conflicting bank IDs are rejected. Supplier batches require batch=true. For instructed splits provide instruction with reference and parts matching the proposed invoice/value pairs. Instructions come from the caller. No remittance is inferred.
- XML imports accept one uncompressed EUR TD01 or TD24 with immediate VAT at 4, 5, 10 or 22 percent, one summary per rate, up to 20 detail lines and one payment. The browser parses the raw file locally. Review and posting transmit structured fields including descriptions and tax IDs. A matching configured identity is not evidence of authenticity. Missing due dates are proposed for review. Relative terms use reference date plus days. Unsupported regimes and contradictory terms require manual review.
- Manual invoices round per line. XML assigns the difference of cumulative rounded tax within each rate to each line. Credits use the same offsets. Gross-only historical XML drafts must be reimported. Paid returns, asset credits and reverse-charge credits require a separate workflow. No automatic refund is generated.
- Scadenze shows balances at the cutoff and current residuals. The month filters due dates. Historical Galactic items without reliable links remain unverified. Training, calendar and account conventions remain specific to this simulator.

Local registration creates local_originals. Private SQLite snapshots then contain the original XML bytes.

## Original documents

From a trusted Mac session, read the operator-selected original file once.

```python
from pathlib import Path
from modules.hosted_services import orbita_local

source = orbita_local.register_xml(root, actor, Path(filename).read_bytes(), sale=False)
```

Use sale=True for an issued invoice. Supply the returned source as the
invoice command's xml object and select the corresponding party and accounts.
Use the detail or VAT summary lines in the original order. Use a unique
event_id for each operation and reuse it unchanged for retries. The local
adapter checks the original bytes again. The retained browser can use the
same registered workspace and checks the structured record. There is no
registration route. Never transfer the local database, original bytes or
snapshots to a server. An unregistered XML draft needs operator review and
reimport. Manual invoices remain available.

Registration assumes a trusted original selected by the operator. It does
not authenticate a supplier signature. Supported files are UTF-8 TD01 or
TD24 in EUR with immediate VAT at 4, 5, 10 or 22 percent and at most one
payment. Unsupported terms and special regimes require manual review.

## Statements and prior periods

When a statement with missing identifiers overlaps an earlier one, select
the previous row and record the supporting reference. In an import command,
resolutions maps the incoming zero-based row number as a string to an object
with pos (existing zero-based index), choice (same or distinct) and reference.
Use distinct only with evidence of separate transactions. Replaying an ID
with different details is refused. For retained splits, enter the remittance
reference and the intended invoice amounts before confirming.

After closing 2031, use the 2032 bank screen to import January 2033
statement rows. Match the December entry and close 2032 before entering
ordinary 2033 transactions. Reopen the linked payment year before detaching
its match. Review locked_exceptions in the reconciliation response, or call
orbita_books.locked_exceptions(history, rows, metadata) on a copy. Investigate
cash, statement and VAT differences against source evidence. Legacy opening
VAT without base details is marked unverified. No historical amounts, dates
or links are automatically repaired.

## Conflicting originals and earlier postings

Registration preserves both originals locally. Review groups documents by
seller, buyer, issue year and invoice number. Different declarations for the
same identity suspend XML posting and the affected year-end close, including
when a pre-upgrade voucher contains the conflicting version. Reconciliation
reports xml_conflict. A matching total alone cannot resolve the discrepancy.

1. Inspect `orbita_local.xml_cases(root, actor)` and compare the listed versions
   against the documents and supplier correspondence. Entries prefixed
   `legacy-` identify declarations without a registered original. Register the
   actual file before selecting that version.
2. If the selected document contradicts an existing entry, discard the
   incompatible draft or explicitly reverse the posted voucher first. Follow
   normal reopening and settlement rules. Keep the original rows.
3. Only after operator review, use the local adapter with the current revision,
   a fresh event ID and the full version list just reviewed. Record the
   supporting reference. The selected digest is the SHA-256 of the exact
   original bytes. Do not choose by file order.

```python
from hashlib import sha256

result = orbita_local.execute(root, actor, {
    "workspace": workspace, "revision": revision, "event_id": event_id,
    "action": "resolve_xml",
    "data": {"versions": case["versions"], "selected": sha256(chosen_bytes).hexdigest(),
             "reason": review_reference},
})
```

4. Verify xml_decisions and the listed vouchers. Post the selected version if
   a replacement is needed, then recheck VAT and reconciliation before close.
   A new contradictory version reopens review. No original is sent over HTTP.

For statements, case and whitespace differences only suggest candidates.
Review earlier lines of the same CSV as well. Changing an earlier decision
resets subsequent choices because the resulting row numbers can change.

## Correction and review after PR 1286

Compare preview and original before importing. Use a single physical line per movement, semicolon separators and optional IDs per row. Double embedded quotes in quoted fields. Correct malformed files before retrying the whole import.

Dates, string IDs and signed integer cents can be checked exactly. Similar transfers and conflicting documents require operator evidence. After unmatching, reverse an erroneous settlement before reassigning its statement. A replacement split waits until the reversal date. For direct matching, use a payment effective on or after that date. Review backdated credits that would redistribute VAT and enter the corrections in chronological order.

Reconcile manual entries with registered originals. Originals for other companies remain outside this company's close. After reversing a conflicting voucher, select the correct version and post it to clear pending review. Its effective date cannot precede the reversal. To deliberately omit a document, use resolve_xml with exclude=true and a reason after reversing outstanding vouchers. Preserve the original document date.

To correct a locked year, request reopen for the latest closed year with a reason. Later journals must be neutralized by same-day reversals. If their actual effective dates differ, retain the lock and escalate for review. Never invent reversal dates. For credits on older invoices use an open posting date. Use the linked release command for accruals and deferrals. Required releases and reversals can exceed the ordinary 10,000-row limit.

## Recovery after PR 1287

- If a statement was reassigned too early, unmatch the replacement. Reverse its erroneous posting on the actual cancellation date. Reverse the original before reapplying the statement. If the evidence does not support those dates, leave the discrepancy open for review.
- Supplier codes mapped to the same VAT ID share one document number per year in this company. Use the selected XML replacement after reversal, including when the local supplier code changes. A manual duplicate cannot bypass review. For legacy overlaps inspect the voucher references before correcting or reopening. No history is rewritten.
- If an earlier credit would change VAT rounding, cancel the later credit on its original date only when that cancellation is supported and the period is open. Enter both credits chronologically with their original numbers. Reentry requires the same invoice, line, original date, number and taxable base. The replacement records the cancelled voucher IDs. A later effective cancellation or locked period still requires review.

## Credit cancellation dates

A credit can inherit a rounding cent from earlier credits on its invoice line.
Cancelling the earlier credit while the later one remains effective can change
the VAT due for that interval. Verify the actual cancellation dates against
the originals. If supported by evidence, cancel the later credit first and
use the same or a later effective date for the earlier cancellation.
A saved credit_vat_interval exception identifies the surviving voucher, line
and first affected date. The difference is recorded tax magnitude less expected
tax magnitude in cents. Preserve the snapshot and refer these books for manual
review before close. Never change dates just to pass the check.

Manual bank matches within a year that skip at least one calendar month require a reason (up to 500 characters). Reconciliation lists both dates and the interim difference as bank_timing. Unexplained legacy matches block ordinary close. Verify the source, unlink and rematch with evidence or correct the posting. Unlinking clears the reason.

## Shared bank reconciliation

Orbita uses the shared allocation ledger for split payments. A statement line must
be fully allocated. An invoice may retain a balance. Orbita checks the party,
posting date, reversals and payment instructions before recording the entry.

The source checkout resolves the calculation modules through modules/recon_core.
For a standalone distribution run the following from the repository root with
the project environment active. Use the staging directory as the destination.

    python scripts/build_orbita_reconciliation.py /path/to/staging
    python scripts/build_orbita_reconciliation.py /path/to/staging --check

Edit money.py, relationships.py and serialization.py in
plugins/_shared/vendor/modules/vera_assurance. Rebuild both distributions after
a change. The installed products require no access to each other.

## Electronic invoices and open items

Use scripts/build_orbita_trade.py STAGING to package the purchase checks,
FPR12 writer, verified XSD bundle, document matching and payment controls.
Run it again with --check to compare the delivered files against source. The
runtime requires defusedxml for intake and lxml for the offline writer. Both
are project dependencies. The checkout imports directly from the invoice and
open-item components through modules.trade. Never maintain generated copies.

The trusted local API register_trade(root, actor, original, buyer, mode)
checks an ordinary incoming XML, verifies the intended buyer and retains the
original with its digest. The caller supplies the buyer from the company file.
Use match_trade(items, payment) to see every compatible candidate, then check
the supplier's instructions. modules.trade.ledger.payment accepts explicit
positive portions in cents against signed balances of a single EUR party.
It returns residuals without modifying the caller's register. The Napoli
extension posts them inside the existing workspace transaction.

Use modules.trade.ledger.prepare_xml(invoice, route, mode) for an offline XML
draft. It validates supplied fields and arithmetic. This API does not send
anything to SdI or establish the tax treatment.

## Retained company ledgers

The trusted local API uses the same revision, event ID and SQLite transaction as
the existing books. A retained seed must include a validated ledger configuration
with name, first_year, result, banks and controls. The public playground does
not expose these commands. Keep each company's source documents with its
workspace. Do not install regression fixtures or answer keys in an AI runtime.

| Module | Scope | Output |
| --- | --- | --- |
| orbita_history | Import closed years and settle carried items | Annual carry and settlements |
| orbita_continuity | Maintain accounts, cases, journal entries and links | Versioned metadata and posted rows |
| orbita_imu | Property register, rates, assessment and payments | statement(books, city, year) |
| orbita_assets | Recognition, plans, depreciation, disposal and revisions | statement(books) |
| orbita_stock | Invoices, rebates, weighted cost and period close | statement(books, period) |
| orbita_bank | Statements, matching, returns and bank postings | statement(books, rows) |
| orbita_trade | Validated domestic XML and linked cash settlement | trade and outstanding registers |

Use orbita_local.execute with the existing workspace, revision and a stable
event_id. Re-read the current revision before a new command. A rejected command
must leave balances, allocations and revision unchanged. Do not edit metadata
directly. See engineering/orbita/specialists/tests_trade.py for a worked flow.

For standalone distribution run both scripts/build_orbita_reconciliation.py
and scripts/build_orbita_trade.py with the destination directory. Append --check
to each command to verify the installed sources. The shared code lives in the
Vera assurance, invoice-xml and open-item-reconciliation source trees. The
assembled libraries do not require a running Vera service or plugin.

## Company tools

For a new private simulator, choose an unused directory. The local caller and MCP use the same accounting tools. Remote clients must authenticate and confirm the workspace on writes.

```python
from pathlib import Path
from modules.hosted_services.orbita_local import initialize, call

root = Path("atlas-simulation")
owner = "studio@example.invalid"
initialize(root, owner)

def atlas(tool, **data):
    return call(root, owner, tool, dict(company="atlas", **data))

atlas("create_company", name="Atlas Textile", first_year=2045,
      fiscal_start_month=7, banks={"CASH": "Bank"}, result="PROFIT")
atlas("manage_account", revision=0, event_id="create-1", code="EXP",
      category="CE", name="Packaging", reason="New expense")
atlas("add_document", document_id="a1", date="2045-10-01",
      title="Receipt", content="Packaging paid by bank, EUR 2.00")
atlas("record_document", document_id="a1", revision=1, action="post",
      reason="Receipt confirms payment",
      lines=[dict(account="EXP", cents=200), dict(account="CASH", cents=-200)])
print(atlas("get_documents", period="2045-10"))
```

The year identifies the start of a twelve-month exercise. In this example the first exercise ends in June 2046. Close each exercise before posting into the next. Use calendar months for documents. Supply specialist account mappings and counterparties at creation when needed.

Use `list_companies` for revisions and `get_accounting_help` for action parameters. Send structured operations through `execute_accounting`. Read back journals, statements and events before proceeding. Keep a stable document ID for each text or XML source. A question retains its history when answered by a subsequent decision using the returned version. The original September materials remain a historical simulation.

For these workspaces `snapshot` copies the database and any installed simulation templates. Check the database hash and every file in the manifest's `templates` mapping before restoring to a fresh directory. A workspace created without templates needs only its database.

## Evidence and collections

An administrator defines recurring evidence requirements once per company with
`define_evidence`. Set `effective` to the first day of a month. Assign each
collection channel to `payment` and other required records to `operations`.
Include all channels on which the customer might have paid. Existing companies
retain their prior annual closing rules until configured. An unconfigured
company cannot pass an evidence review or produce a reminder draft.

1. Retain originals with `add_document`. The administrator attests the inclusive
   dates and stream of each source with `cover_document`. Use the dates actually
   covered, including days without transactions. A transaction date alone cannot
   establish coverage. Withdraw incorrect coverage with `withdraw_coverage`, give
   a reason, and supply a corrected source under a new ID.
2. Call `check_evidence` with company and YYYY-MM period. Reconcile the source
   contents, ledger, open items and unidentified receipts. Ask for missing
   records via `update_enquiry`. Record a reasoned `review_evidence` conclusion
   of `unresolved` or `verified` using the current fingerprint for the scope.
   Review payments first and then all evidence. Changed monthly rows or new
   source documents invalidate prior verification. Coverage is declared by the
   administrator. Reconciliation is an accountant's attestation. Neither proves
   the authenticity of the source.
3. For credit sales, use `register_receivable` as administrator to bind the
   posted source, due date, account and original cents. Supply the journal
   open-item ID in `item_id` on shared accounts. A dedicated account is also
   supported when used exclusively for one invoice and its settlements.
4. Call `prepare_reminder` with the source ID and ISO `as_of` date. It checks the
   residual and requires payment verification for each calendar month from
   issue through the cutoff month, including the full cutoff month. Use a fresh
   decision after new evidence. No email is sent. Read historical decisions
   with `get_evidence_history`.
5. Monthly readiness is a review status. It leaves posting open for corrections.
   Annual close enforces verified monthly evidence from the configured start
   date. Inventory gaps can block closing while allowing collections.

The private October 2032 exercise is archived in OrbitaFactory/october-2032-v1.
Run its grade.py against the two retained checkpoints with assertions enabled.
Keep that folder separate from future blind accountant workspaces.

## Banking relationships

`add_document` returns candidate IBANs from text and XML. Orbita normalises
case, spaces and hyphens, using recognised country lengths. These are clues for
review. The scanner accepts fictional check digits. It does not verify ownership
or authorise transfers. Supply extracted text for scans and PDFs.

Use `get_bank_relationships` after importing documents and before closing.
Orbita also examines older originals, incoming client replies and their text
attachments. A reply can flag a possible relationship from the earliest linked
entry. A dated original is required to confirm it. Each candidate has a
fingerprint and source references. An unidentified IBAN blocks verification,
reminder drafts and annual closing for the affected months, even when every
configured statement is present. A partial IBAN alone cannot identify an account.

Use `resolve_bank_relationship` with the company's current revision, stable
event_id, candidate fingerprint, IBAN, document_id and reason.

* For a documented third party choose `external`. Another occurrence in new
  evidence reopens the question.
* For a company account choose `confirm` and supply code, name and the ISO
  opening date. Orbita adds the account to the balance sheet and bank register
  together. An existing bank or matching dedicated balance sheet account can
  be linked. The accountant must check ownership against the agreement.
* Retain and import the statement from opening. For a new bank the first
  import must begin on the opening date. Attest coverage using `cover_document`
  with the bank code as stream and a statement mentioning its IBAN. The
  existing administrator role is required for coverage attestation.
  Match the payments and refresh the evidence reviews.

Read `reconsider` in the relationship register or evidence history. It lists
stale reviews and withdrawn reminder drafts. Historical receipts retain their
original contents. Recheck the source records before making a fresh decision.
A backdated confirmation can invalidate an earlier review without reopening a
closed year or changing any journal entries.
