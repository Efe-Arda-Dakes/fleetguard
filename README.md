# FleetGuard
IoT simülasyonu destekli, maliyet odaklı kestirimci bakım sistemi.

## Ekip ve İş Bölümü

Her üye projenin çekirdek kodunda bir modülün sahibidir ve kendi modülünün testlerini yazar.

| Üye | Sorumlu olduğu modüller | Kod dosyaları |
|---|---|---|
| Selim Bakır | Veri analizi, etiketleme, özellik mühendisliği, model eğitimi ve değerlendirme; panelde araç detayı ekranı (sağlık göstergesi, normal aralık bantlı sensör grafikleri) | `notebooks/01_eda.ipynb`, `notebooks/02_model.ipynb`, `common/features.py`, `common/sensor_stats.py`, `dashboard/tab_detail.py`, `tests/test_features.py`, `tests/test_tab_detail.py` |
| Efe Arda Dakes | FastAPI sunucusu, araç başına veri tamponu, SQLite veri katmanı, model entegrasyonu, repo yönetimi; panelin teması, sekme yapısı ve filo özeti (özet kartları, filo durum çubuğu, dikkat gerektiren araçlar) | `api/main.py`, `api/db.py`, `api/model_service.py`, `tests/test_api.py`, `dashboard/app.py`, `dashboard/ui.py`, `dashboard/tab_fleet.py`, `.streamlit/config.toml`, `scripts/run_demo.py`, `tests/test_run_demo.py` |
| Nazlı Hilal Irmak | IoT simülatörü, maliyet odaklı bakım öncelik algoritması, dashboard veri katmanı; panelde bakım öncelik tablosu, durum filtresi ve alarmlar ekranı | `simulator/simulator.py`, `api/priority.py`, `tests/test_priority.py`, `dashboard/api_client.py`, `dashboard/fleet_table.py`, `dashboard/tab_alarms.py`, `tests/test_dashboard.py` |

**Branch'ler:**
- Selim: `feature/model`
- Efe: `feature/api`
- Nazlı: `feature/simulator-dashboard`

**Ortak işler:** API sözleşmesi, rapor ve sunum birlikte hazırlanır. Her Pull Request'i yazan dışında bir üye inceler.

## Veri

Kaggle "Microsoft Azure Predictive Maintenance" setindeki 5 CSV, `data/raw/` klasörüne konur.

## Kurulum

Windows PowerShell'de, repo kökünde:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Ardından:

1. **Veri:** Kaggle'dan indirilen 5 CSV dosyasını (`PdM_telemetry.csv`, `PdM_errors.csv`, `PdM_maint.csv`, `PdM_failures.csv`, `PdM_machines.csv`) `data/raw/` klasörüne koyun.
2. **Model:** Drive'daki fleetguard klasöründen `model.pkl` ve `features.json` dosyalarını indirip `models/` klasörüne koyun.

Veri ve model dosyaları GitHub'a gönderilmez (`.gitignore`).

## Çalıştırma

