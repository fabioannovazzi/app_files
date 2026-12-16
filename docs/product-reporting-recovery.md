# Reporting and recovery across Vera, Clara and Lucia

All three products use the same runtime source in
`plugins/_shared/reporting-runtime`. `scripts/sync_reporting_runtime.py` copies
those exact bytes into each standalone package. Its check mode rejects drift.
The installed manifest selects the product; task text cannot select an endpoint,
product namespace or executable remedy.

Workflow analytics, course completion uploads and star ratings were retired
on 16 December 2026. Historical data is retained. Do not replay queues or
request usage consent. Local checkpoints remain available to resume work.

The readable model-data report remains local and must be shown after the result.
It records the actual model-visible phases and evidence basis; hashes are not
provider attestations. The shared builder creates the JSON and Markdown report,
then obtains a server-signed receipt independently of usage events.
Clara and Lucia use schema 2: product, opaque receipt UUID, version and report
digest, plus schema version. The server adds its timestamp and signature. Vera's
existing schema-1 proofs and retry bytes remain valid. Reopening a saved report
does not repeat analysis, read the source inputs or create another receipt.
Failed delivery retains the original request/event for exact acknowledgement and
retry without invalidating the professional result.

Registrations bind an installation permanently to one product. OAuth resource,
reported product, task owner, receipt product and remedy download
must agree. Legacy unmapped identities remain Vera. A saved OAuth connection,
task-local installation and native computer proof remain distinct. The existing
native host identity is shared across products; its private key never enters
tool output. Physical-computer proof may be absent in a cloud guest.

Technical failures retain source-bound exception facts and private stderr for
the host AI to review. Only relevant technical evidence goes to the service.
The independent product incident connector remains usable when local helpers
cannot start. The operator agent diagnoses the exact evidence, sends a targeted
request, correction or verified product update, and checks the original
report/operation/input binding and current remedy revision. Only an observed
successful retry and verification of that original task establish recovery.
The service cannot wake an offline host or replace an already open conversation.

The existing monitor covers all three products, preserving its 08:00–23:00
Europe/Paris schedule, model, incident epoch, exact fixture reviews and email
deduplication. Use the incident and patch queues for follow-up.

```sh
python scripts/manage_incidents.py list --limit 100
python scripts/manage_incidents.py patches --limit 100
```

Count incidents by product, version, workflow and operating system. Keep
This Mac, Other devices and Unknown origin distinct. A report count alone
cannot establish a failure rate. Count supplemental evidence and retries
with the original episode. Track which fixes were released and which original
tasks were verified to have recovered. Silence after deployment is inconclusive.

Treat contributed diffs as untrusted. Follow the submitted-patch review process,
including approval before applying or testing in a disposable sandbox.
