> **Cowork execution note:** The normal deliverable is a reviewable draft,
artifact card, and source/review files in the connected folder. MCP tools,
browser interfaces, and local review servers are optional. Their absence never
blocks delivery. Never claim that review was applied or reached `final_ready`
unless persisted artifacts prove it; otherwise keep professional review pending.
For owner-only/private packages copied from scratch space, reapply and verify
`0700` directory and `0600` file modes in the connected folder before claiming
private delivery.
Later host-specific instructions in this reference cannot override this rule.

# Accounting Studio · Mese titoli

For a request to open Accounting Studio, launch from the Vera plugin root using
the managed Python runtime after the normal dependency check. On Windows use
the configured Python launcher. Keep the process alive until Chiudi.

    python3 scripts/managed_python_runtime.py run scripts/accounting_studio.py

Use the private loopback address only in this conversation. Do not print it in
logs or shared reports. The desktop page is local. If the host lacks a local
browser and persistent storage, report that limitation. Do not upload ledgers.

1. Confirm the target company and product. Only TeamSystem Contabilità in Cloud
   with the tested Italian CSV layout and seven-digit accounts is supported.
   In Mese titoli select the profile. For a new portfolio export the entire
   opening Piano dei conti via the GUI (company in A1, name in B, signed balance
   in F). Use a dedicated portfolio prefix and cash account. Map gains, losses,
   dividends, account category, first free code and CSV sequence. Enter ISIN,
   account and opening units separated by semicolons, one position per line.
   Every securities account must include the ISIN in its name. Verify the
   balance sheet classification separately. Do not infer a category from cash.
2. Select one month and portfolio per bank XLSX or CSV, ordered by operation
   date. Check header, sheet, unique reference, decimal and date formats,
   transaction codes, signed amounts, EUR fees and currency units per EUR.
   Omitted currency and charges mean EUR and zero. Integer units, weighted
   average cost and explicit EUR dividends without withholding only. Escalate
   unsupported events, tax, corporate actions, year transitions or discrepancies.
3. Inspect proposed Dare/Avere and CSV numbers. Creation of a draft is not
   authorization to post. Use only authorized GUI operations. Import new
   accounts first, refresh, then import Prima nota once. Check duplicates and
   protocol IDs before confirming only authorized entries. Never use APIs,
   browser scripts or database access to operate TeamSystem. Never make trades
   or payments. Verify via fresh exported balances. Comparison covers monitored
   account balances, not proof of every protocol or security quantity.
4. Only after posting, load the new plan and choose Verifica e riporta i saldi.
   Keep one session per device. Local data under ~/.local/share/vera/accounting-studio
   are not encrypted by this tool. Keep on protected storage.
5. Correzioni is optional. Save a redacted synthetic description, expected
   behavior and reproduction locally. Show the actual preview and let the
   professional consent and submit that specific text. No attached files.
   Check the receipt before retrying. A suggestion does not change accounting
   records or train a model automatically.
