# Kaydedilen eğitim komutları

PowerShell 7 üzerinde depo kökünden tek tek çalıştırılır. Her blok yeni bir eğitim başlatır. Mevcut ağırlıkları korumak için boş çıktı klasörleri kullanın. M4 QAT komutu için önce M4, tohum 42 gerekir.

## m1_seed_42

~~~powershell
@'
from pathlib import Path
from time import perf_counter

import torch
from torch.utils.data import DataLoader
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.models.m1.model import M1
from traffic_model.training.reproducibility import set_seed
from traffic_model.training.train import train

rng = set_seed(42)
print("A45 M1 | GPU:", torch.cuda.get_device_name(), "| seed=42 | batch=32")
training = TaxiBJDataset("train")
validation = TaxiBJDataset("validation")
if (len(training), len(validation)) != (20071, 665):
    raise ValueError("Unexpected TaxiBJ split sizes")
train_loader = DataLoader(training, batch_size=32, shuffle=True, generator=rng)
val_loader = DataLoader(validation, batch_size=32, shuffle=False)

model = M1().cuda()
optimizer = torch.optim.AdamW(model.parameters(), lr=0.0003, weight_decay=0.01)
folder = Path("weights/m1")
start = perf_counter()
state = train(model, optimizer, train_loader, val_loader, folder, epochs=10)
seconds = perf_counter() - start
best = torch.load(folder / "seed_42/best.pt", map_location="cpu", weights_only=True)
print(f"best_epoch={best['epoch']} best_val={state['best_val_loss']:.6f} time={seconds:.1f}s")
print(f"peak_allocated={torch.cuda.max_memory_allocated() / 2**30:.2f} GiB")
'@ | .\.venv\Scripts\python.exe -B -u -
~~~

## m1_seed_43

~~~powershell
@'
from pathlib import Path
from time import perf_counter

import torch
from torch.utils.data import DataLoader
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.models.m1.model import M1
from traffic_model.training.reproducibility import set_seed
from traffic_model.training.train import train

rng = set_seed(43)
print("A56.3 M1 | GPU:", torch.cuda.get_device_name(), "| seed=43 | batch=32")
training = TaxiBJDataset("train", with_context=False)
validation = TaxiBJDataset("validation", with_context=False)
if (len(training), len(validation)) != (20071, 665):
    raise ValueError("Unexpected TaxiBJ split sizes")
train_loader = DataLoader(training, batch_size=32, shuffle=True, generator=rng)
val_loader = DataLoader(validation, batch_size=32, shuffle=False)

model = M1().cuda()
optimizer = torch.optim.AdamW(model.parameters(), lr=0.0003, weight_decay=0.01)
folder = Path("weights/m1")
start = perf_counter()
state = train(model, optimizer, train_loader, val_loader, folder, epochs=10)
seconds = perf_counter() - start
best = torch.load(folder / "seed_43/best.pt", map_location="cpu", weights_only=True)
print(f"best_epoch={best['epoch']} best_val={state['best_val_loss']:.6f} time={seconds:.1f}s")
print(f"peak_allocated={torch.cuda.max_memory_allocated() / 2**30:.2f} GiB")
'@ | .\.venv\Scripts\python.exe -B -u -
~~~

## m1_seed_44

~~~powershell
@'
from pathlib import Path
from time import perf_counter

import torch
from torch.utils.data import DataLoader
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.models.m1.model import M1
from traffic_model.training.reproducibility import set_seed
from traffic_model.training.train import train

rng = set_seed(44)
print("A56.5 M1 | GPU:", torch.cuda.get_device_name(), "| seed=44 | batch=32")
training = TaxiBJDataset("train", with_context=False)
validation = TaxiBJDataset("validation", with_context=False)
if (len(training), len(validation)) != (20071, 665):
    raise ValueError("Unexpected TaxiBJ split sizes")
train_loader = DataLoader(training, batch_size=32, shuffle=True, generator=rng)
val_loader = DataLoader(validation, batch_size=32, shuffle=False)

model = M1().cuda()
optimizer = torch.optim.AdamW(model.parameters(), lr=0.0003, weight_decay=0.01)
folder = Path("weights/m1")
start = perf_counter()
state = train(model, optimizer, train_loader, val_loader, folder, epochs=10)
seconds = perf_counter() - start
best = torch.load(folder / "seed_44/best.pt", map_location="cpu", weights_only=True)
print(f"best_epoch={best['epoch']} best_val={state['best_val_loss']:.6f} time={seconds:.1f}s")
print(f"peak_allocated={torch.cuda.max_memory_allocated() / 2**30:.2f} GiB")
'@ | .\.venv\Scripts\python.exe -B -u -
~~~

