"""Check retained history and retirement of public indicators."""

from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.operational_incidents import api
from modules.operational_incidents import store as incident_store
from modules.operational_incidents.contracts import Credentials, DeviceCredentials
from modules.operational_incidents.store import IncidentStore
from modules.pdp.postgres_compat import PostgresCompatCursor
from modules.workflow_usage.contracts import WorkflowEvent, pipeline_catalog

BEFORE = "2026-10-17T10:00:00+00:00"
BASELINE = "2026-10-17T11:00:00+00:00"
AFTER = "2026-10-17T12:00:00+00:00"
ROOT = Path(__file__).resolve().parents[3]


def register(store, device=None, app="codex"):
    owner = Credentials(installation_id=uuid4(), installation_key=uuid4().hex)
    store.register(
        owner, device.model_copy(update={"native_app": app}) if device else None
    )
    return owner


def device():
    return DeviceCredentials(device_id=uuid4(), device_key=uuid4().hex)


def record(
    store,
    owner,
    kind="completed",
    sample="user",
    occurred=AFTER,
    pipeline="journal-sampling",
):
    run_id = uuid4()
    common = {"run_id": run_id, "product_version": "0.1.405", "occurred_at": occurred}
    store.workflow_record(
        owner,
        WorkflowEvent(
            **common,
            event_id=uuid4(),
            sequence=1,
            kind="started",
            pipeline=pipeline,
            host="codex",
            sample_kind=sample,
        ),
    )
    if kind != "started":
        store.workflow_record(
            owner, WorkflowEvent(**common, event_id=uuid4(), sequence=2, kind=kind)
        )
    return str(run_id)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    store = IncidentStore(tmp_path / "testing.sqlite3")
    agent = device()
    agent_owner = register(store, agent)
    monkeypatch.setattr(incident_store, "_now", lambda: BASELINE)
    store.workflow_testing_reset([str(agent.device_id)])
    monkeypatch.setattr(incident_store, "_now", lambda: AFTER)
    return store, agent, agent_owner


def test_unconfigured_service_starts_every_pipeline_at_untried(tmp_path):
    store = IncidentStore(tmp_path / "testing.sqlite3")

    result = store.workflow_testing()

    assert result["epoch_id"] is None
    assert set(result["pipelines"]) == set(pipeline_catalog())
    assert {row["status"] for row in result["pipelines"].values()} == {"untried"}


def test_initialize_counts_retained_completed_run_without_replaying_or_resetting(
    tmp_path, monkeypatch
):
    store = IncidentStore(tmp_path / "testing.sqlite3")
    agent = device()
    owner = register(store, agent)
    monkeypatch.setattr(incident_store, "_now", lambda: AFTER)
    run_id = record(store, owner, sample="agent_test")
    retained = store.workflow_inspect(run_id)

    initialized = store.workflow_testing_initialize([str(agent.device_id)], BASELINE)

    result = store.workflow_testing()
    assert initialized["created"] is True
    assert result["pipelines"]["journal-sampling"]["agent_runs"] == [run_id]
    assert result["pipelines"]["journal-sampling"]["status"] == "agent"
    assert store.workflow_inspect(run_id) == retained


def test_initialize_same_baseline_is_idempotent(setup):
    store, agent, owner = setup
    record(store, owner)
    before = store.workflow_testing()

    result = store.workflow_testing_initialize([str(agent.device_id)], BASELINE)

    assert result["created"] is False
    assert result["epoch_id"] == before["epoch_id"]
    assert store.workflow_testing() == before


@pytest.mark.parametrize("change", ["time", "computer"])
def test_initialize_cannot_replace_existing_baseline_or_erase_counts(setup, change):
    store, agent, owner = setup
    record(store, owner)
    before = store.workflow_testing()
    since = AFTER if change == "time" else BASELINE
    selected = device() if change == "computer" else agent

    with pytest.raises(ValueError, match="already exists"):
        store.workflow_testing_initialize([str(selected.device_id)], since)

    assert store.workflow_testing() == before


@pytest.mark.parametrize("since", ["2026-10-17T11:00:00", "2036-10-17T11:00:00+00:00"])
def test_initialize_rejects_ambiguous_or_future_time_without_creating_epoch(
    tmp_path, monkeypatch, since
):
    store = IncidentStore(tmp_path / "testing.sqlite3")
    agent = device()
    register(store, agent)
    monkeypatch.setattr(incident_store, "_now", lambda: AFTER)

    with pytest.raises(ValueError, match="timezone.*future"):
        store.workflow_testing_initialize([str(agent.device_id)], since)

    assert store.workflow_testing()["epoch_id"] is None


