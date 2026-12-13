# M4 işlemci ölçümleri

Her blok ayrı bir PowerShell 7 çağrısıdır. Önce M4 tohum 42 için FP32 dışa aktarımını, QAT için ek eğitimi tamamlayın.

## onnx_fp32

~~~powershell
@'
import gc, hashlib, io, json, subprocess, sys
from pathlib import Path

import torch
import onnxruntime as ort
from traffic_model.config import PROCESSED_DIR
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.models.envfusion.cross_attention import M4
from traffic_model.optimization.benchmark import benchmark
from traffic_model.optimization.qat import M4QAT
from traffic_model.training.checkpoint import load_checkpoint

torch.set_num_threads(2)
torch.set_num_interop_threads(1)
torch.manual_seed(42)
kind = sys.argv[1]
source = 'weights/optimized/m4_seed_42_fp32.onnx'
if kind == 'onnx_fp32':
    graph = Path(source).read_bytes()
else:
    mode = {'onnx_fp16':'fp16', 'onnx_ptq':'int8'}[kind]
    code = f'from traffic_model.optimization.{mode} import export_{mode} as convert'
    code += f'\nimport sys\nsys.stdout.buffer.write(convert({source!r}))'
    graph = subprocess.check_output([sys.executable, '-B', '-c', code])
size = len(graph)
opts = ort.SessionOptions()
opts.intra_op_num_threads = 2
opts.inter_op_num_threads = 1
opts.log_severity_level = 3
session = ort.InferenceSession(graph, opts, providers=['CPUExecutionProvider'])
del graph
def predict(x, c):
    feed = {'history': x.numpy(), 'context': c.numpy()}
    return torch.from_numpy(session.run(['forecast'], feed)[0])
gc.collect()
data = TaxiBJDataset('test', with_context=True)
ids = data.ids[data.rows].tolist()
digest = hashlib.sha256(json.dumps(ids).encode()).hexdigest()
assert len(set(ids)) == len(ids) == 1263
assert digest == '0e763229bbc54587c15766960b43bd9aeb3fe6c96d07a67bd648d9a840e9f8f7'
scaler = json.loads((PROCESSED_DIR / 'scaler.json').read_text(encoding='utf-8'))
result = benchmark(predict, data, scaler, warmup=5)
result.update(kind=kind, size_bytes=size, window_sha256=digest)
result.update(torch_version=str(torch.__version__), ort_version=ort.__version__)
print('MEASURED', json.dumps(result, allow_nan=False))
'@ | .\.venv\Scripts\python.exe -B -u - onnx_fp32
~~~

## onnx_fp16

~~~powershell
@'
import gc, hashlib, io, json, subprocess, sys
from pathlib import Path

import torch
import onnxruntime as ort
from traffic_model.config import PROCESSED_DIR
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.models.envfusion.cross_attention import M4
from traffic_model.optimization.benchmark import benchmark
from traffic_model.optimization.qat import M4QAT
from traffic_model.training.checkpoint import load_checkpoint

torch.set_num_threads(2)
torch.set_num_interop_threads(1)
torch.manual_seed(42)
kind = sys.argv[1]
source = 'weights/optimized/m4_seed_42_fp32.onnx'
if kind == 'onnx_fp32':
    graph = Path(source).read_bytes()
else:
    mode = {'onnx_fp16':'fp16', 'onnx_ptq':'int8'}[kind]
    code = f'from traffic_model.optimization.{mode} import export_{mode} as convert'
    code += f'\nimport sys\nsys.stdout.buffer.write(convert({source!r}))'
    graph = subprocess.check_output([sys.executable, '-B', '-c', code])
size = len(graph)
opts = ort.SessionOptions()
opts.intra_op_num_threads = 2
opts.inter_op_num_threads = 1
opts.log_severity_level = 3
session = ort.InferenceSession(graph, opts, providers=['CPUExecutionProvider'])
del graph
def predict(x, c):
    feed = {'history': x.numpy(), 'context': c.numpy()}
    return torch.from_numpy(session.run(['forecast'], feed)[0])