## m2_seed_42

~~~powershell
@'
from pathlib import Path
from time import perf_counter

import torch
from torch.utils.data import DataLoader
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.models.envfusion.raw_context import M2
from traffic_model.training.reproducibility import set_seed
from traffic_model.training.train import train

rng = set_seed(42)
print("A54 M2 | GPU:", torch.cuda.get_device_name(), "| seed=42 | batch=32")
training = TaxiBJDataset("train", with_context=True)
validation = TaxiBJDataset("validation", with_context=True)
if (len(training), len(validation)) != (20071, 665):
    raise ValueError("Unexpected TaxiBJ split sizes")
train_loader = DataLoader(training, batch_size=32, shuffle=True, generator=rng)
val_loader = DataLoader(validation, batch_size=32, shuffle=False)

model = M2().cuda()
optimizer = torch.optim.AdamW(model.parameters(), lr=0.0003, weight_decay=0.01)
folder = Path("weights/m2")
start = perf_counter()
state = train(model, optimizer, train_loader, val_loader, folder, epochs=10)
seconds = perf_counter() - start
best = torch.load(folder / "seed_42/best.pt", map_location="cpu", weights_only=True)
print(f"best_epoch={best['epoch']} best_val={state['best_val_loss']:.6f} time={seconds:.1f}s")
print(f"peak_allocated={torch.cuda.max_memory_allocated() / 2**30:.2f} GiB")
'@ | .\.venv\Scripts\python.exe -B -u -
~~~

## m3_seed_42

~~~powershell
@'
from pathlib import Path
from time import perf_counter

import torch
from torch.utils.data import DataLoader
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.models.envfusion.model import M3
from traffic_model.training.reproducibility import set_seed
from traffic_model.training.train import train

rng = set_seed(42)
print("A46 M3 | GPU:", torch.cuda.get_device_name(), "| seed=42 | batch=32")
training = TaxiBJDataset("train", with_context=True)
validation = TaxiBJDataset("validation", with_context=True)
if (len(training), len(validation)) != (20071, 665):
    raise ValueError("Unexpected TaxiBJ split sizes")
train_loader = DataLoader(training, batch_size=32, shuffle=True, generator=rng)
val_loader = DataLoader(validation, batch_size=32, shuffle=False)

model = M3().cuda()
optimizer = torch.optim.AdamW(model.parameters(), lr=0.0003, weight_decay=0.01)
folder = Path("weights/m3")
start = perf_counter()
state = train(model, optimizer, train_loader, val_loader, folder, epochs=10)
seconds = perf_counter() - start
best = torch.load(folder / "seed_42/best.pt", map_location="cpu", weights_only=True)
print(f"best_epoch={best['epoch']} best_val={state['best_val_loss']:.6f} time={seconds:.1f}s")
print(f"peak_allocated={torch.cuda.max_memory_allocated() / 2**30:.2f} GiB")
'@ | .\.venv\Scripts\python.exe -B -u -
~~~

## m4_qat_seed_42

~~~powershell
@'
from pathlib import Path
import torch
from torch.utils.data import DataLoader
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.models.envfusion.cross_attention import M4
from traffic_model.optimization.qat import M4QAT
from traffic_model.training.checkpoint import load_checkpoint
from traffic_model.training.engine import run_batch
from traffic_model.training.reproducibility import set_seed
from traffic_model.training.train import train

rng = set_seed(42)
base = M4()
info = load_checkpoint("weights/m4/seed_42/best.pt", base)
assert info["seed"] == 42 and info["epoch"] == 10
model = M4QAT(base).cuda()
optimizer = torch.optim.AdamW(model.parameters(), lr=0.00003, weight_decay=0.01)
training = TaxiBJDataset("train", with_context=True)
validation = TaxiBJDataset("validation", with_context=True)
assert (len(training), len(validation)) == (20071, 665)
train_loader = DataLoader(training, batch_size=32, shuffle=True, generator=rng)
val_loader = DataLoader(validation, batch_size=32, shuffle=False)
print("A62 M4 QAT", torch.cuda.get_device_name(), "seed=42 | 1 epoch | 628 steps")
state = train(model, optimizer, train_loader, val_loader, Path("weights/optimized/m4_qat"), epochs=1)
print(f"QAT val={state['best_val_loss']:.6f} | INT8 CPU validation...")
torch.set_num_threads(2)
converted = model.to_int8()
total = sum(run_batch(converted, b) * len(b["x"]) for b in val_loader)
print(f"INT8 val={total / len(validation):.6f} | n={len(validation)}")
'@ | .\.venv\Scripts\python.exe -B -u -
~~~

