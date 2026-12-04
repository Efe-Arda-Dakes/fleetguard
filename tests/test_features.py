"""Küçük örneklerle model girdilerini kontrol et.

Her testte örnek veriyi hazırla, build_features fonksiyonunu çalıştır
ve çıkan sonucu beklenen değerle karşılaştır.
"""

import pandas as pd
import pytest

from common.features import build_features


MACHINES = pd.DataFrame({
    "machineID": [1, 2],
    "age": [5, 12],
    "model": ["model1", "model3"],
})


def sample_readings(hours=24):
    # Dönüş hızı 1'den başlar ve her saat bir artar. Diğer sensörler sabittir.
    return pd.DataFrame({
        "machineID": 1,
        "datetime": pd.date_range("2015-01-01", periods=hours, freq="h"),
        "volt": 170.0,
        "rotate": range(1, hours + 1),
        "pressure": 100.0,
        "vibration": 40.0,
    })


def test_first_complete_window():
    """24. ölçümde çıkan ilk satır, elle yaptığımız hesapla aynı mı?"""
    readings = sample_readings()
    result = build_features(readings, MACHINES)

    assert len(result) == 1
    row = result.iloc[0]
    assert row["datetime"] == readings["datetime"].iloc[-1]

    # 22, 23 ve 24'ün ortalaması 23, örneklem standart sapması 1'dir.
    assert row["rotate_mean_3h"] == 23
    assert row["rotate_std_3h"] == 1

    # 1'den 24'e kadar sayıların ortalaması 12,5'tir. Sabit voltaj hiç dalgalanmaz.
    assert row["rotate_mean_24h"] == 12.5
    assert row["volt_std_24h"] == 0


def test_machines_are_kept_separate():
    """Ölçümler karışık sırada gelse de her makine için doğru sonuç çıkıyor mu?"""
    first = sample_readings()
    second = first.assign(machineID=2, rotate=500)
    readings = pd.concat([first, second])
    readings = readings.sample(frac=1, random_state=42)
    result = build_features(readings, MACHINES)

    # İlk makinede dönüş hızı 1'den 24'e çıkar. İkinci makinede hep 500'dür.
    assert result["machineID"].tolist() == [1, 2]
    assert result["rotate_mean_24h"].tolist() == [12.5, 500]
    assert result["age"].tolist() == [5, 12]
    assert result["model3"].tolist() == [0, 1]


def test_api_window_matches_training_row():
    """25. ölçüm için eğitimde ve API'de aynı girdiler hesaplanıyor mu?"""
    readings = sample_readings(26)
    training = build_features(readings, MACHINES)
    # İlk sonuç 24. ölçüme, ikinci sonuç 25. ölçüme aittir.
    training_row = training.iloc[1]

    # API'yi örnekle. İlk 25 ölçümün son 24'ünü al ve tarihleri metne çevir.
    history = readings.head(25).tail(24).copy()
    history["datetime"] = history["datetime"].dt.strftime("%Y-%m-%dT%H:%M:%S")
    live = build_features(history, MACHINES.head(1))
    live_row = live.iloc[0]

    # Satır numaraları farklı olabilir. Sütunlar ve değerler aynı olmalı.
    # Böylece 26. ölçümün önceki saatin hesabını etkilemediğini de kontrol ederiz.
    pd.testing.assert_series_equal(training_row, live_row, check_names=False)


def test_missing_hour_restarts_window():
    """Bir saat eksikse yeniden 24 ardışık ölçüm bekleniyor mu?"""
    # İkinci saat eksik. Ardından 24 yeni ölçüm birikince ilk sonuç çıkar.
    readings = sample_readings(26).drop(index=1)
    result = build_features(readings, MACHINES)
    assert len(result) == 1
    assert result["datetime"].iloc[0] == readings["datetime"].iloc[-1]


def test_duplicate_hour_is_rejected():
    """Aynı makinenin aynı saati iki kez gelirse hata veriliyor mu?"""
    readings = sample_readings()
    repeated = pd.concat([readings, readings.head(1)])

    # Bu testin geçmesi için fonksiyonun beklenen hatayı vermesi gerekir.
    with pytest.raises(ValueError, match="birden fazla ölçüm"):
        build_features(repeated, MACHINES)
