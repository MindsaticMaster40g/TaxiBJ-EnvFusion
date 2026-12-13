"""Yerel TaxiBJ demosu. Derlenmiş arayüz ve API aynı portu kullanır."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import uvicorn
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

DEMO = Path(__file__).resolve().parent
DIST = DEMO / "trafficai-frontend" / "dist"
sys.path[:0] = [str(DEMO / "traffic-backend"), str(DEMO.parent)]
from app.config import Settings
from app.main import create_app


def build_demo(workspace, weights=DEMO.parent / "weights"):
    settings = Settings(
        model_backend="off",
        model_backend_forecast_m1="real",
        model_backend_forecast_m3="real",
        model_package_flow="traffic_model.inference.adapter",
        model_weights_dir=str(weights),
        samples_dir=str(DEMO.parent / "data" / "taxibj_samples"),
        temp_dir=str(Path(workspace) / "backend"),
    )
    app = create_app(settings)
    app.mount("/assets", StaticFiles(directory=DIST / "assets"))

    def page():
        return FileResponse(DIST / "index.html")

    # React sayfaları doğrudan açıldığında da aynı giriş dosyasını sun.
    for route in ("/", "/forecast", "/photo", "/video", "/settings"):
        app.add_api_route(route, page, methods=["GET"], include_in_schema=False)
    return app


if __name__ == "__main__":
    with TemporaryDirectory(dir=DEMO) as work:
        uvicorn.run(build_demo(work), host="127.0.0.1", port=8000)
