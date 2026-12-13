import { useEffect, useState } from "react";
import {
  Activity,
  Cpu,
  RefreshCw,
  Server,
  Settings as SettingsIcon,
  Wifi,
} from "lucide-react";
import PageHeader from "../components/PageHeader";
import { API_URL } from "../services/api";
import { getHealth } from "../services/traffic";
import type { FeatureStatus, HealthResponse } from "../types/api";
import { getFeatureStatusBadge, pillClassForTone } from "../utils/modelStatus";

export default function Settings() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const refresh = async () => {
    setLoading(true);
    setError("");
    try {
      setHealth(await getHealth());
    } catch (e) {
      setHealth(null);
      setError(e instanceof Error ? e.message : "Backend bağlantısı kurulamadı.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void refresh();
  }, []);

  const featureRows: { name: string; status?: FeatureStatus }[] = [
    { name: "Fotoğraf Analizi (features.photo)", status: health?.features?.photo },
    { name: "Video Analizi (features.video)", status: health?.features?.video },
    { name: "Tahmin M1 (features.forecast.models.m1)", status: health?.features?.forecast.models.m1 },
    { name: "Tahmin M3 EnvFusion (features.forecast.models.m3)", status: health?.features?.forecast.models.m3 },
  ];

  return (
    <>
      <PageHeader
        eyebrow="YAPILANDIRMA"
        title="Sistem ayarları"
        description="API bağlantısını, şema sürümünü ve her bileşenin bağımsız model durumunu görüntüleyin."
        action={
          <button className="btn btn-secondary" onClick={() => void refresh()} disabled={loading}>
            <RefreshCw size={15} className={loading ? "spin" : ""} /> Yenile
          </button>
        }
      />

      <div className="settings-grid">
        <div className="panel setting-card">
          <div className="setting-icon">
            <Wifi size={19} />
          </div>
          <div>
            <b>API bağlantısı</b>
            <p className="mono">{API_URL}</p>
            <span className={`pill ${!health ? "pill-red" : health.status === "ok" ? "pill-green" : "pill-amber"}`}>
              <span className="pill-dot" />{" "}
              {!health ? "Bağlantı yok" : health.status === "ok" ? "Aktif" : "Kısmi çalışma (Degraded)"}
            </span>
          </div>
        </div>

        <div className="panel setting-card">
          <div className="setting-icon">
            <Server size={19} />
          </div>
          <div>
            <b>Backend ve şema sürümü</b>
            <p>{health ? `Uygulama v${health.app_version} · Şema v${health.schema_version}` : "—"}</p>
            <span className="setting-muted">GET /health üzerinden dinamik okunur</span>
          </div>
        </div>

        <div className="panel setting-card">
          <div className="setting-icon">
            <Cpu size={19} />
          </div>
          <div>
            <b>Tahmin servisleri</b>
            <p>{health?.features?.forecast.ready ? "En az bir tahmin modeli hazır" : "Tahmin modeli hazır değil"}</p>
            <span className={`pill ${health?.features?.forecast.ready ? "pill-green" : "pill-red"}`}>
              <span className="pill-dot" /> {health?.features?.forecast.ready ? "Kullanılabilir" : "Kullanılamıyor"}
            </span>
          </div>
        </div>

        <div className="panel setting-card">
          <div className="setting-icon">
            <Activity size={19} />
          </div>
          <div>
            <b>Aktif görevler</b>
            <p>{health?.active_jobs ?? "—"}</p>
            <span className="setting-muted">Arka plan video iş kuyruğu</span>
          </div>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="panel system-detail">
        <h3>
          <Cpu size={17} /> Özellik bazlı model durumları
        </h3>
        {featureRows.map((row) => {
          const badge = getFeatureStatusBadge(row.status);
          return (
            <div className="result-detail" key={row.name}>
              <div>
                <span>{row.name}</span>
                {row.status?.model_version && (
                  <small className="detail-sub">Sürüm: {row.status.model_version}</small>
                )}
                {row.status?.error && row.status.backend !== "off" && (
                  <small className="detail-sub text-red-soft">Hata: {row.status.error}</small>
                )}
              </div>
              <span className={`pill ${pillClassForTone(badge.tone)}`}>
                <span className="pill-dot" /> {badge.label}
              </span>
            </div>
          );
        })}
      </div>

      <div className="panel system-detail">
        <h3>
          <SettingsIcon size={17} /> Teknik bilgiler
        </h3>
        <div className="result-detail">
          <span>API adresi</span>
          <b className="mono">{API_URL}</b>
        </div>
        <div className="result-detail">
          <span>Şema sürümü (health.schema_version)</span>
          <b>{health?.schema_version || "—"}</b>
        </div>
        <div className="result-detail">
          <span>Çalışma süresi</span>
          <b>{health ? `${Math.floor(health.uptime_seconds / 60)} dakika` : "—"}</b>
        </div>
        <div className="result-detail">
          <span>Sunucu genel durumu</span>
          <b>{health?.status || "—"}</b>
        </div>
      </div>
    </>
  );
}
