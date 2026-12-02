from argparse import Namespace
from unittest.mock import Mock

from simulator.simulator import run_simulation


def test_simulator_filters_sorts_and_sends_hourly_records(tmp_path, monkeypatch):
    csv = tmp_path / "telemetry.csv"
    csv.write_text(
        "datetime,machineID,volt,rotate,pressure,vibration\n"
        "2015-01-02 01:00:00,20,2,3,4,5\n"
        "2015-01-02 00:00:00,1,9,9,9,9\n"
        "2015-01-02 00:00:00,20,1,3,4,5\n"
    )
    response = Mock()
    response.json.return_value = {"level": "green", "priority_score": 0}
    session = Mock()
    session.post.return_value = response
    monkeypatch.setattr("simulator.simulator.requests.Session", lambda: session)
    monkeypatch.setattr("simulator.simulator.time.sleep", lambda _: None)
    args = Namespace(csv=csv, machines=10, start="2015-01-02", machine_ids=[20],
                     interval=0, retry_delay=0, max_hours=2, api_base_url="http://localhost:8000")
    run_simulation(args)
    sent = [call.kwargs["json"] for call in session.post.call_args_list]
    assert [row["machineID"] for row in sent] == [20, 20]
    assert [row["volt"] for row in sent] == [1.0, 2.0]
    assert sent[0]["datetime"] == "2015-01-02T00:00:00"
