# Engineering Factory

The shared entry point is `python engineering/factory.py PRODUCT ACTION` from the repository root. Orbita is the first registered product. Python 3.12, a clean virtual environment and the product requirements are expected.

| Action | Purpose |
|---|---|
| verify | Run every declared regression suite then apply the product's mutation plan in separate processes. |
| candidate | Require a clean commit. Repeat verification, run every private replay and fresh-agent acceptance script, probe production and recheck the commit. No publication. |
| monitor | Check public response contracts, retry transient failures, retain timestamped outcomes and latency under outputs/factory. |
| incident SLUG | Generate a failing regression test. Use synthetic data, demonstrate the defect on the affected version, implement the fix, then add a mutation for the missed rule. |

To onboard Vera, Clara or Lucia, add a lowercase product directory with profile.json, requirements and a specification. Set suite to required test globs including tests/test_PRODUCT_incident_*.py, mutations to the module directory, invariant test file and fault plan, private to an ordered list of Python checks, and checks to public endpoints plus HTML fragments or expected top-level JSON values. Include tests/test_engineering_factory.py. Use an isolated product-specific adapter for release. Never run untrusted branch code against private data, accounts or deployment credentials.

A fault plan row contains a relative module path, an exact original fragment, replacement and the test expected to detect it. One exact occurrence is required. A missing check, import failure, timeout or surviving mutant blocks release. Only an assertion failure reported for the selected test counts as a detection. The normal suite must pass first.

Private checks run on a trusted operator machine with a signed-in Codex CLI. Fresh sessions use a new temporary working directory, read-only sandbox, disabled shell, no user configuration and a structured result. Feed only synthetic evidence. Keep grading and expectations outside the prompt. The runner controls the tools and persists actions in disposable books. Never put the vault, model credentials or client data on a public runner.
