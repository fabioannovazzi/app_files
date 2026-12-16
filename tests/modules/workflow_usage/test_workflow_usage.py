"""Task identity, delivery, outcome, receipt and satisfaction acceptance."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from modules.operational_incidents import api
from modules.operational_incidents.contracts import Credentials, DeviceCredentials
from modules.operational_incidents.store import IncidentNotFound, IncidentStore
from modules.run_receipts import api as receipt_api
from modules.run_receipts.signing import RunReceiptSigner
from modules.run_receipts.store import RunReceiptStore
from modules.workflow_usage.contracts import WorkflowEvent
from modules.workflow_usage.reporting import render_html, summarize
from modules.workflow_usage.repository import WorkflowConflict
from tests.modules.operational_incidents.support import browser_headers
from tests.plugins.test_vera_customer_folder_ledger import (
    archive_core,
    archive_script_imports,
    client_case,
)
from tests.plugins.test_vera_selective_reporting import _evidence, _finish, _start


def event(run_id, sequence=1, kind="started", **fields):
    defaults = (
        {"pipeline": "journal-sampling", "host": "codex", "sample_kind": "user"}
        if kind == "started"
        else {}
    )
    return WorkflowEvent(
        event_id=uuid4(),
        run_id=run_id,
        sequence=sequence,
        kind=kind,
        occurred_at="2026-10-17T12:00:00Z",
        product_version="0.1.400",
        **(defaults | fields),
    )


@pytest.fixture
def setup(tmp_path, monkeypatch):
    store = IncidentStore(tmp_path / "incidents.sqlite3")
    credentials = Credentials(installation_id=uuid4(), installation_key=uuid4().hex)
    store.register(credentials)
    receipt_store = RunReceiptStore(sqlite_path=tmp_path / "receipts.sqlite3")
    signer = RunReceiptSigner(private_key=Ed25519PrivateKey.generate())
    app = FastAPI()
    app.include_router(api.router)
    app.include_router(receipt_api.api_router)
    app.dependency_overrides[api.get_incident_store] = lambda: store
    app.dependency_overrides[receipt_api.get_run_receipt_store] = lambda: receipt_store
    app.dependency_overrides[receipt_api.get_run_receipt_signer] = lambda: signer
    monkeypatch.setattr(api, "get_run_receipt_store", lambda: receipt_store)
    monkeypatch.setattr(api, "get_run_receipt_signer", lambda: signer)
    monkeypatch.setattr(api, "_admit", lambda source: None)
    return store, credentials, TestClient(app)


def test_complete_task_receipt_feedback_and_operator_metrics(setup):
    store, owner, client = setup
    run_id = uuid4()
    store.workflow_record(owner, event(run_id))
    store.workflow_record(owner, event(run_id, 2, "completed"))
    proof = {
        "receipt_id": str(uuid4()),
        "report_sha256": "a" * 64,
        "plugin_version": "0.1.400",
        "schema_version": 1,
    }
    stamped = client.post("/api/vera/run-receipts", json=proof)
    linked = store.workflow_record(
        owner,
        event(
            run_id,
            3,
            "receipt",
            receipt_id=proof["receipt_id"],
            receipt_version=proof["plugin_version"],
            report_sha256=proof["report_sha256"],
        ),
    )
    store.workflow_record(owner, event(run_id, 4, "feedback_prompted"))
    store.workflow_record(
        owner,
        event(
            run_id,
            5,
            "feedback",
            stars=2,
            comment="Il risultato non spiega gli scostamenti.",
            feedback_source="user_chat",
        ),
    )

    report = summarize(store.workflow_overview())

    assert stamped.status_code == 201
    assert linked["reporting"]["model_data_receipt"] == "linked"
    assert linked["reporting"]["model_data_report_scope"] == "archive_run"
    assert report["totals"]["completed"] == 1
    assert report["totals"]["receipt_linked_runs"] == 1
    assert report["totals"]["stars"] == {"1": 0, "2": 1, "3": 0, "4": 0, "5": 0}
    assert report["totals"]["response_rate_of_terminal_runs"] == 1
    assert report["review_candidates"][0]["reasons"] == ["low_rating", "user_comment"]
    assert "feedback_key" not in json.dumps(report)
    assert "installation_key" not in json.dumps(report)
    assert len(store.workflow_inspect(str(run_id))["events"]) == 5


def test_cowork_completion_exposes_missing_host_link_and_archive_report_scope(setup):
    store, owner, client = setup
    run_id = uuid4()
    store.workflow_record(owner, event(run_id, host="cowork", sample_kind="agent_test"))

    reply = store.workflow_record(owner, event(run_id, 2, "completed"))

    assert reply["reporting"]["computer_link"] == "unlinked"
    assert reply["reporting"]["computer_id"] is None
    assert reply["reporting"]["model_data_receipt"] == "archive_managed"
    assert reply["reporting"]["model_data_report_scope"] == "archive_run"
    assert len(reply["reporting"]["next_steps"]) == 2
    assert store.workflow_status(owner, str(run_id))["state"] == "completed"
    assert summarize(store.workflow_overview())["included_user_runs"] == 0


@pytest.mark.parametrize(
    "pipeline",
    [
        "quesito-legale-fiscale",
        "presenza-digitale-studio",
        "new-client",
        "bilancio-oic",
    ],
)
def test_excluded_vera_task_needs_no_privacy_receipt_or_monitoring_alert(
    setup, pipeline
):
    store, owner, client = setup
    run_id = uuid4()
    store.workflow_record(owner, event(run_id, pipeline=pipeline))

    response = store.workflow_record(owner, event(run_id, 2, "completed"))

    assert response["reporting"]["model_data_receipt"] == "not_applicable"
    assert response["reporting"]["model_data_report_scope"] == "not_applicable"
    assert response["reporting"]["model_data_report_eligible"] is False
    assert len(response["reporting"]["next_steps"]) == 1
    assert summarize(store.workflow_overview())["review_candidates"] == []


def test_native_binding_updates_same_cowork_run_status_without_event_replay(setup):
    store, owner, client = setup
    run_id = uuid4()
    device = DeviceCredentials(
        device_id=uuid4(), device_key=uuid4().hex, native_app="cowork"
    )
    store.workflow_record(owner, event(run_id, host="cowork", sample_kind="agent_test"))
    store.workflow_record(owner, event(run_id, 2, "completed"))
    store.register(owner, device)

    status = store.workflow_status(owner, str(run_id))

    assert status["installation_id"] == str(owner.installation_id)
    assert status["run_id"] == str(run_id)
    assert status["sequence"] == 2
    assert status["reporting"]["computer_link"] == "verified"
    assert status["reporting"]["computer_id"] == str(device.device_id)
    assert status["reporting"]["model_data_receipt"] == "archive_managed"
    assert status["reporting"]["model_data_report_scope"] == "archive_run"
    assert len(status["reporting"]["next_steps"]) == 1
    assert device.device_key not in json.dumps(status)
    assert owner.installation_key not in json.dumps(status)


@pytest.mark.parametrize("outcome", ["completed", "failed", "cancelled"])
def test_vera_task_status_does_not_infer_missing_archive_receipt(setup, outcome):
    store, owner, _ = setup
    run_id = uuid4()
    device = DeviceCredentials(
        device_id=uuid4(), device_key=uuid4().hex, native_app="codex"
    )
    store.register(owner, device)
    store.workflow_record(owner, event(run_id, pipeline="journal-bank-reconciliation"))
    store.workflow_record(owner, event(run_id, 2, outcome))

    status = store.workflow_status(owner, str(run_id))

    assert status["state"] == outcome
    assert status["receipts"] == []
    assert status["reporting"]["model_data_receipt"] == "archive_managed"
    assert status["reporting"]["model_data_report_scope"] == "archive_run"
    assert status["reporting"]["model_data_report_eligible"] is True
    assert status["reporting"]["next_steps"] == [
        "Studio Archive owns automatic report generation and receipt delivery "
        "for every selected Archive run, including full exposure, zero local remainder "
        "or incomplete measurements. Inspect that run's saved report and receipt "
        "when verification is needed. This task status does not establish whether "
        "an Archive report or receipt exists. No separate usage-task receipt link "
        "is required; do not rerun work or manufacture evidence."
    ]


@pytest.mark.parametrize(
    ("product", "pipeline"),
    [("clara", "business-planning"), ("lucia", "quesito-legale-fiscale")],
)
def test_other_products_still_report_missing_task_receipt(setup, product, pipeline):
    store, _, _ = setup
    owner = Credentials(installation_id=uuid4(), installation_key=uuid4().hex)
    device = DeviceCredentials(
        device_id=uuid4(), device_key=uuid4().hex, native_app="codex"
    )
    run_id = uuid4()
    store.register(owner, device, product=product)
    store.workflow_record(owner, event(run_id, product=product, pipeline=pipeline))
    store.workflow_record(owner, event(run_id, 2, "completed", product=product))

    status = store.workflow_status(owner, str(run_id))

    assert status["reporting"]["model_data_receipt"] == "missing"
    assert status["reporting"]["model_data_report_scope"] == "usage_task"
    assert status["reporting"]["model_data_report_eligible"] is True
    assert len(status["reporting"]["next_steps"]) == 1
    assert "link it to this same run" in status["reporting"]["next_steps"][0]


def test_duplicate_event_ack_refreshes_link_without_changing_acknowledged_bytes(setup):
    store, owner, client = setup
    start = event(uuid4(), host="cowork", sample_kind="agent_test")
    original = store.workflow_record(owner, start)
    device = DeviceCredentials(
        device_id=uuid4(), device_key=uuid4().hex, native_app="cowork"
    )
    store.register(owner, device)

    replay = store.workflow_record(owner, start)

    assert replay["event_id"] == original["event_id"]
    assert replay["payload_sha256"] == original["payload_sha256"]
    assert replay["reporting"]["computer_id"] == str(device.device_id)
    assert store.workflow_status(owner, str(start.run_id))["sequence"] == 1


def test_silence_is_unknown_unrated_and_tests_are_excluded(setup):
    store, owner, _ = setup
    actual = uuid4()
    synthetic = uuid4()
    store.workflow_record(owner, event(actual))
    store.workflow_record(owner, event(synthetic, sample_kind="synthetic"))
    store.workflow_record(owner, event(synthetic, 2, "completed"))
    store.workflow_record(
        owner,
        event(synthetic, 3, "feedback", stars=5, feedback_source="synthetic_test"),
    )

    report = summarize(store.workflow_overview())

    assert report["totals"]["runs"] == 1
    assert report["totals"]["outcome_unknown"] == 1
    assert report["totals"]["failed"] == 0
    assert report["totals"]["average_stars"] is None
    assert report["excluded_test_runs"] == 1
    assert report["review_candidates"] == []


def test_retry_is_idempotent_conflicting_bytes_or_sequence_are_rejected(setup):
    store, owner, _ = setup
    item = event(uuid4())
    first = store.workflow_record(owner, item)

    retry = store.workflow_record(owner, item)

    assert retry["duplicate"] is True
    assert retry["event_id"] == first["event_id"]
    with pytest.raises(WorkflowConflict):
        store.workflow_record(owner, item.model_copy(update={"host": "cowork"}))
    with pytest.raises(WorkflowConflict):
        store.workflow_record(owner, event(item.run_id, 3, "completed"))
    assert len(store.workflow_inspect(str(item.run_id))["events"]) == 1


@pytest.mark.parametrize("terminal", ["failed", "cancelled"])
def test_resume_preserves_original_task_and_failure_history(setup, terminal):
    store, owner, _ = setup
    run = uuid4()
    store.workflow_record(owner, event(run))
    store.workflow_record(owner, event(run, 2, terminal))
    store.workflow_record(owner, event(run, 3, "resumed"))
    store.workflow_record(owner, event(run, 4, "completed"))

    report = summarize(store.workflow_overview())

    assert report["totals"]["runs"] == 1
    assert report["totals"]["completed"] == 1
    assert report["totals"]["observed_failed_attempts"] == int(terminal == "failed")
    assert store.workflow_inspect(str(run))["run"]["resume_count"] == 1


@pytest.mark.parametrize(
    "fields",
    [
        {"pipeline": "studio-archive"},
        {"sample_kind": "probably_user"},
        {"host": "Fabio Mac"},
    ],
)
def test_invalid_or_infrastructure_start_is_not_counted(fields):
    with pytest.raises(ValidationError):
        event(uuid4(), **fields)


@pytest.mark.parametrize("stars", [0, 6, True, "5"])
def test_rating_is_an_actual_integer_in_standard_range(stars):
    with pytest.raises(ValidationError):
        event(uuid4(), 3, "feedback", stars=stars, feedback_source="user_chat")


def test_unrecognized_case_fields_and_feedback_on_running_task_are_rejected(setup):
    store, owner, client = setup
    run = uuid4()
    item = event(run).model_dump(mode="json")
    item["prompt"] = "must never enter the registry"
    response = client.post(
        "/api/operational-incidents/workflow-record",
        json={"credentials": owner.model_dump(mode="json"), "event": item},
    )
    assert response.status_code == 410
    assert "must never" not in response.text
    store.workflow_record(owner, event(run))
    with pytest.raises(WorkflowConflict):
        store.workflow_record(
            owner, event(run, 2, "feedback", stars=4, feedback_source="user_chat")
        )


def test_another_installation_cannot_read_or_finish_a_task(setup):
    store, owner, _ = setup
    run = uuid4()
    store.workflow_record(owner, event(run))
    other = Credentials(installation_id=uuid4(), installation_key=uuid4().hex)
    store.register(other)
    with pytest.raises(IncidentNotFound):
        store.workflow_status(other, str(run))
    with pytest.raises(IncidentNotFound):
        store.workflow_record(other, event(run, 2, "completed"))


def test_browser_cannot_create_usage_records(setup):
    store, _, client = setup
    run = uuid4()
    response = client.post(
        "/api/vera/incident-recovery/workflow-record",
        headers=browser_headers(store),
        json={
            "event": event(run, pipeline="quesito-legale-fiscale").model_dump(
                mode="json", exclude_none=True
            )
        },
    )
    assert response.status_code == 404
    assert store.workflow_overview()["total"] == 0


def test_saved_connector_stamps_exact_pending_receipt_and_links_original_run(setup):
    store, owner, client = setup
    run_id = uuid4()
    store.workflow_record(owner, event(run_id, host="cowork", sample_kind="agent_test"))
    headers = browser_headers(store)
    proof = {
        "receipt_id": str(uuid4()),
        "report_sha256": "b" * 64,
        "plugin_version": "0.1.400",
        "schema_version": 1,
    }
    payload = {
        "credentials": owner.model_dump(mode="json"),
        "run_id": str(run_id),
        "receipt_request": proof,
    }

    first = client.post(
        "/api/vera/incident-recovery/workflow-stamp", json=payload, headers=headers
    )
    retry = client.post(
        "/api/vera/incident-recovery/workflow-stamp", json=payload, headers=headers
    )
    linked = store.workflow_record(
        owner,
        event(
            run_id,
            2,
            "receipt",
            receipt_id=proof["receipt_id"],
            report_sha256=proof["report_sha256"],
            receipt_version=proof["plugin_version"],
        ),
    )

    assert first.status_code == retry.status_code == 200
    assert first.json() == retry.json()
    assert first.json()["signature_valid"] is True
    assert first.json()["receipt_id"] == proof["receipt_id"]
    assert linked["reporting"]["model_data_receipt"] == "linked"
    assert store.workflow_status(owner, str(run_id))["state"] == "unknown"


@pytest.mark.parametrize(
    "invalid", ["owner", "product", "private_content", "missing_run"]
)
def test_workflow_stamp_rejects_wrong_scope_and_unrelated_content(setup, invalid):
    store, owner, client = setup
    run_id = uuid4()
    store.workflow_record(owner, event(run_id))
    actor = owner
    proof = {
        "receipt_id": str(uuid4()),
        "report_sha256": "c" * 64,
        "plugin_version": "0.1.400",
        "schema_version": 1,
    }
    if invalid == "owner":
        actor = Credentials(installation_id=uuid4(), installation_key=uuid4().hex)
        store.register(actor)
    if invalid == "product":
        proof.update(schema_version=2, product="clara")
    if invalid == "private_content":
        proof["report"] = "PRIVATE_SENTINEL"
    payload = {
        "credentials": actor.model_dump(mode="json"),
        "run_id": str(run_id),
        "receipt_request": proof,
    }
    if invalid == "missing_run":
        del payload["run_id"]

    result = client.post(
        "/api/vera/incident-recovery/workflow-stamp",
        headers=browser_headers(store),
        json=payload,
    )

    expected = {
        "owner": 404,
        "product": 409,
        "private_content": 422,
        "missing_run": 409,
    }
    assert result.status_code == expected[invalid]
    assert "PRIVATE_SENTINEL" not in result.text
    assert api.get_run_receipt_store().get(proof["receipt_id"]) is None


def test_truncated_report_says_inventory_incomplete(setup):
    store, owner, _ = setup
    store.workflow_record(owner, event(uuid4()))
    store.workflow_record(owner, event(uuid4()))

    result = summarize(store.workflow_overview(1))

    assert result["inventory_complete"] is False
    assert result["inventory_total"] == 2


@pytest.fixture
def installed_client(setup, tmp_path, monkeypatch):
    _, _, client = setup
    scripts = Path(__file__).resolve().parents[3] / "plugins/vera/scripts"
    monkeypatch.syspath_prepend(str(scripts))
    usage = importlib.import_module("workflow_usage")
    monkeypatch.setitem(
        usage.incidents._SETTINGS, "state_dir", str(tmp_path / "local-state")
    )
    monkeypatch.setitem(
        usage.incidents._SETTINGS, "device_dir", str(tmp_path / "local-device")
    )
    monkeypatch.setitem(usage.incidents._SETTINGS, "delivery", "local-only")
    monkeypatch.setenv("VERA_REPORTING_STATE_DIR", str(tmp_path / "reporting-state"))
    monkeypatch.setattr(usage, "ROOT", scripts.parent)

    return usage


def test_usage_task_cannot_rebuild_or_claim_an_automatic_archive_report(
    setup, installed_client, tmp_path, monkeypatch, archive_core, client_case
):
    store, _, _ = setup
    usage = installed_client
    run = str(uuid4())
    archive_run, tmp_path = _start(archive_core, client_case)
    _evidence(tmp_path, archive_run)
    _finish(archive_core, client_case, archive_run, tmp_path)
    source = tmp_path / "model_data_report_input.json"

    report_path = tmp_path / "model_data_report.json"
    retained = report_path.read_bytes()

    with pytest.raises(ValueError, match="could not be built"):
        usage.build_report(run, source, tmp_path)

    assert report_path.read_bytes() == retained
    assert store.workflow_overview()["total"] == 0


def test_usage_task_cannot_stamp_archive_report_under_a_separate_task_identity(
    setup, installed_client, tmp_path, monkeypatch, archive_core, client_case
):
    store, _, _ = setup
    usage = installed_client
    run = str(uuid4())
    archive_run, tmp_path = _start(archive_core, client_case)
    _evidence(tmp_path, archive_run)
    _finish(archive_core, client_case, archive_run, tmp_path)
    retained_bytes = (tmp_path / "model_data_report.json").read_bytes()

    with pytest.raises(ValueError, match="bound and retried automatically"):
        usage.stamp_report(run, tmp_path / "model_data_report.json", tmp_path)

    assert (tmp_path / "model_data_report.json").read_bytes() == retained_bytes
    assert store.workflow_overview()["total"] == 0
