"""Retirement of browser analytics leaves native incident recovery available."""

import pytest

from modules.operational_incidents import api
from tests.modules.operational_incidents.support import browser_headers
from tests.modules.workflow_usage.test_product_parity import service, stores


@pytest.mark.parametrize("product", ["vera", "clara", "lucia"])
def test_browser_rejects_analytics_but_keeps_remedies(service, product):
    client, store, *_ = service
    headers = browser_headers(store, product)
    for operation in ("workflow-record", "workflow-status"):
        path = f"/api/{product}/incident-recovery/"
        assert (
            client.post(path + operation, headers=headers, json={}).status_code == 404
        )
        assert (
            client.post(
                path + "schema", headers=headers, json={"operation": operation}
            ).status_code
            == 422
        )
    names = {t["name"] for t in api._product_tools(product)}
    assert f"{product}_workflow_record" not in names
    assert f"{product}_incident_report" in names
    assert f"{product}_incident_outcome" in names
    assert store.workflow_overview()["total"] == 0
