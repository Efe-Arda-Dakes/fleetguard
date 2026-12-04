#Hazırlık

from datetime import datetime, timedelta
import sqlite3

import pytest
from fastapi.testclient import TestClient

from api.main import app, buffers

SOZLESME_ALANLARI = {
    "machine_id", "last_seen", "health_score", "failure_prob",
    "component", "priority_score", "expected_cost", "level", "history_count",
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    # Her test kendi geçici veritabanını kullanır, gerçek fleetguard.db'ye dokunulmaz
    monkeypatch.setenv("FLEETGUARD_DB", str(tmp_path / "test.db"))
    monkeypatch.setenv("FLEETGUARD_MODEL", str(tmp_path / "model_yok.pkl"))
    buffers.clear()
    with TestClient(app) as c:
        yield c
    buffers.clear()


def kayit(machine_id=1, saat=0, volt=170.0):
    zaman = datetime(2015, 1, 1, 6) + timedelta(hours=saat)
    return {
        "machineID": machine_id,
        "datetime": zaman.isoformat(),
        "volt": volt,
        "rotate": 446.6,
        "pressure": 100.9,
        "vibration": 40.4,
    }


#Temel testler
def test_health(client):
    cevap = client.get("/health")
    assert cevap.status_code == 200
    assert cevap.json() == {"status": "ok"}


def test_telemetry_sozlesmedeki_alanlari_doner(client):
    cevap = client.post("/telemetry", json=kayit())
    assert cevap.status_code == 200
    govde = cevap.json()
    assert set(govde) == SOZLESME_ALANLARI
    assert govde["level"] in {"green", "yellow", "red"}
    for alan in ("health_score", "priority_score", "expected_cost"):
        assert isinstance(govde[alan], int)


def test_hatali_veri_422(client):
    hatali = kayit()
    hatali["volt"] = "abc"
    assert client.post("/telemetry", json=hatali).status_code == 422


#Araç listesi testleri
def test_araclar_listede_gorunur(client):
    client.post("/telemetry", json=kayit(machine_id=1))
    client.post("/telemetry", json=kayit(machine_id=2))
    araclar = client.get("/vehicles").json()
    assert {a["machine_id"] for a in araclar} == {1, 2}


def test_ayni_arac_tek_satir_ve_son_zaman(client):
    client.post("/telemetry", json=kayit(machine_id=1, saat=0))
    client.post("/telemetry", json=kayit(machine_id=1, saat=1))
    araclar = client.get("/vehicles").json()
    assert len(araclar) == 1
    assert araclar[0]["last_seen"] == "2015-01-01T07:00:00"


#Tampon testleri
def test_gecmis_son_24_kaydi_tutar(client):
    for i in range(30):
        client.post("/telemetry", json=kayit(machine_id=5, saat=i, volt=170 + i))
    gecmis = client.get("/vehicles/5/history").json()
    assert len(gecmis) == 24
    assert gecmis[0]["volt"] == 176
    assert gecmis[-1]["volt"] == 199


def test_bilinmeyen_makine_gecmisi_404(client):
    assert client.get("/vehicles/99/history").status_code == 404


#Kalıcılık testi
def test_veriler_yeniden_baslatmada_kalir(client):
    client.post("/telemetry", json=kayit(machine_id=7))
    # Sunucuyu kapatıp aynı veritabanıyla yeniden açıyoruz
    with TestClient(app) as yeni:
        araclar = yeni.get("/vehicles").json()
    assert any(a["machine_id"] == 7 for a in araclar)


def test_yuksek_titresim_alarm_olusturur(client):
    for i in range(24):
        k = kayit(machine_id=3, saat=i)
        k["vibration"] = 60.0
        cevap = client.post("/telemetry", json=k)

    son = cevap.json()
    assert son["history_count"] == 24
    assert son["component"] == "comp4"
    assert son["level"] == "red"

    alarmlar = client.get("/alarms").json()
    assert len(alarmlar) > 0
    assert alarmlar[0]["machine_id"] == 3


def test_24_kayittan_once_veri_bekleniyor(client):
    for i in range(23):
        k = kayit(machine_id=4, saat=i)
        k["vibration"] = 60.0  # arızalı gibi görünse bile
        cevap = client.post("/telemetry", json=k)
    govde = cevap.json()
    assert govde["history_count"] == 23
    assert govde["level"] == "green"
    assert govde["failure_prob"] == 0.0
    assert client.get("/alarms").json() == []


def test_eksik_saat_sayaci_sifirlar(client):
    for i in range(10):
        client.post("/telemetry", json=kayit(machine_id=6, saat=i))
    cevap = client.post("/telemetry", json=kayit(machine_id=6, saat=11))  # saat 10 eksik
    assert cevap.json()["history_count"] == 1


def test_zaman_geri_giderse_tampon_sifirlanir(client):
    for i in range(5):
        client.post("/telemetry", json=kayit(machine_id=8, saat=i))
    cevap = client.post("/telemetry", json=kayit(machine_id=8, saat=0))  # simülatör yeniden başladı
    assert cevap.json()["history_count"] == 1
    assert len(client.get("/vehicles/8/history").json()) == 1


def test_gecersiz_tarih_422(client):
    hatali = kayit()
    hatali["datetime"] = "string"
    assert client.post("/telemetry", json=hatali).status_code == 422


def test_yeniden_baslatmada_eski_tahmin_hazir_gorunmez(tmp_path, monkeypatch):
    monkeypatch.setenv("FLEETGUARD_DB", str(tmp_path / "restart.db"))
    with TestClient(app) as first:
        for i in range(24):
            first.post("/telemetry", json=kayit(machine_id=3, saat=i, volt=220))
        assert first.get("/vehicles").json()[0]["history_count"] == 24
    with TestClient(app) as second:
        vehicle = second.get("/vehicles").json()[0]
        assert vehicle["history_count"] == 0
        assert vehicle["level"] == "green"
        assert vehicle["failure_prob"] == 0
        assert second.get("/vehicles/3/history").status_code == 404


def test_eski_veritabani_veri_silinmeden_guncellenir(tmp_path, monkeypatch):
    path = tmp_path / "old.db"
    monkeypatch.setenv("FLEETGUARD_DB", str(path))
    with sqlite3.connect(path) as conn:
        conn.execute("""CREATE TABLE vehicle_status (machine_id INTEGER PRIMARY KEY,
            last_seen TEXT NOT NULL, health_score INTEGER NOT NULL, failure_prob REAL NOT NULL,
            component TEXT NOT NULL, priority_score INTEGER NOT NULL,
            expected_cost INTEGER NOT NULL, level TEXT NOT NULL)""")
        conn.execute("INSERT INTO vehicle_status VALUES (1, '2015-01-01T06:00:00', 50, .5, 'comp1', 50, 100, 'red')")
    with TestClient(app) as client:
        vehicle = client.get("/vehicles").json()[0]
        assert vehicle["machine_id"] == 1
        assert vehicle["history_count"] == 0
        assert client.post("/telemetry", json=kayit()).status_code == 200
