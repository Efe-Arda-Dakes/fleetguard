"""FleetGuard eğitimi ve API tahminleri için ortak model girdileri."""

import pandas as pd


SENSORS = ["volt", "rotate", "pressure", "vibration"]
MACHINE_MODELS = ["model1", "model2", "model3", "model4"]


def build_features(telemetry: pd.DataFrame, machines: pd.DataFrame) -> pd.DataFrame:
    """Her makine için son 24 saatlik ölçümlerden model girdilerini hesapla.

    İlk satır 24. ölçümde oluşur. Sonra her yeni saatte pencere bir saat kayar.
    machineID ve datetime, her satırı doğru arıza etiketiyle eşleştirmek içindir.
    """
    # 1. Her makinenin ölçümlerini eskiden yeniye sırala.
    keys = ["machineID", "datetime"]
    readings = telemetry[keys + SENSORS].copy()
    readings["datetime"] = pd.to_datetime(readings["datetime"])
    readings = readings.sort_values(keys, ignore_index=True)

    if readings.duplicated(keys).any():
        raise ValueError("Aynı makine ve saat için birden fazla ölçüm var.")

    # 2. Aynı makinenin kesintisiz ölçümlerini bir arada tut.
    # İlk ölçümde fark NaT olur. Fark bir saat değilse yeni bir grup başlat.
    time_gap = readings.groupby("machineID")["datetime"].diff()
    starts_new_group = time_gap != pd.Timedelta(hours=1)

    # cumsum her True değerinde grup numarasını bir artırır.
    # Örneğin 06, 07, 09, 10 saatlerinin grup numaraları 1, 1, 2, 2 olur.
    group_id = starts_new_group.cumsum()
    sensor_groups = readings.groupby(group_id)[SENSORS]

    # 3. Her sensörün son 3 ve 24 saatteki seviyesini ve dalgalanmasını hesapla.
    # Saat 06.00'da üçlü pencere 04, 05 ve 06'yı, saat 07.00'de 05, 06 ve 07'yi alır.
    features = readings[keys].copy()
    for hours in (3, 24):
        window = sensor_groups.rolling(hours, min_periods=hours)

        # Sonuçların indeksinde grup ve satır numarası var.
        # droplevel(0) grup numarasını kaldırır, ölçümün satır numarası kalır.
        means = window.mean().droplevel(0)
        standard_deviations = window.std().droplevel(0)

        for sensor in SENSORS:
            # Ortalama sensörün seviyesini, standart sapma dalgalanmasını gösterir.
            features[f"{sensor}_mean_{hours}h"] = means[sensor]
            features[f"{sensor}_std_{hours}h"] = standard_deviations[sensor]

    # 4. İlk 23 ölçümde veya eksik sensör verisinde 24 saatlik özetler boş kalır.
    # Yalnızca tüm özetleri hesaplanabilen saatleri kullan.
    features = features.dropna()

    # 5. Her ölçüme makinenin yaşını ve modelini ekle.
    # Bir makinenin çok sayıda ölçümü, makineler tablosunda tek satırı olmalı.
    features = features.merge(
        machines[["machineID", "age", "model"]],
        on="machineID",
        how="left",
        validate="many_to_one",
    )
    ages_present = features["age"].notna().all()
    models_known = features["model"].isin(MACHINE_MODELS).all()
    if not ages_present or not models_known:
        raise ValueError("Her makine için yaş ve geçerli bir model türü gerekli.")

    # 6. Makinenin kendi modeline 1, diğerlerine 0 yaz.
    # Örneğin model3 için dört sütundaki değerler sırasıyla 0, 0, 1, 0 olur.
    for model in MACHINE_MODELS:
        features[model] = (features["model"] == model).astype(int)

    return features.drop(columns="model")
