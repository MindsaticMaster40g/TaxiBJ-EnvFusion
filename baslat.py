import asyncio
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import uvicorn

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
from demo.run import build_demo

check = "--check" in sys.argv
url = "http://localhost:8000/forecast"


class DemoServer(uvicorn.Server):
    async def main_loop(self):
        # Uvicorn buraya ancak uygulama yüklenip port açıldığında gelir.
        models = app.state.registry.health()["features"]["forecast"]["models"]
        for name in ("m1", "m3"):
            if not models[name]["ready"] or models[name]["backend"] != "real":
                raise RuntimeError(f"{name} yüklenemedi: {models[name]}")
        app.state.samples.get("20736")
        if check:
            from demo.kontrol import verify
            port = self.servers[0].sockets[0].getsockname()[1]
            await asyncio.to_thread(verify, f"http://127.0.0.1:{port}")
            return
        print("Tahmin ekranı hazır:", url, flush=True)
        try:
            os.startfile(url)
        except OSError:
            print("Tarayıcı açılamadı. Yukarıdaki adresi elle açabilirsin.")
        await super().main_loop()


with TemporaryDirectory(dir=root) as work:
    app = build_demo(work, root / "demo" / "weights")
    config = uvicorn.Config(app, host="127.0.0.1", port=0 if check else 8000)
    DemoServer(config).run()