gc.collect()
data = TaxiBJDataset('test', with_context=True)
ids = data.ids[data.rows].tolist()
digest = hashlib.sha256(json.dumps(ids).encode()).hexdigest()
assert len(set(ids)) == len(ids) == 1263
assert digest == '0e763229bbc54587c15766960b43bd9aeb3fe6c96d07a67bd648d9a840e9f8f7'
scaler = json.loads((PROCESSED_DIR / 'scaler.json').read_text(encoding='utf-8'))
result = benchmark(predict, data, scaler, warmup=5)
result.update(kind=kind, size_bytes=size, window_sha256=digest)
result.update(torch_version=str(torch.__version__), ort_version=ort.__version__)
print('MEASURED', json.dumps(result, allow_nan=False))
'@ | .\.venv\Scripts\python.exe -B -u - onnx_fp16
~~~

## onnx_ptq

~~~powershell
@'
import gc, hashlib, io, json, subprocess, sys
from pathlib import Path

import torch
import onnxruntime as ort
from traffic_model.config import PROCESSED_DIR
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.models.envfusion.cross_attention import M4
from traffic_model.optimization.benchmark import benchmark
from traffic_model.optimization.qat import M4QAT
from traffic_model.training.checkpoint import load_checkpoint

torch.set_num_threads(2)
torch.set_num_interop_threads(1)
torch.manual_seed(42)
kind = sys.argv[1]
source = 'weights/optimized/m4_seed_42_fp32.onnx'
if kind == 'onnx_fp32':
    graph = Path(source).read_bytes()
else:
    mode = {'onnx_fp16':'fp16', 'onnx_ptq':'int8'}[kind]
    code = f'from traffic_model.optimization.{mode} import export_{mode} as convert'
    code += f'\nimport sys\nsys.stdout.buffer.write(convert({source!r}))'
    graph = subprocess.check_output([sys.executable, '-B', '-c', code])
size = len(graph)
opts = ort.SessionOptions()
opts.intra_op_num_threads = 2
opts.inter_op_num_threads = 1
opts.log_severity_level = 3
session = ort.InferenceSession(graph, opts, providers=['CPUExecutionProvider'])
del graph
def predict(x, c):
    feed = {'history': x.numpy(), 'context': c.numpy()}
    return torch.from_numpy(session.run(['forecast'], feed)[0])
gc.collect()
data = TaxiBJDataset('test', with_context=True)
ids = data.ids[data.rows].tolist()
digest = hashlib.sha256(json.dumps(ids).encode()).hexdigest()
assert len(set(ids)) == len(ids) == 1263
assert digest == '0e763229bbc54587c15766960b43bd9aeb3fe6c96d07a67bd648d9a840e9f8f7'
scaler = json.loads((PROCESSED_DIR / 'scaler.json').read_text(encoding='utf-8'))
result = benchmark(predict, data, scaler, warmup=5)
result.update(kind=kind, size_bytes=size, window_sha256=digest)
result.update(torch_version=str(torch.__version__), ort_version=ort.__version__)
print('MEASURED', json.dumps(result, allow_nan=False))
'@ | .\.venv\Scripts\python.exe -B -u - onnx_ptq
~~~

## torch_fp32

~~~powershell
@'
import gc, hashlib, io, json, subprocess, sys
from pathlib import Path

import torch
import onnxruntime as ort
from traffic_model.config import PROCESSED_DIR
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.models.envfusion.cross_attention import M4
from traffic_model.optimization.benchmark import benchmark
from traffic_model.optimization.qat import M4QAT
from traffic_model.training.checkpoint import load_checkpoint