Araç 52 demosunu tek komutla başlatmak için `python scripts/run_demo.py` yeterlidir (ayrıntılar: [Demo senaryosu](#demo-senaryosu)).

Sistemi elle çalıştırmak için üç ayrı terminalde, sırasıyla API, panel ve simülatör başlatın. Her terminalde sanal ortam aktif olmalı ve repo kökünde olunmalı.

### API ve veritabanı

```powershell
uvicorn api.main:app --reload
```

Arayüz dokümantasyonu: http://127.0.0.1:8000/docs

- Araç durumları ve alarmlar repo kökündeki `fleetguard.db` (SQLite) dosyasında tutulur. Dosya API ilk açıldığında otomatik oluşturulur ve GitHub'a gönderilmez.
- Verileri sıfırlamak için API'yi durdurup `fleetguard.db` dosyasını silin.
- Eski veritabanları açılışta güncellenir; güncelleme için veritabanını silmek gerekmez.
- Her makinenin son 24 telemetri kaydı bellekteki bir tamponda tutulur. API yeniden başlatıldığında tampon boşalır, simülatör çalıştıkça yeniden dolar.
- Tahmin, Selim'in eğittiği XGBoost modeliyle yapılır. Makine bilgileri `data/raw/PdM_machines.csv` dosyasından okunur.
- `models/model.pkl`, `models/features.json` ve `data/raw/PdM_machines.csv` dosyalarından biri yoksa API geçici bir kurala döner: Her bileşen için ilişkili sensörün son 3 saatlik ortalamasının normalden sapmasına bakılır (comp1: volt, comp2: rotate, comp3: pressure, comp4: vibration).
- API açılırken hangisinin kullanıldığını terminale yazar.
- Tahmin için her makinenin son 24 saatlik kesintisiz verisi gerekir. API yeniden başlatıldıktan ya da simülatör yeniden başlatıldıktan sonra her araç yaklaşık 24 simüle saat boyunca "veri bekleniyor" durumunda kalır.

### Simülatör ve panel

API çalışırken repo kökünde:

```powershell
streamlit run dashboard/app.py
python simulator/simulator.py --machines 10 --interval 1 --start 2015-06-10
```

Belirli bir makine için `--machine-ids 20` kullanılabilir. Örneğin EDA'da incelenen 20 numaralı makine için `--start 2015-01-01T06:00:00 --machine-ids 20` ile 4 Ocak 2015 saat 06.00'daki arızadan üç gün öncesinden başlanabilir. Alarm geçişleri modelin sonucuna bağlıdır, garanti edilmez.

### Demo senaryosu

Kurulum bölümündeki veri ve eğitilmiş model dosyalarını yerleştirin. Açık bir API varsa kapatın, ardından repo kökünde:

```powershell
python scripts/run_demo.py
```

Betik `fleetguard.db` dosyasını siler, API'yi ve paneli başlatır, ardından araç 52 için simülatörü çalıştırır. Demo yaklaşık 2 dakika sürer. Hepsini kapatmak için Ctrl+C'ye basın.

Simülatörü elle çalıştırmak isterseniz, API ve panel açıkken ayrı bir terminalde:

```powershell
python simulator/simulator.py --machine-ids 52 --start 2015-12-28T00:00:00 --max-hours 55 --interval 2
```

İlk 24 kesintisiz saatlik kayıt birikene kadar panelde **veri bekleniyor** gösterilir. Modelin bu senaryoda beklenen sonuçları: 29 Aralık 2015 05:00'te `comp4` için sarı alarm, 06:00'da kırmızı alarmdır. Veri setindeki gerçek `comp4` arızası 30 Aralık 2015 saat 06:00'dadır. API geçici kuralla çalışıyorsa alarm sonuçları farklı olabilir.

### Testler

Repo kökünde bütün testler:

```powershell
pytest
```

Tek bir dosyayı çalıştırmak için örneğin:

```powershell
pytest tests/test_priority.py
pytest tests/test_simulator_api_integration.py
```

Model dosyası `models/` klasöründe yoksa modelle ilgili test atlanır (skipped).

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
  "level": "yellow",
  "history_count": 24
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
| history_count | int | Tampondaki kesintisiz saatlik kayıt sayısı (0–24). 24'ten azsa tahmin yapılmaz: araç yeşil, skorlar 0 döner. Panel bu durumda "veri bekleniyor" gösterir. |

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

### Maliyet tablosu ve öncelik formülü

Tutarlar veri setinden gelmez; proje için varsayımsal TL değerleridir.

| Bileşen | Onarım maliyeti | Çekici maliyeti | Toplam |
|---|---:|---:|---:|
| comp1 | 150.000 | 30.000 | 180.000 |
| comp2 | 75.000 | 30.000 | 105.000 |
| comp3 | 40.000 | 30.000 | 70.000 |
| comp4 | 8.000 | 0 | 8.000 |

Arıza olasılığı `1 - P(none)`, sağlık skoru `100 × P(none)` olarak hesaplanır. Beklenen maliyet, her bileşenin olasılığı ile toplam maliyetinin çarpımlarının toplamıdır. Öncelik skoru beklenen maliyetin 180.000 TL'ye oranının 100 ile çarpılmasıyla bulunur. Arıza olasılığı en az 0,70 veya öncelik skoru en az 50 ise kırmızı; değilse olasılık en az 0,30 ise sarı; diğer durumlarda yeşildir.