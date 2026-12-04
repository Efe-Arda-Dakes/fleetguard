"""Tahmin servisi: eğitilmiş model varsa onu, yoksa geçici kuralı kullanır."""

import json
import os
from pathlib import Path

import joblib
import pandas as pd

from common.features import build_features

ROOT = Path(__file__).resolve().parents[1]
MACHINES_PATH = ROOT / "data" / "raw" / "PdM_machines.csv"
CLASSES = ["none", "comp1", "comp2", "comp3", "comp4"]


def _model_path() -> Path:
    # Testler bu ortam değişkeniyle modeli kapatıp geçici kuralı zorlayabilir
    return Path(os.environ.get("FLEETGUARD_MODEL", ROOT / "models" / "model.pkl"))


# Açılışta load_model() ile doldurulur
_model = None
_feature_columns: list[str] = []
_classes: list[str] = []
_machines: pd.DataFrame | None = None

# Sensörlerin normal ortalaması ve standart sapması (PdM_telemetry.csv'den hesaplandı)
NORMAL = {
    "volt":      {"mean": 170.8, "std": 15.5},
    "rotate":    {"mean": 446.6, "std": 52.7},
    "pressure":  {"mean": 100.9, "std": 11.0},
    "vibration": {"mean": 40.4,  "std": 5.4},
}

# Hangi bileşen hangi sensörle ilişkili, arızadan önce sensör hangi yöne sapıyor
# yon = +1: değer yükselir, yon = -1: değer düşer
RULES = {
    "comp1": {"sensor": "volt",      "yon": +1},
    "comp2": {"sensor": "rotate",    "yon": -1},
    "comp3": {"sensor": "pressure",  "yon": +1},
    "comp4": {"sensor": "vibration", "yon": +1},
}

WINDOW = 3  # son kaç saatin ortalamasına bakılacak


#Tahmin fonksiyonu
def predict_proba_rule(history: list[dict]) -> dict[str, float]:
    """Son kayıtlara bakıp none, comp1..comp4 olasılıklarını döndürür (toplam = 1)."""
    if not history:
        return {"none": 1.0, "comp1": 0.0, "comp2": 0.0, "comp3": 0.0, "comp4": 0.0}

    recent = history[-WINDOW:]
    probs: dict[str, float] = {}

    for comp, rule in RULES.items():
        sensor = rule["sensor"]
        avg = sum(row[sensor] for row in recent) / len(recent)
        normal = NORMAL[sensor]

        # z: ortalamanın normalden kaç standart sapma uzakta olduğu, arıza yönünde
        z = rule["yon"] * (avg - normal["mean"]) / normal["std"]

        # 1 sapmaya kadar normal sayılır, 3 sapmada olasılık 0.9'a ulaşır
        probs[comp] = min(max((z - 1.0) / 2.0, 0.0), 1.0) * 0.9

    total_fault = sum(probs.values())
    if total_fault > 1.0:
        probs = {comp: p / total_fault for comp, p in probs.items()}
        total_fault = 1.0

    probs["none"] = 1.0 - total_fault
    return probs


def load_model() -> bool:
    """Model dosyaları varsa yükler. Yüklendiyse True döner."""
    global _model, _feature_columns, _classes, _machines

    model_path = _model_path()
    features_path = model_path.with_name("features.json")
    if not (model_path.exists() and features_path.exists() and MACHINES_PATH.exists()):
        _model = None
        return False

    metadata = json.loads(features_path.read_text(encoding="utf-8"))
    _feature_columns = metadata["feature_columns"]
    _classes = metadata["classes"]
    _machines = pd.read_csv(MACHINES_PATH)
    _model = joblib.load(model_path)
    return True


def predict_proba(history: list[dict]) -> dict[str, float]:
    """Tampondaki kayıtlardan none, comp1..comp4 olasılıklarını döndürür."""
    if _model is None:
        return predict_proba_rule(history)

    telemetry = pd.DataFrame(history)
    features = build_features(telemetry, _machines)
    if features.empty:
        # 24 kesintisiz kayıt yoksa model girdisi oluşmaz
        return {name: (1.0 if name == "none" else 0.0) for name in CLASSES}

    son_satir = features.tail(1)[_feature_columns]
    olasiliklar = _model.predict_proba(son_satir)[0]
    sonuc = {name: float(p) for name, p in zip(_classes, olasiliklar)}
    return {name: sonuc.get(name, 0.0) for name in CLASSES}