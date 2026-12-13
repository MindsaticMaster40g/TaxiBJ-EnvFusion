# TaxiBJ deney protokolü — V2

## Deney kapsamı
- 42 tohumunda M1, M2, M3 ve M4 eğitildi ve ölçüldü. İlk ana karşılaştırma M1 ile M3 arasındadır. Dört modelin ablasyonu bu ortak tohumla raporlanır.
- M4, 42 tohumundaki genel test hataları görüldükten sonra ek karşılaştırma için seçildi. Aynı test kümesi kullanıldığı için bu karşılaştırma keşifseldir.
- Yalnızca M1 ve M4 için 43 ve 44 tohumlarında dört ek eğitim tamamlandı. 42 ile birlikte her model için üç koşu tamamlandı.

## Ortak veri
- M1 yalnızca geçmiş akışı alır. M2 buna 19 meteoroloji özelliği ve tatil bilgisini ekler.
- M3 ve M4 akış farkını model içinde hesaplar. Hava, takvim ve risk bilgilerini M3 FiLM ile, M4 çapraz dikkat ile birleştirir.
- Her pencerede 30 dakika aralıklı 4 geçmiş ve 4 hedef harita vardır. X ve Y boyutu `[B,4,2,32,32]`, kanal sırası giriş ve çıkıştır.
- Tahmin anından sonraki hava ölçümleri ve hedefler girdi olarak kullanılmaz. Ölçekler yalnızca eğitimden öğrenilir.
- Son 28 gün test, önceki 14 gün doğrulama, daha eski dönem eğitimdir. Kesintili ve sınır aşan pencereler dışlanır.
- Ortak pencere sayıları `train=20071`, `validation=665`, `test=1263`. Dört modelde aynı pencere kimlikleri kullanılır.

## Sabit eğitim ayarları
- Her koşu sıfırdan başlar. Model kurulmadan önce `set_seed(seed)` çağrılır. Dönen üreteç eğitim yükleyicisine verilir. Yalnızca eğitim verisi karıştırılır.
- Ortak SwinLSTM-B ayarları `dim=64`, `num_heads=4`, `depth=12`, `window_size=4`. Hesaplama CUDA üzerinde FP32 ile yapılır.
- Tüm modellerde `batch_size=32`, `num_workers=0`, `drop_last=False`. Son küçük grup da örnek sayısına göre hesaba katılır.
- AdamW için `lr=0.0003`, `betas=(0.9, 0.999)`, `eps=1e-8`, `weight_decay=0.01`. Öğrenme oranı sabit kalır.
- Kayıp, normalize akışta ortalama L1 + ortalama MSE toplamıdır. Dört ufuk ve iki kanal eşit ağırlıktadır.
- Her koşuda 10 epoch × 628 güncelleme = 6280 güncelleme yapılır. Her epoch sonunda 21 doğrulama grubu işlenir. Erken durdurma uygulanmaz.

## Kısa kontrol ve kayıt
- Kısa kontrolde `seed=42` ile ilk 128 eğitim ve ilk 64 doğrulama penceresi kullanılır. Bütçe 3 epoch × 4 güncellemedir.
- Kayıplar sonlu olmalı. İlk ve son epoch eğitim kayıpları karşılaştırılır. Düşüş yoksa sonuç incelenir.
- Kısa koşu ayrı tutulur. Ana eğitim kısa koşu ağırlıklarını devralmaz. Her koşu ayrı başlatılır.
- Ana kayıtlar `weights/<model>/seed_<s>/` altına, kısa kayıtlar `weights/<model>/pilot/seed_<s>/` altına yazılır.
- `last.pt` son tamamlanan epoch'u saklar. `best.pt` doğrulama kaybı en düşük modeli saklar, eşitlikte ilk kayıt korunur.
- Gerçek komut, ayarlar, süre, epoch kayıpları ve seçilen epoch kısa koşuda `results/validation/`, ana koşuda `results/experiments/` altında tutulur.

## Değerlendirme
- Her koşuda doğrulama kaybıyla seçilen `best.pt` test edilir. Pencere kimlikleri ve hedefler eşleşmeden kıyas yapılmaz.
- Ham akışta +30, +60, +90, +120 dakika, kanal ve genel MAE/RMSE raporlanır. Genel RMSE için tüm hata karelerinin ortalamasının karekökü alınır.
- SSIM, zirve saat ve olumsuz hava sonuçları ayrıca verilir. M0 ile kare başına MSE ancak ölçek ve indirgeme eşleşirse kıyaslanır.
- 42 tohumunda her adayın hatasından M1 hatası çıkarılır. Negatif fark adayın daha düşük hata verdiğini gösterir.
- Ek karşılaştırmada 42, 43 ve 44 için M4 − M1 farkı ayrı ayrı verilir. Eksik çiftler belirtilir. Üç çift tamamlanınca M1, M4 ve farkları için ortalama ± örnek standart sapması raporlanır.
- Günlük hatalar yalnızca betimsel olarak özetlenir. Günler bağımsız eğitim tekrarı sayılmaz.
- Teslim süresi nedeniyle V1’deki beş tohum (42–46) hedefi daraltıldı. Ödev 1’deki eşleştirilmiş t-testi ve Wilcoxon işaretli sıralar testi (α = 0,05) V2’de uygulanmaz. İstatistiksel anlamlılık iddia edilmez.
