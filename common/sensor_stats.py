"""Filo genelindeki ham sensör ölçümlerinden hesaplanan referans değerleri."""

# 02_model notebook'undaki eğitim satırları (577.900 makine-saat).
# 2 Ocak 05.00 – 30 Ağustos 23.00 (2015), arıza etiketli saatler dahil.
# Her sensörde ortalama ve örneklem standart sapması hesaplandı.
SENSOR_STATS = {
    "volt": {"mean": 170.799525, "std": 15.509501},
    "rotate": {"mean": 446.589050, "std": 52.637332},
    "pressure": {"mean": 100.806120, "std": 11.007781},
    "vibration": {"mean": 40.391881, "std": 5.362931},
}
