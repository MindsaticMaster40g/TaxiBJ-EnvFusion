# TaxiBJ EnvFusion

4BYTE.exe · Sakarya Uygulamalı Bilimler Üniversitesi · Görüntü İşleme

Dört yarım saatlik giriş ve çıkış haritasından sonraki 30, 60, 90 ve 120 dakikayı tahmin ediyoruz. M1 yalnızca akışı kullanır. M2 meteoroloji ve tatil bilgisini ekler. M3 akış farkı ve çevresel bağlamı FiLM ile, M4 aynı bilgileri çapraz dikkat ile işler.

## Windows x64 ile hızlı başlangıç

GitHub'da **Code → Download ZIP** seçin. Arşivin tamamını kısa ve yazılabilir bir klasöre çıkarın. `Demo.bat` dosyasına çift tıklayın. İlk çalıştırmada internet gerekir. Başlatıcı Python 3.13, CPU paketleri ve Node.js 24'ü proje içinde hazırlar, arayüzü derler ve iki gerçek model yüklendiğinde [tahmin ekranını](http://localhost:8000/forecast) açar. Konsolu açık tutun, kapatmak için Ctrl+C kullanın.

20736 örneğinde M1 veya M3 seçin. `.\Demo.bat --check` tarayıcı açmadan arayüz dosyalarını ve iki gerçek tahmini sınar. Port 8000 doluysa normal açılıştan önce eski sunucuyu kapatın. Demo için ayrıca eğitim ve CUDA kurulumu gerekmez.

## Eğitim ortamı

Windows x64, PowerShell 7, Python 3.13 ve CUDA 12.8 uyumlu NVIDIA ortamıyla çalıştık. Aşağıdaki komutları deponun kökünde çalıştırın. Kod ve belgeleri UTF-8 olarak açın.

~~~powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install onnx==1.23.2 onnxruntime==1.32.0
~~~

## Deneyleri tekrarlama

1. [TaxiBJ veri tanımındaki](https://github.com/TolicWang/DeepST/blob/master/data/TaxiBJ/README.md) dört akış dosyasını, meteoroloji ve tatil dosyalarını temin edin. [Veri hazırlama](docs/setup.md) adımlarını uygulayın. Tam veri seti ve eğitime devam kayıtları ayrı tutulur. Demo için tek örnek, ölçek, tatil takvimi ve iki tahmin ağırlığı depodadır.
2. [Eğitim komutlarından](docs/training.md) istenen modeli ve tohumu seçin. Ana kıyas için M1 ve M3'ü 42 tohumuyla ayrı eğitin. M4 QAT eğitimi, M4 tohum 42 kaydından sonra çalışır.
3. [Değerlendirmeyi](docs/testing.md) önce M1 tohum 42 ile başlatın. [Protokol](docs/experiments.md) ortak bölmeleri ve doğrulama kuralını verir.
4. [M4 dışa aktarımından](docs/setup.md) sonra [CPU ölçümlerini](docs/benchmark.md) her sürüm için ayrı işlemde çalıştırın.

## Etkileşimli demo

`Demo.bat`, `demo/weights` altındaki M1 ve M3 tohum 42 ağırlıklarını kullanır. Kendi eğitiminizden üretilen `weights` kayıtları için [örnek ve arayüz kurulumu](docs/setup.md) bölümünü izleyin.

Gerçek gözlem modunda iki model aynı örneği kullanır. Varsayımsal havada gerçek hedefe göre puanlama yapılmaz. M4 çevrimdışı değerlendirilir. Bu başlatıcı fotoğraf ve videoyu kapalı tutar. [API sözleşmesi](docs/integration.md) haritaları ve hava alanlarını açıklar.

## Deney kayıtları

- [Sekiz eğitim ve test](evidence/runs.json) · [M1 ve M3 alt grupları](evidence/m1_vs_m3.json) · [M4 işlemci karşılaştırması](evidence/cpu.json)
- Aynı 1263 test penceresi üzerinde M1 ve M3 için ham MAE sırasıyla 14,9918 ve 13,8889'dur. Bu kıyas tek tohuma aittir. M4'ün üç eşleştirilmiş koşusu keşifseldir.
- Ortak pencere özeti, sıralı kimlik listesinin Python `json.dumps` ile kodlanan baytlarının SHA-256 değeridir. Her kayıt deneyde kullanılan modele ve veri bölümüne bağlıdır.
