import hashlib
import os
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path

demo = Path(__file__).resolve().parent
tools = demo.parent / ".tools"
name = "node-v24.24.0-win-x64"
digest = "97cde0e6f2bfc44422cdb37ea507ca06f257b8bd70852ee532d44684e46561fc"
node = tools / name
npm = node / "node_modules/npm/bin/npm-cli.js"

if not (node / "node.exe").is_file() or not npm.is_file():
    print("Node.js 24.24.0 indiriliyor...", flush=True)
    url = f"https://nodejs.org/dist/v24.24.0/{name}.zip"
    with tempfile.TemporaryFile(dir=tools) as archive:
        with urllib.request.urlopen(url, timeout=90) as response:
            shutil.copyfileobj(response, archive)
        archive.seek(0)
        if hashlib.file_digest(archive, "sha256").hexdigest() != digest:
            raise ValueError("Node.js SHA256 uyuşmuyor.")
        archive.seek(0)
        with zipfile.ZipFile(archive) as package:
            package.extractall(tools)

# npm alt süreçleri de bu proje için indirilen Node.js'i kullanmalı.
env = os.environ.copy()
env["PATH"] = str(node) + os.pathsep + env["PATH"]
env["npm_config_cache"] = str(tools / "npm-cache")
command = [str(node / "node.exe"), str(npm)]
for args in (["ci", "--include=dev", "--no-audit", "--no-fund"], ["run", "build"]):
    subprocess.run(command + args, cwd=demo / "trafficai-frontend", env=env, check=True)
