#Kütüphaneleri import edip  FastAPI uygulamasını başlatıyoruz

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from collections import deque
from contextlib import asynccontextmanager

from api import db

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

    # GEÇİCİ: model ve öncelik algoritması gelene kadar her araç yeşil döner
    status = VehicleStatus(
        machine_id=t.machineID,
        last_seen=t.datetime,
        health_score=100,
        failure_prob=0.0,
        component="none",
        priority_score=0,
        expected_cost=0,
        level="green",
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