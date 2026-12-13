# Kaydedilen test komutları

Önce M1, tohum 42 değerlendirmesini çalıştırın. Diğer komutlar aynı test sırasını bu kayıtla veya sıra özetiyle doğrular. Her Python bloğunu PowerShell 7 ile ayrı çalıştırın. Komutlar 10 dönemlik özgün deneyleri kontrol eder.

## m1_seed_42

~~~powershell
$run = @'
import json
import sys
from pathlib import Path
from time import perf_counter

import torch
from torch.utils.data import DataLoader
from traffic_model.config import PROCESSED_DIR
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.evaluation.evaluate import evaluate
from traffic_model.models.m1.model import M1
from traffic_model.training.reproducibility import set_seed

set_seed(42)
checkpoint = Path('weights/m1/seed_42/best.pt')
output = Path('results/experiments/m1_seed_42_test.json')
scaler = json.loads((PROCESSED_DIR / 'scaler.json').read_text(encoding='utf-8'))
data = TaxiBJDataset('test', with_context=False)
loader = DataLoader(data, batch_size=32, shuffle=False, drop_last=False)
assert len(data) == 1263 and not output.exists()

model = M1().cuda()
start = perf_counter()
result = evaluate(model, loader, checkpoint, scaler)
elapsed = perf_counter() - start
assert result['seed'] == 42 and result['epoch'] == 10
assert result['window_ids'] == data.ids[data.rows].tolist()
result.update(split='test', scale='raw_flow', batch_size=32, n_windows=len(data),
              checkpoint=checkpoint.as_posix(), device=torch.cuda.get_device_name(),
              seconds=elapsed, torch_version=str(torch.__version__), command=sys.orig_argv)
payload = json.dumps(result, indent=2, allow_nan=False)
with output.open('x', encoding='utf-8') as stream:
    stream.write(payload)
saved = json.loads(output.read_text(encoding='utf-8'))
assert saved['window_ids'] == result['window_ids'] and len(set(saved['window_ids'])) == 1263
print(output.resolve(), len(loader), 'batches')
print({k:v for k,v in saved.items() if k not in ('window_ids', 'command')})
'@
.\.venv\Scripts\python.exe -B -u -c $run
~~~

## m1_seed_43

~~~powershell
$run = @'
import hashlib
import json
import sys
from pathlib import Path
from time import perf_counter

import torch
from torch.utils.data import DataLoader
from traffic_model.config import PROCESSED_DIR
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.evaluation.evaluate import evaluate
from traffic_model.models.m1.model import M1
from traffic_model.training.reproducibility import set_seed

set_seed(43)
checkpoint = Path('weights/m1/seed_43/best.pt')
output = Path('results/experiments/m1_seed_43_test.json')
scaler = json.loads((PROCESSED_DIR / 'scaler.json').read_text(encoding='utf-8'))
data = TaxiBJDataset('test', with_context=False)
loader = DataLoader(data, batch_size=32, shuffle=False, drop_last=False)
ids = data.ids[data.rows].tolist()
reference = '0e763229bbc54587c15766960b43bd9aeb3fe6c96d07a67bd648d9a840e9f8f7'
assert hashlib.sha256(json.dumps(ids).encode()).hexdigest() == reference
assert len(ids) == len(set(ids)) == 1263 and not output.exists()
model = M1().cuda()
start = perf_counter()
result = evaluate(model, loader, checkpoint, scaler)
elapsed = perf_counter() - start
assert result['model_name'] == 'M1' and result['seed'] == 43 and result['epoch'] == 10
assert result['window_ids'] == ids and result['best_val_loss'] == 0.011752142496687129
result.update(split='test', scale='raw_flow', batch_size=32, n_windows=len(ids),
              checkpoint=checkpoint.as_posix(), device=torch.cuda.get_device_name(),
              seconds=elapsed, torch_version=str(torch.__version__), command=sys.orig_argv)
payload = json.dumps(result, indent=2, allow_nan=False)
with output.open('x', encoding='utf-8') as stream:
    stream.write(payload)
saved = json.loads(output.read_text(encoding='utf-8'))
assert saved == json.loads(payload)
print(json.dumps({k:v for k,v in saved.items() if k not in ('window_ids', 'command')}))
'@
.\.venv\Scripts\python.exe -B -u -c $run
~~~

## m1_seed_44

~~~powershell
$run = @'
import hashlib
import json
import sys
from pathlib import Path
from time import perf_counter

import torch
from torch.utils.data import DataLoader
from traffic_model.config import PROCESSED_DIR
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.evaluation.evaluate import evaluate
from traffic_model.models.m1.model import M1
from traffic_model.training.reproducibility import set_seed