@pytest.mark.parametrize("devices", [[], [str(uuid4())], ["not-a-device"]])
def test_initialize_rejects_unknown_computer_without_creating_epoch(tmp_path, devices):
    store = IncidentStore(tmp_path / "testing.sqlite3")

    with pytest.raises(ValueError):
        store.workflow_testing_initialize(devices, BASELINE)

    assert store.workflow_testing()["epoch_id"] is None


def test_initializing_another_product_preserves_existing_product_epoch(setup):
    store, agent, _ = setup
    before = store.workflow_testing("vera")

    result = store.workflow_testing_initialize(
        [str(agent.device_id)], BASELINE, "clara"
    )

    assert result["created"] is True
    assert store.workflow_testing("vera") == before
    assert store.workflow_testing("clara")["epoch_id"] == result["epoch_id"]


def test_completed_run_is_counted_through_production_postgres_cursor(
    setup, monkeypatch
):
    store, _, owner = setup
    run_id = record(store, owner)
    original_connection = store._connection

    @contextmanager
    def production_cursor_connection():
        with original_connection() as connection:

            class Connection:
                def execute(self, *args):
                    return PostgresCompatCursor(connection, connection.execute(*args))

            yield Connection()

    monkeypatch.setattr(store, "_connection", production_cursor_connection)

    result = store.workflow_testing()["pipelines"]["journal-sampling"]

    assert result["status"] == "agent"
    assert result["agent_runs"] == [run_id]


@pytest.mark.parametrize(
    "primary,other",
    [
        ("adversarial-opinion", "quesito-legale-fiscale"),
        ("report-enti-locali", "financial-report-builder"),
    ],
)
def test_standalone_specialist_completion_promotes_only_its_own_function(
    setup, primary, other
):
    store, _, _ = setup
    owner = register(store, device())
    run_id = record(store, owner, pipeline=primary)

    result = store.workflow_testing()["pipelines"]

    assert result[primary]["status"] == "tried"
    assert result[other]["status"] == "untried"
    assert list(result[primary]["professional_devices"].values()) == [[run_id]]


def test_reset_clears_levels_without_deleting_runs_or_incidents(setup, monkeypatch):
    store, agent, owner = setup
    run_id = record(store, owner)
    original_run = store.workflow_inspect(run_id)
    incident_before = store.registry()
    previous_epoch = store.workflow_testing()["epoch_id"]
    monkeypatch.setattr(incident_store, "_now", lambda: "2026-10-17T13:00:00+00:00")

    epoch = store.workflow_testing_reset([str(agent.device_id)])

    assert epoch["epoch_id"] != previous_epoch
    assert {x["status"] for x in store.workflow_testing()["pipelines"].values()} == {
        "untried"
    }
    assert store.workflow_inspect(run_id) == original_run
    assert store.registry() == incident_before


@pytest.mark.parametrize("devices", [[], [str(uuid4())], ["not-a-device"]])
def test_reset_rejects_unregistered_computers_without_changing_epoch(setup, devices):
    store, _, _ = setup
    before = store.workflow_testing()["epoch_id"]

    with pytest.raises(ValueError):
        store.workflow_testing_reset(devices)

    assert store.workflow_testing()["epoch_id"] == before


@pytest.mark.parametrize("app", ["codex", "cowork"])
@pytest.mark.parametrize("sample", ["user", "synthetic", "agent_test"])
def test_owners_computer_is_agent_for_every_app_and_sample(setup, app, sample):
    store, agent, _ = setup
    owner = register(store, agent, app)
    run_id = record(store, owner, sample=sample)

    result = store.workflow_testing()["pipelines"]["journal-sampling"]

    assert result["status"] == "agent"
    assert result["agent_runs"] == [run_id]
    assert result["professional_devices"] == {}


@pytest.mark.parametrize("kind", ["started", "failed", "cancelled"])
def test_only_completed_pipelines_advance_status(setup, kind):
    store, _, _ = setup
    record(store, register(store, device()), kind=kind)

    result = store.workflow_testing()["pipelines"]["journal-sampling"]

    assert result["status"] == "untried"


@pytest.mark.parametrize(
    "count,expected", [(1, "tried"), (2, "tried"), (3, "repeated")]
)
def test_professional_levels_count_distinct_other_computers(setup, count, expected):
    store, _, agent_owner = setup
    record(store, agent_owner)
    for _ in range(count):
        record(store, register(store, device()))

    result = store.workflow_testing()["pipelines"]["journal-sampling"]

    assert result["status"] == expected
    assert len(result["professional_devices"]) == count


