#Kütüphaneleri import edip  FastAPI uygulamasını başlatıyoruz

from datetime import datetime, timedelta
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from collections import deque
from contextlib import asynccontextmanager

from api import db
from api import model_service
from api.priority import compute_priority

@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    if model_service.load_model():
        print("FleetGuard: Eğitilmiş model yüklendi (models/model.pkl)")
    else:
        print("FleetGuard: Model bulunamadı, geçici kural kullanılıyor")
    buffers.clear()
    db.reset_prediction_status()
    yield


app = FastAPI(title="FleetGuard API", version="0.1.0", lifespan=lifespan)



#Veri modellerini tanımlıyoruz
class Telemetry(BaseModel): #Telemetry: simülatörden gelen veri.
    machineID: int
    datetime: str
    volt: float
    rotate: float
    pressure: float
    vibration: float


class VehicleStatus(BaseModel): #VehicleStatus: API'nin cevabı.
    machine_id: int
    last_seen: str
    health_score: int
    failure_prob: float
    component: str
    priority_score: int
    expected_cost: int
    level: str
    history_count: int = 0


class Alarm(BaseModel): #Alarm: alarm kayıtları. 
    id: int
    machine_id: int
    ts: str
    level: str
    component: str
    failure_prob: float
    priority_score: int
    expected_cost: int




BUFFER_SIZE = 24

MIN_HISTORY = 24  # tahmin için gereken kesintisiz saatlik kayıt sayısı

NO_PREDICTION = {
    "health_score": 100,
    "failure_prob": 0.0,
    "component": "none",
    "priority_score": 0,
    "expected_cost": 0,
    "level": "green",
}


def kesintisiz_kayit_sayisi(buf) -> int:
    """Son kayıttan geriye doğru, aralarında tam 1 saat olan kayıtları sayar."""
    if not buf:
        return 0
    zamanlar = [datetime.fromisoformat(r.datetime) for r in buf]
    sayi = 1
    for i in range(len(zamanlar) - 1, 0, -1):
        if zamanlar[i] - zamanlar[i - 1] == timedelta(hours=1):
            sayi += 1
        else:
            break
    return sayi

# Her makinenin son 24 telemetri kaydı (eskiden yeniye)
buffers: dict[int, deque[Telemetry]] = {}



#Uç noktaları tanımlıyoruz
@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/telemetry", response_model=VehicleStatus)
def receive_telemetry(t: Telemetry):
    try:
        yeni_zaman = datetime.fromisoformat(t.datetime)
    except ValueError:
        raise HTTPException(status_code=422, detail="datetime ISO formatında olmalı, örn. 2015-01-01T06:00:00")

    buf = buffers.setdefault(t.machineID, deque(maxlen=BUFFER_SIZE))

    # Simülatör yeniden başlatıldıysa zaman geriye gider: o makinenin tamponunu sıfırla
    if buf and yeni_zaman <= datetime.fromisoformat(buf[-1].datetime):
        buf.clear()
    buf.append(t)

    count = kesintisiz_kayit_sayisi(buf)
    if count < MIN_HISTORY:
        result = NO_PREDICTION  # veri bekleniyor
    else:
        probs = model_service.predict_proba([row.model_dump() for row in buf])
        result = compute_priority(probs)

    status = VehicleStatus(
        machine_id=t.machineID, last_seen=t.datetime, history_count=count, **result
    )
    db.upsert_status(status.model_dump())
    if status.level != "green":
        db.insert_alarm(status.model_dump())
    return status


@app.get("/vehicles", response_model=list[VehicleStatus])
def list_vehicles():
    return db.get_vehicles()


@app.get("/alarms", response_model=list[Alarm])
def list_alarms(limit: int = 20):
    return db.get_alarms(limit)


@app.get("/vehicles/{machine_id}/history", response_model=list[Telemetry])
def vehicle_history(machine_id: int):
    if machine_id not in buffers:
        raise HTTPException(status_code=404, detail="Makine bulunamadı")
    return list(buffers[machine_id])