set_seed(44)
checkpoint = Path('weights/m1/seed_44/best.pt')
output = Path('results/experiments/m1_seed_44_test.json')
scaler = json.loads((PROCESSED_DIR / 'scaler.json').read_text(encoding='utf-8'))
data = TaxiBJDataset('test', with_context=False)
loader = DataLoader(data, batch_size=32, shuffle=False, drop_last=False)
ids = data.ids[data.rows].tolist()
reference = '0e763229bbc54587c15766960b43bd9aeb3fe6c96d07a67bd648d9a840e9f8f7'
assert hashlib.sha256(json.dumps(ids).encode()).hexdigest() == reference
assert len(ids) == len(set(ids)) == 1263 and not output.exists()
model = M1().cuda()
start = perf_counter()
result = evaluate(model, loader, checkpoint, scaler)
elapsed = perf_counter() - start
assert result['model_name'] == 'M1' and result['seed'] == 44 and result['epoch'] == 10
assert result['window_ids'] == ids and result['best_val_loss'] == 0.011743950391454356
result.update(split='test', scale='raw_flow', batch_size=32, n_windows=len(ids),
              checkpoint=checkpoint.as_posix(), device=torch.cuda.get_device_name(),
              seconds=elapsed, torch_version=str(torch.__version__), command=sys.orig_argv)
payload = json.dumps(result, indent=2, allow_nan=False)
with output.open('x', encoding='utf-8') as stream:
    stream.write(payload)
saved = json.loads(output.read_text(encoding='utf-8'))
assert saved == json.loads(payload)
print(json.dumps({k:v for k,v in saved.items() if k not in ('window_ids', 'command')}))
'@
.\.venv\Scripts\python.exe -B -u -c $run
~~~

## m2_seed_42

~~~powershell
$run = @'
import hashlib
import json
import sys
from pathlib import Path
from time import perf_counter

import torch
from torch.utils.data import DataLoader
from traffic_model.config import PROCESSED_DIR
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.evaluation.evaluate import evaluate
from traffic_model.models.envfusion.raw_context import M2
from traffic_model.training.reproducibility import set_seed

set_seed(42)
checkpoint = Path('weights/m2/seed_42/best.pt')
output = Path('results/experiments/m2_seed_42_test.json')
scaler = json.loads((PROCESSED_DIR / 'scaler.json').read_text(encoding='utf-8'))
data = TaxiBJDataset('test', with_context=True)
loader = DataLoader(data, batch_size=32, shuffle=False, drop_last=False)
ids = data.ids[data.rows].tolist()
reference = '0e763229bbc54587c15766960b43bd9aeb3fe6c96d07a67bd648d9a840e9f8f7'
assert hashlib.sha256(json.dumps(ids).encode()).hexdigest() == reference
assert len(ids) == len(set(ids)) == 1263 and not output.exists()
model = M2().cuda()
start = perf_counter()
result = evaluate(model, loader, checkpoint, scaler)
elapsed = perf_counter() - start
assert result['model_name'] == 'M2' and result['seed'] == 42 and result['epoch'] == 10
assert result['window_ids'] == ids
result.update(split='test', scale='raw_flow', batch_size=32, n_windows=len(ids),
              checkpoint=checkpoint.as_posix(), device=torch.cuda.get_device_name(),
              seconds=elapsed, torch_version=str(torch.__version__), command=sys.orig_argv)
payload = json.dumps(result, indent=2, allow_nan=False)
with output.open('x', encoding='utf-8') as stream:
    stream.write(payload)
assert json.loads(output.read_text(encoding='utf-8')) == result
print(output.resolve(), len(loader), 'batches, 1263 unique IDs match M1 and M3 in order')
print({k:v for k,v in result.items() if k not in ('window_ids', 'command')})
'@
.\.venv\Scripts\python.exe -B -u -c $run
~~~

## m3_seed_42

~~~powershell
$run = @'
import json
import sys
from pathlib import Path
from time import perf_counter

import torch
from torch.utils.data import DataLoader
from traffic_model.config import PROCESSED_DIR
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.evaluation.evaluate import evaluate
from traffic_model.models.envfusion.model import M3
from traffic_model.training.reproducibility import set_seed

set_seed(42)
checkpoint = Path('weights/m3/seed_42/best.pt')
output = Path('results/experiments/m3_seed_42_test.json')
m1 = json.loads(output.with_name('m1_seed_42_test.json').read_text(encoding='utf-8'))
scaler = json.loads((PROCESSED_DIR / 'scaler.json').read_text(encoding='utf-8'))
data = TaxiBJDataset('test', with_context=True)
loader = DataLoader(data, batch_size=32, shuffle=False, drop_last=False)
assert m1['model_name'] == 'M1' and m1['split'] == 'test' and m1['scale'] == 'raw_flow'
assert len(data) == 1263 and m1['window_ids'] == data.ids[data.rows].tolist()
assert m1['seed'] == 42 and not output.exists()
model = M3().cuda()
start = perf_counter()
result = evaluate(model, loader, checkpoint, scaler)
elapsed = perf_counter() - start
assert result['seed'] == 42 and result['epoch'] == 10
assert result['window_ids'] == m1['window_ids']
result.update(split='test', scale='raw_flow', batch_size=32, n_windows=len(data),
              checkpoint=checkpoint.as_posix(), device=torch.cuda.get_device_name(),
              seconds=elapsed, torch_version=str(torch.__version__), command=sys.orig_argv)
