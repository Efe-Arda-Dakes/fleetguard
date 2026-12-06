from pathlib import Path
import subprocess
import sys

from streamlit.testing.v1 import AppTest

from dashboard import api_client


def run_app():
    return AppTest.from_file(
        Path(__file__).resolve().parents[1] / "dashboard/app.py", default_timeout=30
    ).run()


def test_four_sensors_have_separate_charts(monkeypatch):
    vehicles = [{"machine_id": 1, "level": "green", "priority_score": 0, "expected_cost": 0}]
    history = [{"datetime": "2015-01-01T00:00:00", "volt": 170, "rotate": 450,
                "pressure": 110, "vibration": 40}]
    monkeypatch.setattr(api_client, "get_vehicles", lambda *args: (vehicles, None))
    monkeypatch.setattr(api_client, "get_alarms", lambda *args: ([], None))
    monkeypatch.setattr(api_client, "get_history", lambda *args: (history, None))

    app = run_app()
    assert not app.exception
    app.session_state["tab"] = "Araç detayı"
    app.run()
    assert len(app.get("vega_lite_chart")) == 4
    assert {"volt", "rotate", "pressure", "vibration"} <= {caption.value for caption in app.caption}


def test_waiting_and_ready_vehicles_are_distinguished(monkeypatch):
    vehicles = [
        {"machine_id": 1, "history_count": 5, "level": "green", "health_score": 100,
         "failure_prob": 0.0, "priority_score": 0, "expected_cost": 0, "component": "none"},
        {"machine_id": 2, "history_count": 24, "level": "red", "health_score": 30,
         "failure_prob": 0.7, "priority_score": 70, "expected_cost": 200, "component": "comp1"},
    ]
    monkeypatch.setattr(api_client, "get_vehicles", lambda *args: (vehicles, None))
    monkeypatch.setattr(api_client, "get_alarms", lambda *args: ([], None))
    monkeypatch.setattr(api_client, "get_history", lambda *args: ([], None))

    app = run_app()
    assert not app.exception
    frame = app.dataframe[0].value.set_index("machine_id")
    assert "Veri bekleniyor (5/24)" in frame.loc[1, "durum"]
    assert frame.loc[2, "durum"] == "🔴 red"
    assert frame.loc[1, "health_score"] != frame.loc[1, "health_score"]  # boş
    app.session_state["tab"] = "Araç detayı"
    app.run()
    assert any("Veri bekleniyor (5/24)" in item.value for item in app.info)
    app.selectbox[0].select("2").run()
    assert not any("Veri bekleniyor" in item.value for item in app.info)


def test_missing_history_count_is_not_shown_as_healthy(monkeypatch):
    monkeypatch.setattr(api_client, "get_vehicles", lambda *args: ([{"machine_id": 1, "level": "green"}], None))
    monkeypatch.setattr(api_client, "get_alarms", lambda *args: ([], None))
    monkeypatch.setattr(api_client, "get_history", lambda *args: ([], None))
    app = run_app()
    assert not app.exception
    assert "Veri durumu bilinmiyor" in app.dataframe[0].value.iloc[0]["durum"]
    app.session_state["tab"] = "Araç detayı"
    app.run()
    assert any("API sürümünü kontrol edin" in item.value for item in app.warning)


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
