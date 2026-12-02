#Kütüphaneleri import edip  FastAPI uygulamasını başlatıyoruz

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from collections import deque
from contextlib import asynccontextmanager

from api import db
from api.model_service import predict_proba
from api.priority import compute_priority

@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()   # sunucu açılırken tabloları oluştur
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

# Her makinenin son 24 telemetri kaydı (eskiden yeniye)
buffers: dict[int, deque[Telemetry]] = {}



#Uç noktaları tanımlıyoruz
@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/telemetry", response_model=VehicleStatus)
def receive_telemetry(t: Telemetry):
    buf = buffers.setdefault(t.machineID, deque(maxlen=BUFFER_SIZE))
    buf.append(t)

    # 1) Tampondaki kayıtlardan 5 sınıfın olasılığını tahmin et
    probs = predict_proba([row.model_dump() for row in buf])
    # 2) Olasılıkları sağlık skoru, öncelik ve seviyeye çevir (Nazlı'nın algoritması)
    result = compute_priority(probs)
    # 3) Sözleşmedeki formata koy
    status = VehicleStatus(machine_id=t.machineID, last_seen=t.datetime, **result)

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