from pathlib import Path

from streamlit.testing.v1 import AppTest

from dashboard import api_client


def test_four_sensors_have_separate_charts(monkeypatch):
    vehicles = [{"machine_id": 1, "level": "green", "priority_score": 0, "expected_cost": 0}]
    history = [{"datetime": "2015-01-01T00:00:00", "volt": 170, "rotate": 450,
                "pressure": 110, "vibration": 40}]
    monkeypatch.setattr(api_client, "get_vehicles", lambda *args: (vehicles, None))
    monkeypatch.setattr(api_client, "get_alarms", lambda *args: ([], None))
    monkeypatch.setattr(api_client, "get_history", lambda *args: (history, None))

    app = AppTest.from_file(
        Path(__file__).resolve().parents[1] / "dashboard/app.py", default_timeout=30
    ).run()
    assert not app.exception
    assert len(app.get("vega_lite_chart")) == 4
    assert {"volt", "rotate", "pressure", "vibration"} <= {caption.value for caption in app.caption}
