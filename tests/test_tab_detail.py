from pathlib import Path

from streamlit.testing.v1 import AppTest

from dashboard import api_client


def test_open_vehicle_and_switch_to_waiting_vehicle(monkeypatch):
    """Filo seçimi detayda korunur. Eksik geçmişte eski tahmin görünmez."""
    vehicles = [
        {"machine_id": 52, "history_count": 14, "level": "green"},
        {"machine_id": 17, "history_count": 24, "level": "red", "health_score": 3,
         "failure_prob": 0.97, "priority_score": 97, "expected_cost": 174600,
         "component": "comp1"},
    ]
    monkeypatch.setattr(api_client, "get_vehicles", lambda *args: (vehicles, None))
    monkeypatch.setattr(api_client, "get_alarms", lambda *args: ([], None))
    monkeypatch.setattr(api_client, "get_history", lambda *args: ([], None))
    app_path = Path(__file__).resolve().parents[1] / "dashboard/app.py"
    app = AppTest.from_file(app_path, default_timeout=30).run()

    app.button(key="incele-17").click().run()
    assert not app.exception
    assert app.selectbox[0].value == "17"
    assert len(app.get("plotly_chart")) == 1
    assert {item.value for item in app.metric} == {"Bileşen 1", "%97", "97", "174.600 TL"}

    app.selectbox[0].select("52").run()
    assert not app.exception
    assert any("Veri bekleniyor (14/24)" in item.value for item in app.info)
    assert any("sensör verisi yok" in item.value for item in app.info)
    assert not app.metric
    assert not app.get("plotly_chart")
