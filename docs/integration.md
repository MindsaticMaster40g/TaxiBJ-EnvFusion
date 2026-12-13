# TaxiBJ tahmin bağlantısı — v1.2
Bu belge frontend 1.2 ve backend v1.2 paketlerindeki mevcut sözleşmeyi esas alır.
Kaynaklar `src/types/api.ts`, `src/services/traffic.ts`, `Forecast.tsx`, `app/ai/real.py`, `app/schemas.py` ve `app/services/flow.py` dosyalarıdır.

## İstemci ve servis
- `GET /v1/flow/models` model hazır olma durumunu, hava kategorilerini ve senaryoları bildirir.
- `GET /v1/flow/samples` ve `GET /v1/flow/samples/{sample_id}` örnekleri listeler ve getirir.
- `GET /v1/flow/scenarios` desteklenen senaryoları döndürür.
- `POST /v1/flow/forecast` için arayüz `model`, `sample_id` ve gerekirse `context` gönderir.
- `sample_id` ile birlikte `history`, `actual` veya `weather_history` gönderilmez.
- Doğrudan istekte her harita `timestamp` ve `channels` taşır. M1 için zaman damgası isteğe bağlıdır.
- M3 için dört geçmiş saat dilimi ve her biriyle eşleşen dört hava gözlemi gerekir. Aralık 30 dakikadır.
- Gözlemler `timestamp`, `category`, `temperature_c`, `wind_speed_ms` içerir. Takvim Pekin saatiyle hesaplanır.
- `observed` dört gözlemi korur. `scenario` yalnızca son gözlemin hava değerlerini değiştirir.
- `actual` sadece hata hesabına girer. Senaryoda `metrics` ve hata haritaları boş kalır.

## Python bağlantısı
- Backend ortamı proje kökünü Python arama yolunda görmelidir. Tahmin paketi `MODEL_PACKAGE_FLOW=traffic_model.inference.adapter` ile seçilir.
- `MODEL_WEIGHTS_DIR` proje içindeki `weights` klasörünü gösterir. Model ayarları `MODEL_BACKEND_FORECAST_M1=real` ve `MODEL_BACKEND_FORECAST_M3=real` olur.
- `load_flow(model_id, weights_dir)` ilgili modelin `<model_id>/seed_42/best.pt` kaydını yükler ve sürüm bilgisini sağlar.
- `forecast_flow(handle, history, timestamps, context)` ham geçmişi alır. M1 ek tablo kullanmaz.
- `data/processed/scaler.json` eğitim ölçeğini, `data/raw/TaxiBJ/BJ_Holiday.txt` M3 tatil bilgisini sağlar.
- Model çıktısında `horizons_minutes` sırasıyla 30, 60, 90, 120 olur. `maps` ile geçmişin biçimi `[4][2][32][32]`, ölçeği `raw_flow`, kanal sırası `inflow`, `outflow` olur.
- M3 adaptörü `context_used` içinde kullanılan gözlemleri ve `is_holiday` değerini verir. HTTP yanıtında `context_used` mantıksaldır ve ayrıntılar `context` içindedir.
- Backend `forecasts`, `model_backend`, `model_version` ve `inference_ms` alanlarını üretir. Arayüz `mock` ve `real` sonuçlarını ayırır.

## Uyumluluk sınırları
- Her iki paket de yalnızca `m1` ve `m3` kabul eder. Çevrimdışı M4 tahmini M3 adıyla sunulamaz.
- 20736 yerel örneğinin geçmişi, hedefleri ve işlenmiş bağlamı ayrıdır. Backend tek dosyada zamanlı haritalar ile ham hava geçmişi ve manifestte `files` altında SHA-256 bekler.
- Bu dönüştürmeyi demo örneği hazırlama komutu yapar. Ekip paketindeki sentetik örnekler TaxiBJ deney sonucu sayılmaz.
- [TaxiBJ kategori sırası](https://github.com/TolicWang/DeepST/blob/master/data/TaxiBJ/README.md) kullanılır. Kaynak rüzgâr birimini belirtmediğinden `wind_speed_ms` sayısal değeri dönüştürülmeden alınır.
