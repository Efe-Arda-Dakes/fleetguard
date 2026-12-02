from pathlib import Path
import subprocess
import sys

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


def test_app_imports_without_repo_root_on_python_path(tmp_path):
    app_path = Path(__file__).resolve().parents[1] / "dashboard/app.py"
    script = (
        "import runpy, sys; "
        "sys.path = [p for p in sys.path if p and p != sys.argv[2]]; "
        "runpy.run_path(sys.argv[1], run_name='__main__')"
    )
    result = subprocess.run(
        [sys.executable, "-c", script, str(app_path), str(app_path.parents[1])],
        cwd=tmp_path, capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