with output.open('x', encoding='utf-8') as stream:
    json.dump(result, stream, indent=2, allow_nan=False)
saved = json.loads(output.read_text(encoding='utf-8'))
assert saved['window_ids'] == m1['window_ids'] and len(set(saved['window_ids'])) == 1263
print(output.resolve(), len(loader), 'batches, 1263 unique IDs match M1 in order')
print({k:v for k,v in saved.items() if k not in ('window_ids', 'command')})
'@
.\.venv\Scripts\python.exe -B -u -c $run
~~~

## m4_seed_42

~~~powershell
$run = @'
import hashlib
import json
import sys
from pathlib import Path
from time import perf_counter

import torch
from torch.utils.data import DataLoader
from traffic_model.config import PROCESSED_DIR
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.evaluation.evaluate import evaluate
from traffic_model.models.envfusion.cross_attention import M4
from traffic_model.training.reproducibility import set_seed

set_seed(42)
checkpoint = Path('weights/m4/seed_42/best.pt')
output = Path('results/experiments/m4_seed_42_test.json')
scaler = json.loads((PROCESSED_DIR / 'scaler.json').read_text(encoding='utf-8'))
data = TaxiBJDataset('test', with_context=True)
loader = DataLoader(data, batch_size=32, shuffle=False, drop_last=False)
ids = data.ids[data.rows].tolist()
reference = '0e763229bbc54587c15766960b43bd9aeb3fe6c96d07a67bd648d9a840e9f8f7'
assert hashlib.sha256(json.dumps(ids).encode()).hexdigest() == reference
assert len(ids) == len(set(ids)) == 1263 and not output.exists()
model = M4().cuda()
start = perf_counter()
result = evaluate(model, loader, checkpoint, scaler)
elapsed = perf_counter() - start
assert result['model_name'] == 'M4' and result['seed'] == 42 and result['epoch'] == 10
assert result['window_ids'] == ids
result.update(split='test', scale='raw_flow', batch_size=32, n_windows=len(ids),
              checkpoint=checkpoint.as_posix(), device=torch.cuda.get_device_name(),
              seconds=elapsed, torch_version=str(torch.__version__), command=sys.orig_argv)
payload = json.dumps(result, indent=2, allow_nan=False)
with output.open('x', encoding='utf-8') as stream:
    stream.write(payload)
saved = json.loads(output.read_text(encoding='utf-8'))
assert saved == json.loads(payload)
print(json.dumps({k:v for k,v in saved.items() if k not in ('window_ids', 'command')}))
'@
.\.venv\Scripts\python.exe -B -u -c $run
~~~

## m4_seed_43

~~~powershell
$run = @'
import hashlib
import json
import sys
from pathlib import Path
from time import perf_counter

import torch
from torch.utils.data import DataLoader
from traffic_model.config import PROCESSED_DIR
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.evaluation.evaluate import evaluate
from traffic_model.models.envfusion.cross_attention import M4
from traffic_model.training.reproducibility import set_seed

set_seed(43)
checkpoint = Path('weights/m4/seed_43/best.pt')
output = Path('results/experiments/m4_seed_43_test.json')
scaler = json.loads((PROCESSED_DIR / 'scaler.json').read_text(encoding='utf-8'))
data = TaxiBJDataset('test', with_context=True)
loader = DataLoader(data, batch_size=32, shuffle=False, drop_last=False)
ids = data.ids[data.rows].tolist()
reference = '0e763229bbc54587c15766960b43bd9aeb3fe6c96d07a67bd648d9a840e9f8f7'
assert hashlib.sha256(json.dumps(ids).encode()).hexdigest() == reference
assert len(ids) == len(set(ids)) == 1263 and not output.exists()
model = M4().cuda()
start = perf_counter()
result = evaluate(model, loader, checkpoint, scaler)
elapsed = perf_counter() - start
assert result['model_name'] == 'M4' and result['seed'] == 43 and result['epoch'] == 10
assert result['window_ids'] == ids and result['best_val_loss'] == 0.011486956120041528
result.update(split='test', scale='raw_flow', batch_size=32, n_windows=len(ids),
              checkpoint=checkpoint.as_posix(), device=torch.cuda.get_device_name(),
              seconds=elapsed, torch_version=str(torch.__version__), command=sys.orig_argv)