def test_reinstalls_apps_and_repeated_runs_on_same_computer_count_once(setup):
    store, _, _ = setup
    professional = device()
    first = register(store, professional)
    second = register(store, professional, "cowork")
    record(store, first)
    record(store, first)
    record(store, second)

    result = store.workflow_testing()["pipelines"]["journal-sampling"]

    assert result["status"] == "tried"
    assert len(result["professional_devices"]) == 1
    assert len(result["professional_devices"][str(professional.device_id)]) == 3


@pytest.mark.parametrize("sample", ["synthetic", "agent_test"])
def test_controlled_fixtures_elsewhere_never_create_professional_evidence(
    setup, sample
):
    store, _, _ = setup
    record(store, register(store, device()), sample=sample)

    result = store.workflow_testing()

    assert result["pipelines"]["journal-sampling"]["status"] == "untried"
    assert result["excluded_test_runs"] == 1


@pytest.mark.parametrize("occurred", [BEFORE, BASELINE, "2026-10-17T12:00:00+02:00"])
def test_delayed_old_completions_do_not_repopulate_reset(setup, occurred):
    store, _, owner = setup
    record(store, owner, occurred=occurred)

    result = store.workflow_testing()["pipelines"]["journal-sampling"]

    assert result["status"] == "untried"


def test_unlinked_computer_waits_for_actual_binding_then_counts_without_replay(setup):
    store, _, _ = setup
    owner = register(store)
    run_id = record(store, owner)
    pending = store.workflow_testing()["pipelines"]["journal-sampling"]
    assert pending["status"] == "untried"
    assert pending["unlinked_runs"] == [run_id]

    store.register(owner, device())

    result = store.workflow_testing()["pipelines"]["journal-sampling"]
    assert result["status"] == "tried"
    assert result["unlinked_runs"] == []


def test_low_stars_and_missing_receipt_do_not_change_testing_level(setup):
    store, _, _ = setup
    owner = register(store, device())
    run_id = record(store, owner)

    store.workflow_record(
        owner,
        WorkflowEvent(
            event_id=uuid4(),
            run_id=run_id,
            sequence=3,
            kind="feedback",
            occurred_at=AFTER,
            product_version="0.1.405",
            stars=1,
            comment="Da migliorare",
            feedback_source="user_chat",
        ),
    )

    assert (
        store.workflow_testing()["pipelines"]["journal-sampling"]["status"] == "tried"
    )


@pytest.mark.parametrize("product", ["vera", "clara", "lucia", "courses"])
def test_catalogue_has_no_usage_ui(product):
    page = (ROOT / f"static/shared/{product}/index.html").read_text()
    for token in (
        "data-test-status",
        "function-test-",
        "testing-status.js",
        "utilizzo/index",
        "course-legend",
        "course-status.js",
        "data-vera-course=",
    ):
        assert token not in page


@pytest.mark.parametrize(
    "command,extra",
    [("testing-reset", []), ("testing-initialize", ["--since", BASELINE])],
)
def test_supported_cli_configures_only_testing_and_reads_epoch(
    setup, monkeypatch, capsys, command, extra
):
    import sys

    from scripts import manage_workflow_usage

    store, agent, _ = setup
    monkeypatch.setattr(
        manage_workflow_usage, "load_env_from_secrets_file", lambda: None
    )
    monkeypatch.setattr(manage_workflow_usage, "IncidentStore", lambda path: store)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "manage_workflow_usage.py",
            command,
            "--agent-device",
            str(agent.device_id),
            *extra,
        ],
    )

    manage_workflow_usage.main()

    configured = json.loads(capsys.readouterr().out)
    assert configured["agent_devices"] == [str(agent.device_id)]
    assert store.workflow_testing()["epoch_id"] == configured["epoch_id"]


def test_legacy_course_records_survive_rejected_delivery(setup):
    from modules.workflow_usage.courses import Completion

    store, _, owner = setup
    item = Completion(
        event_id=uuid4(), course_id="journal-sampling", completed_at=AFTER
    )
    store.record_course(owner, item)
    before = store.course_levels()
    assert before["journal-sampling"] == "agent"
    app = FastAPI()
    app.include_router(api.router)
    app.dependency_overrides[api.get_incident_store] = lambda: store
    rejected = TestClient(app).post(
        "/api/operational-incidents/course-completed",
        json={
            "credentials": owner.model_dump(mode="json"),
            "completion": {
                **item.model_dump(mode="json"),
                "course_id": "get-started",
                "event_id": str(uuid4()),
            },
        },
    )
    assert rejected.status_code == 410
    assert store.course_levels() == before