## m4_seed_42

~~~powershell
@'
from pathlib import Path
from time import perf_counter

import torch
from torch.utils.data import DataLoader
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.models.envfusion.cross_attention import M4
from traffic_model.training.reproducibility import set_seed
from traffic_model.training.train import train

rng = set_seed(42)
print("A55 M4 | GPU:", torch.cuda.get_device_name(), "| seed=42 | batch=32")
training = TaxiBJDataset("train", with_context=True)
validation = TaxiBJDataset("validation", with_context=True)
if (len(training), len(validation)) != (20071, 665):
    raise ValueError("Unexpected TaxiBJ split sizes")
train_loader = DataLoader(training, batch_size=32, shuffle=True, generator=rng)
val_loader = DataLoader(validation, batch_size=32, shuffle=False)

model = M4().cuda()
optimizer = torch.optim.AdamW(model.parameters(), lr=0.0003, weight_decay=0.01)
folder = Path("weights/m4")
start = perf_counter()
state = train(model, optimizer, train_loader, val_loader, folder, epochs=10)
seconds = perf_counter() - start
best = torch.load(folder / "seed_42/best.pt", map_location="cpu", weights_only=True)
print(f"best_epoch={best['epoch']} best_val={state['best_val_loss']:.6f} time={seconds:.1f}s")
print(f"peak_allocated={torch.cuda.max_memory_allocated() / 2**30:.2f} GiB")
'@ | .\.venv\Scripts\python.exe -B -u -
~~~

## m4_seed_43

~~~powershell
@'
from pathlib import Path
from time import perf_counter

import torch
from torch.utils.data import DataLoader
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.models.envfusion.cross_attention import M4
from traffic_model.training.reproducibility import set_seed
from traffic_model.training.train import train

rng = set_seed(43)
print("A56.4 M4 | GPU:", torch.cuda.get_device_name(), "| seed=43 | batch=32")
training = TaxiBJDataset("train", with_context=True)
validation = TaxiBJDataset("validation", with_context=True)
if (len(training), len(validation)) != (20071, 665):
    raise ValueError("Unexpected TaxiBJ split sizes")
train_loader = DataLoader(training, batch_size=32, shuffle=True, generator=rng)
val_loader = DataLoader(validation, batch_size=32, shuffle=False)

model = M4().cuda()
optimizer = torch.optim.AdamW(model.parameters(), lr=0.0003, weight_decay=0.01)
folder = Path("weights/m4")
start = perf_counter()
state = train(model, optimizer, train_loader, val_loader, folder, epochs=10)
seconds = perf_counter() - start
best = torch.load(folder / "seed_43/best.pt", map_location="cpu", weights_only=True)
print(f"best_epoch={best['epoch']} best_val={state['best_val_loss']:.6f} time={seconds:.1f}s")
print(f"peak_allocated={torch.cuda.max_memory_allocated() / 2**30:.2f} GiB")
'@ | .\.venv\Scripts\python.exe -B -u -
~~~

## m4_seed_44

~~~powershell
@'
from pathlib import Path
from time import perf_counter

import torch
from torch.utils.data import DataLoader
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.models.envfusion.cross_attention import M4
from traffic_model.training.reproducibility import set_seed
from traffic_model.training.train import train

rng = set_seed(44)
print("A56.6 M4 | GPU:", torch.cuda.get_device_name(), "| seed=44 | batch=32")
training = TaxiBJDataset("train", with_context=True)
validation = TaxiBJDataset("validation", with_context=True)
if (len(training), len(validation)) != (20071, 665):
    raise ValueError("Unexpected TaxiBJ split sizes")
train_loader = DataLoader(training, batch_size=32, shuffle=True, generator=rng)
val_loader = DataLoader(validation, batch_size=32, shuffle=False)

model = M4().cuda()
optimizer = torch.optim.AdamW(model.parameters(), lr=0.0003, weight_decay=0.01)
folder = Path("weights/m4")
start = perf_counter()
state = train(model, optimizer, train_loader, val_loader, folder, epochs=10)
seconds = perf_counter() - start
best = torch.load(folder / "seed_44/best.pt", map_location="cpu", weights_only=True)
print(f"best_epoch={best['epoch']} best_val={state['best_val_loss']:.6f} time={seconds:.1f}s")
print(f"peak_allocated={torch.cuda.max_memory_allocated() / 2**30:.2f} GiB")
'@ | .\.venv\Scripts\python.exe -B -u -
~~~
