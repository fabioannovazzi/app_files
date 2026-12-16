"""Verify the native service no longer accepts usage calls."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from modules.operational_incidents.api import _dispatch
from modules.operational_incidents.store import IncidentStore
from tests.plugins.test_incident_native_host import call, installed

__all__: list[str] = []

PIPELINES = {
    "vera": "journal-bank-reconciliation",
    "clara": "reporting-engine",
    "lucia": "contenzioso-tributario",
}


@pytest.fixture
def native_service(tmp_path):
    store = IncidentStore(tmp_path / "service.sqlite3")
    rejected_runs = set()
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            operation = self.path.rsplit("/", 1)[-1]
            requests.append((operation, payload))
            rejected = payload.get("event", {}).get("run_id") in rejected_runs
            value = {} if rejected else _dispatch(store, operation, payload)
            encoded = json.dumps(value).encode()
            self.send_response(503 if rejected else 200)
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield store, f"http://127.0.0.1:{server.server_port}", rejected_runs, requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.mark.parametrize("product", PIPELINES)
def test_native_usage_tool_retired(tmp_path, product):
    root = installed(tmp_path, product=product)
    response = call(
        root, tmp_path / "device", f"{product}_workflow_usage", {"operation": "start"}
    )
    assert response["isError"]
    assert not list(tmp_path.rglob("workflow-usage.sqlite3"))
