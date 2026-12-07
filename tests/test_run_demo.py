from scripts import run_demo


def test_simulator_runs_vehicle_52_demo():
    simulator = run_demo.commands("python")["simulator"]
    assert simulator[:2] == ["python", "simulator/simulator.py"]
    assert simulator[simulator.index("--machine-ids") + 1] == "52"


def test_api_runs_without_reload():
    assert "--reload" not in run_demo.commands("python")["api"]


def test_reset_database_removes_only_existing_file(tmp_path):
    db = tmp_path / "fleetguard.db"
    db.write_text("x")
    assert run_demo.reset_database(db) is True
    assert not db.exists()
    assert run_demo.reset_database(db) is False


def test_api_is_up_false_when_nothing_listens():
    assert run_demo.api_is_up("http://127.0.0.1:9") is False