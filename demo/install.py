import re
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
python = [sys.executable, "-I", "-B", "-X", "utf8"]
pip = python + ["-m", "pip", "--isolated", "--disable-pip-version-check",
                "--require-virtualenv", "install", "--no-cache-dir", "--timeout", "90"]


def ensure(imports, args):
    probe = subprocess.run(python + ["-c", imports], stderr=subprocess.DEVNULL)
    if probe.returncode:
        subprocess.run(pip + args, cwd=root, check=True)
        subprocess.run(python + ["-c", imports], check=True)


def built(dist):
    index = dist / "index.html"
    if not index.is_file():
        return False
    assets = re.findall(r'"/(assets/[^"]+\.(?:js|css))"', index.read_text("utf-8"))
    return bool(assets) and all((dist / name).is_file() for name in assets)


print("[2/4] Python paketleri kontrol ediliyor...", flush=True)
ensure("import fastapi, uvicorn, pydantic, python_multipart, PIL, numpy, scipy.special",
       ["-r", "requirements-demo.txt"])
ensure("import torch, torchvision", ["torch==2.11.0", "torchvision==0.26.0",
       "--index-url", "https://download.pytorch.org/whl/cpu"])

print("[3/4] Arayüz kontrol ediliyor...", flush=True)
dist = root / "demo" / "trafficai-frontend" / "dist"
if not built(dist):
    subprocess.run(python + [str(root / "demo" / "frontend.py")], check=True)
    if not built(dist):
        raise RuntimeError("Arayüzün HTML veya statik dosyaları eksik.")