torch.set_num_threads(2)
torch.set_num_interop_threads(1)
torch.manual_seed(42)
kind = sys.argv[1]
is_qat = kind == 'torch_qat'
base = M4()
if is_qat:
    model = M4QAT(base)
    checkpoint = 'weights/optimized/m4_qat/seed_42/best.pt'
else:
    model = base
    checkpoint = 'weights/m4/seed_42/best.pt'
state = load_checkpoint(checkpoint, model)
assert state['seed'] == 42 and state['epoch'] == (1 if is_qat else 10)
predict = model.to_int8() if is_qat else model.eval()
if is_qat:
    quantized = (torch.ao.nn.quantized.Linear, torch.ao.nn.quantized.Conv2d)
    assert sum(isinstance(m, quantized) for m in predict.modules()) == 31
with io.BytesIO() as buffer:
    torch.save(predict.state_dict(), buffer)
    size = buffer.tell()
del base, model
gc.collect()
data = TaxiBJDataset('test', with_context=True)
ids = data.ids[data.rows].tolist()
digest = hashlib.sha256(json.dumps(ids).encode()).hexdigest()
assert len(set(ids)) == len(ids) == 1263
assert digest == '0e763229bbc54587c15766960b43bd9aeb3fe6c96d07a67bd648d9a840e9f8f7'
scaler = json.loads((PROCESSED_DIR / 'scaler.json').read_text(encoding='utf-8'))
result = benchmark(predict, data, scaler, warmup=5)
result.update(kind=kind, size_bytes=size, window_sha256=digest)
result.update(torch_version=str(torch.__version__), ort_version=ort.__version__)
print('MEASURED', json.dumps(result, allow_nan=False))
'@ | .\.venv\Scripts\python.exe -B -u - torch_fp32
~~~

## torch_qat

~~~powershell
@'
import gc, hashlib, io, json, subprocess, sys
from pathlib import Path

import torch
import onnxruntime as ort
from traffic_model.config import PROCESSED_DIR
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.models.envfusion.cross_attention import M4
from traffic_model.optimization.benchmark import benchmark
from traffic_model.optimization.qat import M4QAT
from traffic_model.training.checkpoint import load_checkpoint

torch.set_num_threads(2)
torch.set_num_interop_threads(1)
torch.manual_seed(42)
kind = sys.argv[1]
is_qat = kind == 'torch_qat'
base = M4()
if is_qat:
    model = M4QAT(base)
    checkpoint = 'weights/optimized/m4_qat/seed_42/best.pt'
else:
    model = base
    checkpoint = 'weights/m4/seed_42/best.pt'
state = load_checkpoint(checkpoint, model)
assert state['seed'] == 42 and state['epoch'] == (1 if is_qat else 10)
predict = model.to_int8() if is_qat else model.eval()
if is_qat:
    quantized = (torch.ao.nn.quantized.Linear, torch.ao.nn.quantized.Conv2d)
    assert sum(isinstance(m, quantized) for m in predict.modules()) == 31
with io.BytesIO() as buffer:
    torch.save(predict.state_dict(), buffer)
    size = buffer.tell()
del base, model
gc.collect()
data = TaxiBJDataset('test', with_context=True)
ids = data.ids[data.rows].tolist()
digest = hashlib.sha256(json.dumps(ids).encode()).hexdigest()
assert len(set(ids)) == len(ids) == 1263
assert digest == '0e763229bbc54587c15766960b43bd9aeb3fe6c96d07a67bd648d9a840e9f8f7'
scaler = json.loads((PROCESSED_DIR / 'scaler.json').read_text(encoding='utf-8'))
result = benchmark(predict, data, scaler, warmup=5)
result.update(kind=kind, size_bytes=size, window_sha256=digest)
result.update(torch_version=str(torch.__version__), ort_version=ort.__version__)
print('MEASURED', json.dumps(result, allow_nan=False))
'@ | .\.venv\Scripts\python.exe -B -u - torch_qat
~~~
