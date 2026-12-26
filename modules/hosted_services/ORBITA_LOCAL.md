# Orbita local simulator

Use synthetic copies only. No filing, SDI, fiscal certification or automated correction of pre-existing records is provided.

## State and recovery

Before opening an old copy, call `snapshot(root, destination)` from `modules.hosted_services.orbita_local` with a new private destination. The folder includes the SQLite backup, the exact galactic.json and a manifest of both SHA-256 values. Keep the backup immutable. Verify both hashes and make a fresh copy for use. To roll back, use the pre-upgrade snapshot with the old application. This discards subsequent work in that copy, so preserve newer events separately. Never combine snapshots or replace a live database.

The first connection adds workspace_events. Older balances and ownership remain unchanged. The first successful write binds the seed hash, including mappings. Earlier identities, approvals and discarded IDs cannot be reconstructed. Inspect legacy source exceptions and confirm the seed before use. If the seed changes, restore its matching version. No automatic migration is provided.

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
