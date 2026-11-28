# FleetGuard
IoT simülasyonu destekli, maliyet odaklı kestirimci bakım sistemi.

## Ekip ve İş Bölümü

Her üye projenin çekirdek kodunda bir modülün sahibidir ve kendi modülünün testlerini yazar.

| Üye | Sorumlu olduğu modüller | Kod dosyaları |
|---|---|---|
| Selim Bakır | Veri analizi, etiketleme, özellik mühendisliği, model eğitimi ve değerlendirme | `notebooks/01_eda.ipynb`, `notebooks/02_model.ipynb`, `common/features.py`, `tests/test_features.py` |
| Efe Arda Dakes | FastAPI sunucusu, araç başına veri tamponu, SQLite veri katmanı, model entegrasyonu, repo yönetimi | `api/main.py`, `api/db.py`, `api/model_service.py`, `tests/test_api.py` |
| Nazlı Hilal Irmak | IoT simülatörü, maliyet odaklı bakım öncelik algoritması, dashboard veri katmanı ve arayüzü | `simulator/simulator.py`, `api/priority.py`, `tests/test_priority.py`, `dashboard/api_client.py`, `dashboard/app.py` |

**Branch'ler:**
- Selim: `feature/model`
- Efe: `feature/api`
- Nazlı: `feature/simulator-dashboard`

**Ortak işler:** API sözleşmesi, rapor ve sunum birlikte hazırlanır. Her Pull Request'i yazan dışında bir üye inceler.

## Veri
Kaggle "Microsoft Azure Predictive Maintenance" setindeki 5 CSV, data/raw/ klasörüne konur.

## API Sözleşmesi

Bu bölüm simülatör, API, model ve dashboard arasındaki veri formatını tanımlar.
Bir alanı değiştirmeden önce ekibe haber verin ve bu bölümü güncelleyin.

### 1. POST /telemetry (Simülatör → API)

Simülatör her saatlik kaydı bu formatta gönderir:

```json
{
  "machineID": 1,
  "datetime": "2015-01-01T06:00:00",
  "volt": 176.2,
  "rotate": 418.5,
  "pressure": 113.1,
  "vibration": 45.1
}
```

API bu formatta cevap döner:

```json
{
  "machine_id": 1,
  "last_seen": "2015-01-01T06:00:00",
  "health_score": 72,
  "failure_prob": 0.28,
  "component": "comp2",
  "priority_score": 21,
  "expected_cost": 21000,
  "level": "yellow"
}
```

| Alan | Tür | Açıklama |
|---|---|---|
| machine_id | int | Makine numarası |
| last_seen | string | Son kaydın zamanı (ISO formatı) |
| health_score | int | 0-100, yüksek = sağlıklı |
| failure_prob | float | 0-1, önümüzdeki 24 saatte arıza olasılığı |
| component | string | Arızalanması beklenen bileşen: none, comp1, comp2, comp3, comp4 |
| priority_score | int | 0-100, yüksek = önce bakım yapılmalı |
| expected_cost | int | Beklenen maliyet (TL) |
| level | string | red, yellow, green |

### 2. GET /vehicles (Dashboard → API)

Tüm makinelerin son durumunu döner. Her eleman yukarıdaki cevap formatındadır.
Liste `priority_score`'a göre büyükten küçüğe sıralıdır.

### 3. GET /alarms?limit=20 (Dashboard → API)

Son sarı ve kırmızı alarmları en yeniden eskiye doğru döner.

```json
[
  {"id": 15, "machine_id": 7, "ts": "2015-03-02T14:00:00",
   "level": "red", "component": "comp1", "failure_prob": 0.81,
   "priority_score": 74, "expected_cost": 133650}
]
```

### 4. GET /vehicles/{id}/history (Dashboard → API)

Bir makinenin son 24 telemetri kaydını, POST /telemetry formatında, eskiden yeniye doğru döner.

---

### Model ↔ API anlaşması (Selim ↔ Efe)

- Özellikler `common/features.py` içindeki tek bir fonksiyonla hesaplanır. Selim yazar, Efe API'de aynı fonksiyonu kullanır.
- İlk sürümdeki özellikler:
  - Her sensör için 3 ve 24 saatlik kayan ortalama ve standart sapma
  - Makinenin modeli (one-hot) ve yaşı
- Model dosyaları: `models/model.pkl` ve `models/features.json` (GitHub'a konmaz, Drive'dan paylaşılır)
- Model çıktısı: `predict_proba` ile şu sırada 5 olasılık döner: `[none, comp1, comp2, comp3, comp4]`
- Bir makinenin tamponunda 24 kayıt birikmeden model çalıştırılmaz. O süre içinde seviye green döner.

### Öncelik fonksiyonu anlaşması (Nazlı ↔ Efe)

- Dosya: `api/priority.py`, fonksiyon: `compute_priority(probs)`
- Girdi: bileşen olasılıkları sözlüğü

```python
{"none": 0.72, "comp1": 0.03, "comp2": 0.20, "comp3": 0.04, "comp4": 0.01}
```

- Çıktı: şu alanları içeren sözlük

```python
{
    "health_score": 72,
    "failure_prob": 0.28,
    "component": "comp2",
    "priority_score": 21,
    "expected_cost": 21000,
    "level": "yellow"
}
```

- Efe modelden gelen olasılıklarla bu fonksiyonu çağırır ve sonucu API cevabına koyar.
- Maliyet tablosu ve formül Nazlı tarafından aşağıya eklenecek.

### Maliyet tablosu ve öncelik formülü

(Nazlı dolduracak)