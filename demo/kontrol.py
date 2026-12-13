import json
import re
from urllib.request import Request, build_opener, ProxyHandler
import numpy as np


def verify(url):
    # Yerel isteklerin bir ağ vekiline gitmesini önle.
    http = build_opener(ProxyHandler({}))
    html = http.open(url + "/forecast", timeout=10).read().decode()
    assets = re.findall(r'"/assets/[^"]+\.(?:js|css)"', html)
    assert all(any(a.endswith(ext) for a in assets) for ext in ('.js"', '.css"'))
    for asset in assets:
        assert http.open(url + asset.strip('"'), timeout=10).read()
    for model in ("m1", "m3"):
        payload = {"sample_id": "20736", "model": model}
        if model == "m3":
            payload["context"] = {"mode": "observed"}
        req = Request(url + "/v1/flow/forecast", json.dumps(payload).encode(), {"Content-Type": "application/json"})
        with http.open(req, timeout=90) as response:
            result = json.load(response)
        frames = result["forecasts"]
        assert result["model_backend"] == "real"
        assert [f["horizon_minutes"] for f in frames] == [30, 60, 90, 120]
        maps = np.asarray([f["channels"] for f in frames])
        assert maps.shape == (4, 2, 32, 32) and np.isfinite(maps).all()
        scores = result["metrics"]["overall"]
        assert np.isfinite([scores["mae"], scores["rmse"]]).all()
        print(model, "real", maps.shape, scores)
