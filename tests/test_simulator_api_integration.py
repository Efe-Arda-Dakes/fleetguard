"""Simülatör ve panel istemcisinin API sözleşmesiyle birlikte çalışmasını sınar."""

from argparse import Namespace

import pytest
from fastapi.testclient import TestClient

from api.main import app, buffers
from dashboard.api_client import get_alarms, get_history, get_vehicles
from simulator.simulator import run_simulation


@pytest.fixture
def api_client(tmp_path, monkeypatch):
    monkeypatch.setenv("FLEETGUARD_DB", str(tmp_path / "test.db"))
    buffers.clear()
    with TestClient(app) as client:
        yield client
    buffers.clear()


def test_simulator_to_api_to_dashboard(tmp_path, monkeypatch, api_client):
    csv = tmp_path / "telemetry.csv"
    csv.write_text(
        "datetime,machineID,volt,rotate,pressure,vibration\n"
        "2015-01-01 06:00:00,1,176.2,418.5,113.1,45.1\n"
        "2015-01-01 06:00:00,2,175.0,410.0,110.0,40.0\n"
        "2015-01-01 07:00:00,1,177.0,420.0,112.0,44.0\n"
    )

    class SessionAdapter:
        def post(self, url, json, timeout):
            return api_client.post(url, json=json)

    monkeypatch.setattr("simulator.simulator.requests.Session", SessionAdapter)
    monkeypatch.setattr("simulator.simulator.time.sleep", lambda _: None)
    def get_adapter(url, params=None, timeout=None):
        return api_client.get(url, params=params)

    monkeypatch.setattr("dashboard.api_client.requests.get", get_adapter)
    args = Namespace(csv=csv, machines=2, start=None, machine_ids=None, interval=0,
                     retry_delay=0, max_hours=None, api_base_url="http://testserver")
    run_simulation(args)

    vehicles, error = get_vehicles("http://testserver")
    assert error is None
    assert {item["machine_id"] for item in vehicles} == {1, 2}
    assert next(item for item in vehicles if item["machine_id"] == 1)["last_seen"] == "2015-01-01T07:00:00"
    assert all(item["level"] in {"green", "yellow", "red"} for item in vehicles)
    alarm_list, alarm_error = get_alarms(base_url="http://testserver")
    history, history_error = get_history(1, "http://testserver")
    assert alarm_error is None and isinstance(alarm_list, list)
    assert history_error is None and isinstance(history, list)
