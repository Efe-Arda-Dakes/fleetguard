"""FleetGuard bakım öncelik hesaplaması.

Bu modül modelden gelen sınıf olasılıklarını kullanıcıya gösterilecek bakım
önceliğine dönüştürür. Maliyetler veri setinde bulunmadığı için proje varsayımıdır.
"""

from __future__ import annotations

from math import isfinite
from typing import Mapping

COMPONENTS = ("comp1", "comp2", "comp3", "comp4")

# Tutarlar TL cinsindendir. comp4 için çekici gerekmediği varsayılmıştır.
COMPONENT_COSTS: dict[str, dict[str, int | bool]] = {
    "comp1": {"repair": 150_000, "needs_tow": True},
    "comp2": {"repair": 75_000, "needs_tow": True},
    "comp3": {"repair": 40_000, "needs_tow": True},
    "comp4": {"repair": 8_000, "needs_tow": False},
}
TOWING_COST = 30_000
MAX_COMPONENT_COST = max(
    int(item["repair"]) + (TOWING_COST if item["needs_tow"] else 0)
    for item in COMPONENT_COSTS.values()
)


def _validated_probabilities(probs: Mapping[str, float]) -> dict[str, float]:
    """Sözleşmedeki beş sınıfı doğrular ve eksik sınıfları sıfırla doldurur."""
    allowed = {"none", *COMPONENTS}
    unknown = set(probs) - allowed
    if unknown:
        raise ValueError(f"Bilinmeyen sınıf olasılığı: {', '.join(sorted(unknown))}")

    normalized: dict[str, float] = {}
    for name in allowed:
        value = float(probs.get(name, 0.0))
        if not isfinite(value) or not 0.0 <= value <= 1.0:
            raise ValueError(f"{name} olasılığı 0 ile 1 arasında olmalıdır")
        normalized[name] = value

    total = sum(normalized.values())
    if total == 0:
        raise ValueError("En az bir sınıf olasılığı verilmelidir")
    if abs(total - 1.0) > 1e-3:
        raise ValueError("Sınıf olasılıklarının toplamı 1 olmalıdır")
    return {name: value / total for name, value in normalized.items()}


def compute_priority(probs: Mapping[str, float]) -> dict[str, int | float | str]:
    """Model olasılıklarını FleetGuard API sözleşmesindeki sonuç alanlarına çevirir.

    Öncelik skoru, beklenen maliyetin tek olayda oluşabilecek en yüksek maliyete
    oranıdır. Böylece aynı arıza olasılığında daha pahalı bileşen daha üst sıraya çıkar.
    """
    values = _validated_probabilities(probs)
    failure_prob = 1.0 - values["none"]
    component = max(COMPONENTS, key=lambda name: values[name]) if failure_prob > 0 else "none"
    expected_cost = sum(
        values[name]
        * (
            int(COMPONENT_COSTS[name]["repair"])
            + (TOWING_COST if COMPONENT_COSTS[name]["needs_tow"] else 0)
        )
        for name in COMPONENTS
    )
    priority_score = 100.0 * expected_cost / MAX_COMPONENT_COST

    if failure_prob >= 0.70 or priority_score >= 50.0:
        level = "red"
    elif failure_prob >= 0.30:
        level = "yellow"
    else:
        level = "green"

    return {
        "health_score": int(round((1.0 - failure_prob) * 100)),
        "failure_prob": round(failure_prob, 4),
        "component": component,
        "priority_score": int(round(priority_score)),
        "expected_cost": int(round(expected_cost)),
        "level": level,
    }
