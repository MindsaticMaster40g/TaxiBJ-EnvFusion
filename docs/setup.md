# Yeniden üretim adımları

Komutlar proje kökünde PowerShell 7 içindir. Veri, ağırlık ve sonuç klasörlerinin boş olduğu yeni bir çalışma alanı kullanın. Paketleri önce ana README üzerinden kurun.

## Veri hazırlama

Veri kaynağı [DeepST TaxiBJ](https://github.com/TolicWang/DeepST/tree/master/data/TaxiBJ) dizinidir. Erişim ve kullanım koşullarını veri sahibinden kontrol edin. Aşağıdaki altı dosyayı data/raw/TaxiBJ klasörüne yerleştirin.

- BJ13_M32x32_T30_InOut.h5
- BJ14_M32x32_T30_InOut.h5
- BJ15_M32x32_T30_InOut.h5
- BJ16_M32x32_T30_InOut.h5
- BJ_Meteorology.h5
- BJ_Holiday.txt

~~~powershell
@'
import json
from pathlib import Path
import numpy as np
from traffic_model.config import PROCESSED_DIR as out
from traffic_model.data.calendar import load_holidays
from traffic_model.data.flows import load_flows
from traffic_model.data.prepare import prepare_data
from traffic_model.data.weather import load_weather

flows, codes = load_flows()
data = prepare_data(flows, codes, load_weather(), load_holidays())
sections = data["splits"]
take = np.concatenate(list(sections.values()))
lengths = [len(rows) for rows in sections.values()]
assert lengths == [20071, 665, 1263]
ids = np.arange(len(take))
splits = np.split(ids, np.cumsum(lengths)[:-1])
out.mkdir(parents=True, exist_ok=True)
np.savez(out / "windows.npz", windows=data["windows"][take],
         flows=data["flows"], codes=codes, window_ids=ids)
np.savez(out / "splits.npz", **dict(zip(sections, splits)))
np.savez(out / "context.npz", context=data["context"][take], window_ids=ids)
(out / "scaler.json").write_text(json.dumps(data["scaler"]), encoding="utf8")
Path("results/experiments").mkdir(parents=True, exist_ok=True)
print(lengths)
'@ | .\.venv\Scripts\python.exe -B -
~~~

Eğitim ve test için ana README'deki bağlantıları izleyin. Kayıtlardaki çıktı dosyaları varsa bazı test komutları mevcut ölçümü korumak için durur.

## M4 dışa aktarımı

~~~powershell
@'
from pathlib import Path
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.models.envfusion.cross_attention import M4
from traffic_model.optimization.export import export_fp32
from traffic_model.training.checkpoint import load_checkpoint

model = M4()
load_checkpoint("weights/m4/seed_42/best.pt", model)
sample = TaxiBJDataset("train", with_context=True)[0]
target = Path("weights/optimized/m4_seed_42_fp32.onnx")
target.parent.mkdir(parents=True, exist_ok=True)
_, delta = export_fp32(model, sample["x"][None], sample["context"][None], target=target)
print(delta)
'@ | .\.venv\Scripts\python.exe -B -
~~~

## Demo örneği

İlk test kesiti 20736'dır. Aşağıdaki komut yalnızca yerel demo için geçmişi ve puanlama hedeflerini aynı servis dosyasında saklar. Hedefler tahmin işlevine iletilmez.

~~~powershell
@'
import hashlib, json
from datetime import datetime
from pathlib import Path
from traffic_model.data.weather import load_weather
from traffic_model.inference.samples import prepare_sample
from traffic_model.inference.adapter import WEATHER_CATEGORIES

samples = Path("data/taxibj_samples")
samples.mkdir(exist_ok=True, parents=True)
past, future = prepare_sample(0)
assert past["window_id"] == future["window_id"] == 20736
def frames(part, field):
    return [dict(timestamp=t, channels=x)
            for t, x in zip(part["timestamps"], part[field], strict=True)]

weather = load_weather()
observations = []
for t in past["timestamps"]:
    v = weather[datetime.fromisoformat(t)]
    observations.append(dict(timestamp=t, category=WEATHER_CATEGORIES[v[2:].argmax()],
                             temperature_c=float(v[0]), wind_speed_ms=float(v[1])))
record = dict(id="20736", source="TaxiBJ", title="TaxiBJ | 2016-03-14 01.30 (UTC+8)",
              history=frames(past, "history"), actual=frames(future, "actual"),
              context=dict(weather_history=observations))
content = json.dumps(record, allow_nan=False).encode()
(samples / "20736.json").write_bytes(content)
manifest = {"version": 1, "files": {"20736.json": hashlib.sha256(content).hexdigest()}}
(samples / "manifest.json").write_text(json.dumps(manifest), encoding="utf8")
'@ | .\.venv\Scripts\python.exe -B -
~~~

## Arayüz ve API

Node.js 24 ve npm 11 ile üretim derlemesi test edildi. Taşınabilir Node kullanıyorsanız bu terminalin PATH değişkenine Node klasörünü ekleyin.

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r demo\traffic-backend\requirements.txt
Push-Location demo\trafficai-frontend
npm.cmd ci --include=dev --no-audit --no-fund
npm.cmd run build
Pop-Location
.\.venv\Scripts\python.exe -B demo\run.py
~~~

Uygulama yalnızca yerel 8000 portunu dinler. Bu komut kendi eğittiğiniz modeller için `weights` altındaki `seed_42/best.pt` dosyalarını okur. Sunucu hazırken [tahmin ekranını](http://localhost:8000/forecast) açın. Hazır demo için kökteki `Demo.bat` yeterlidir.