payload = json.dumps(result, indent=2, allow_nan=False)
with output.open('x', encoding='utf-8') as stream:
    stream.write(payload)
saved = json.loads(output.read_text(encoding='utf-8'))
assert saved == json.loads(payload)
print(json.dumps({k:v for k,v in saved.items() if k not in ('window_ids', 'command')}))
'@
.\.venv\Scripts\python.exe -B -u -c $run
~~~

## m4_seed_44

~~~powershell
$run = @'
import hashlib
import json
import sys
from pathlib import Path
from time import perf_counter

import torch
from torch.utils.data import DataLoader
from traffic_model.config import PROCESSED_DIR
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.evaluation.evaluate import evaluate
from traffic_model.models.envfusion.cross_attention import M4
from traffic_model.training.reproducibility import set_seed

set_seed(44)
checkpoint = Path('weights/m4/seed_44/best.pt')
output = Path('results/experiments/m4_seed_44_test.json')
scaler = json.loads((PROCESSED_DIR / 'scaler.json').read_text(encoding='utf-8'))
data = TaxiBJDataset('test', with_context=True)
loader = DataLoader(data, batch_size=32, shuffle=False, drop_last=False)
ids = data.ids[data.rows].tolist()
reference = '0e763229bbc54587c15766960b43bd9aeb3fe6c96d07a67bd648d9a840e9f8f7'
assert hashlib.sha256(json.dumps(ids).encode()).hexdigest() == reference
assert len(ids) == len(set(ids)) == 1263 and not output.exists()
model = M4().cuda()
start = perf_counter()
result = evaluate(model, loader, checkpoint, scaler)
elapsed = perf_counter() - start
assert result['model_name'] == 'M4' and result['seed'] == 44 and result['epoch'] == 10
assert result['window_ids'] == ids and result['best_val_loss'] == 0.012356132592417692
result.update(split='test', scale='raw_flow', batch_size=32, n_windows=len(ids),
              checkpoint=checkpoint.as_posix(), device=torch.cuda.get_device_name(),
              seconds=elapsed, torch_version=str(torch.__version__), command=sys.orig_argv)
payload = json.dumps(result, indent=2, allow_nan=False)
with output.open('x', encoding='utf-8') as stream:
    stream.write(payload)
saved = json.loads(output.read_text(encoding='utf-8'))
assert saved == json.loads(payload)
print(json.dumps({k:v for k,v in saved.items() if k not in ('window_ids', 'command')}))
'@
.\.venv\Scripts\python.exe -B -u -c $run
~~~

## SSIM ve alt gruplar

~~~powershell
$run = @'
import json
from pathlib import Path
import torch
from skimage.metrics import structural_similarity as ssim
from torch.utils.data import DataLoader
from traffic_model.config import PROCESSED_DIR
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.evaluation.compare import compare
from traffic_model.evaluation.evaluate import evaluate
from traffic_model.evaluation.metrics import flow_metrics
from traffic_model.models.m1.model import M1
from traffic_model.models.envfusion.model import M3
from traffic_model.training.reproducibility import set_seed

set_seed(42)
root = Path('results/experiments')
runs = [json.loads((root / f'{m}_seed_42_test.json').read_text()) for m in ('m1', 'm3')]
report = compare(*runs)
scaler = json.loads((PROCESSED_DIR / 'scaler.json').read_text())
data = TaxiBJDataset('test', with_context=True)
target = torch.from_numpy(data.flows[data.windows[data.rows, 4:]])
last = torch.from_numpy(data.context[data.rows, -1])
groups = {'peak': last[:, 23].bool(), 'rain_snow': last[:, 5:16].sum(1) > 0}
report['ssim'] = {}

for name, run, model in zip(('M1', 'M3'), runs, (M1(), M3())):
    dataset = data if name == 'M3' else TaxiBJDataset('test')
    loader = DataLoader(dataset, batch_size=32, shuffle=False)
    outputs = []
    model.cuda().register_forward_hook(lambda m, inputs, out: outputs.append(out.cpu()))
    check = evaluate(model, loader, run['checkpoint'], scaler)
    assert check['window_ids'] == run['window_ids'] and check['seed'] == 42
    assert check['metrics']['overall'] == run['metrics']['overall']
    pred = torch.cat(outputs)
    maps = [v.flatten(0, 2).numpy() for v in (target, pred)]
    report['ssim'][name] = float(ssim(*maps, data_range=1.0, channel_axis=0))
    for key, mask in groups.items():
        row = report.setdefault(key, {'n_windows': int(mask.sum())})
        row[name] = flow_metrics(pred[mask], target[mask], scaler)['overall'] if mask.any() else None
print(json.dumps(report, allow_nan=False))
'@
.\.venv\Scripts\python.exe -B -u -c $run
~~~
