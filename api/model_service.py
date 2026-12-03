"""Geçici tahmin kuralı. Selim'in modeli gelince bu dosya değişecek."""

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
def predict_proba(history: list[dict]) -> dict[str, float]:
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
